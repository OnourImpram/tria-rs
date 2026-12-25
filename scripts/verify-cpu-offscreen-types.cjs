// R35 test-only public-consumer type witness. No application runtime executes.
const assert = require("node:assert/strict");
const { mkdirSync, readdirSync, readFileSync, realpathSync, writeFileSync } = require("node:fs");
const { resolve, basename } = require("node:path");
const { spawnSync } = require("node:child_process");
const { digest, verifyPackage } = require("./r35-cpu-offscreen-package.cjs");

const MODES = {
  bundler: { module: "ESNext", moduleResolution: "Bundler" },
  nodenext: { module: "NodeNext", moduleResolution: "NodeNext" },
};
const SOURCES = {};
for (const [kind, target] of [
  ["html", 'document.createElement("canvas")'],
  ["offscreen", "new OffscreenCanvas(1, 1)"],
  ["invalid", "{ width: 1, height: 1 }"],
]) {
  SOURCES[kind] = [
    'import { TriaEngine as CpuEngine } from "@tria-rs/web";',
    'import { TriaEngine as AssetEngine } from "@tria-rs/web/gpu";',
    "const target = " + target + ";",
    "new CpuEngine(64, 48).renderToCanvas(target);",
    "new AssetEngine(64, 48).renderToCanvas(target);",
    "",
  ].join("\n");
}
function fileName(kind) { return "r35-offscreen-type-" + kind + ".ts"; }
const errorAt = source => [4, 5].map(line => ({
  line, column: source.split("\n")[line - 1].lastIndexOf("target") + 1,
}));
function parseDiagnostics(text) {
  return text.split(/\r?\n/).filter(line => /\berror TS\d+:/.test(line)).map(line => {
    const m = /^(.+)\((\d+),(\d+)\): error TS(\d+): (.*)$/.exec(line);
    return m ? { file: basename(m[1]), line: +m[2], column: +m[3], code: +m[4], message: m[5] }
      : { unparsed: line };
  });
}
function resolveReceipts(text, packageRoot) {
  const declared = {
    "@tria-rs/web": realpathSync(resolve(packageRoot, "dist/index.d.ts")),
    "@tria-rs/web/gpu": realpathSync(resolve(packageRoot, "dist/gpu.d.ts")),
  };
  const rows = [...text.matchAll(/Module name '(@tria-rs\/web(?:\/gpu)?)' was successfully resolved to '([^']+)'/g)];
  assert.ok(rows.length >= 2, "no actual public package declaration resolution trace");
  for (const [name, expected] of Object.entries(declared)) {
    const found = rows.filter(row => row[1] === name);
    assert.ok(found.length >= 1, "missing resolution for " + name);
    assert.ok(found.every(row => realpathSync(row[2]) === expected), "public import resolved outside audited package: " + name);
  }
  return rows.map(row => ({ specifier: row[1], resolved: row[1] === "@tria-rs/web" ? "dist/index.d.ts" : "dist/gpu.d.ts" }));
}
function expectedPair(row, kind, checkMessage) {
  if (![1, 2].includes(row.exit) || row.diagnostics.length !== 2) return false;
  const at = errorAt(SOURCES[kind]);
  return row.diagnostics.every((d, i) => d.file === fileName(kind) && d.code === 2345 &&
    d.line === at[i].line && d.column === at[i].column && checkMessage(d.message));
}
function classifyMode(rows) {
  const [html, offscreen, invalid] = rows;
  assert.deepEqual(rows.map(row => row.kind), ["html", "offscreen", "invalid"]);
  const clean = row => row.exit === 0 && row.diagnostics.length === 0;
  assert.ok(clean(html), "existing HTML canvas positive consumer failed");
  assert.ok(expectedPair(invalid, "invalid", message =>
    /Argument of type '\{ width: number; height: number; \}' is not assignable to parameter of type '.*HTMLCanvasElement.*'\./.test(message)),
    "wrong structural canvas rejection changed or incomplete");
  if (clean(offscreen)) return "accepted";
  if (expectedPair(offscreen, "offscreen", message =>
    message === "Argument of type 'OffscreenCanvas' is not assignable to parameter of type 'HTMLCanvasElement'.")) {
    return "html-only-type-exclusion";
  }
  throw Error("offscreen target produced unexpected or mixed TypeScript diagnostics");
}
function main() {
  assert.ok(process.env.TRIA_OFFSCREEN_TYPE_PROJECT, "exact offline installed consumer project required");
  assert.ok(process.env.TRIA_OFFSCREEN_TSC, "explicit TypeScript compiler entry file required");
  assert.ok(process.env.TRIA_OFFSCREEN_TYPE_EVIDENCE_DIR, "explicit new evidence directory required");
  const project = realpathSync(process.env.TRIA_OFFSCREEN_TYPE_PROJECT);
  const compiler = realpathSync(process.env.TRIA_OFFSCREEN_TSC);
  const evidence = resolve(process.env.TRIA_OFFSCREEN_TYPE_EVIDENCE_DIR);
  mkdirSync(evidence, { recursive: true });
  assert.deepEqual(readdirSync(evidence), [], "type evidence directory must start empty");
  const report = { schema: 1, scope: "Actual public TypeScript declarations, both package entries under strict Bundler and NodeNext. No application runtime or browser in this lane.",
    status: "INCOMPLETE_OR_UNEXPECTED", pass: false, cases: [], modes: {} };
  try {
    const projectManifest = JSON.parse(readFileSync(resolve(project, "package.json"), "utf8"));
    assert.equal(projectManifest.type, "module", "NodeNext consumer must be an ES module project");
    const installed = realpathSync(resolve(project, "node_modules/@tria-rs/web"));
    if (process.env.TRIA_PACKAGE_DIR) assert.equal(realpathSync(process.env.TRIA_PACKAGE_DIR), installed);
    const pkg = verifyPackage(installed);
    report.package = pkg.identity;
    const version = spawnSync(process.execPath, [compiler, "--version"], { encoding: "utf8", timeout: 10000 });
    assert.equal(version.error, undefined);
    assert.equal(version.status, 0);
    assert.equal(version.stdout.trim(), "Version 6.0.2");
    report.compiler = version.stdout.trim();
    report.node = process.version;
    for (const [kind, source] of Object.entries(SOURCES)) {
      writeFileSync(resolve(project, fileName(kind)), source, { flag: "wx" });
      writeFileSync(resolve(evidence, fileName(kind)), source);
    }
    for (const [mode, moduleOptions] of Object.entries(MODES)) {
      const rows = [];
      for (const kind of Object.keys(SOURCES)) {
        const config = { compilerOptions: { target: "ES2022", lib: ["ES2022", "DOM", "ESNext.Disposable"],
          ...moduleOptions, strict: true, skipLibCheck: false, noEmit: true, types: [] },
        include: [fileName(kind)] };
        const configName = "r35-offscreen-" + mode + "-" + kind + ".tsconfig.json";
        const bytes = JSON.stringify(config, null, 2) + "\n";
        writeFileSync(resolve(project, configName), bytes, { flag: "wx" });
        writeFileSync(resolve(evidence, configName), bytes);
        const result = spawnSync(process.execPath,
          [compiler, "--project", resolve(project, configName), "--traceResolution", "--pretty", "false"],
          { cwd: project, encoding: "utf8", timeout: 45000, maxBuffer: 32 * 1024 * 1024 });
        const stdout = result.stdout || "", stderr = result.stderr || "";
        const log = stdout + stderr;
        const name = mode + "-" + kind;
        writeFileSync(resolve(evidence, name + ".stdout.log"), stdout);
        writeFileSync(resolve(evidence, name + ".stderr.log"), stderr);
        const row = { mode, kind, sourceSha256: digest(Buffer.from(SOURCES[kind])),
          configSha256: digest(Buffer.from(bytes)), exit: result.status, signal: result.signal,
          stdoutSha256: digest(Buffer.from(stdout)), stderrSha256: digest(Buffer.from(stderr)),
          diagnostics: parseDiagnostics(log) };
        report.cases.push(row);
        rows.push(row);
        assert.equal(result.error, undefined, "compiler process did not complete");
        assert.equal(result.signal, null, "compiler signal");
        row.resolutions = resolveReceipts(log, installed);
        console.log("CPU_OFFSCREEN_TYPE_CASE " + JSON.stringify(row));
      }
      report.modes[mode] = classifyMode(rows);
    }
    const outcomes = Object.values(report.modes);
    assert.equal(outcomes.length, 2);
    if (outcomes.every(x => x === "accepted")) {
      report.status = "OFFSCREEN_TYPES_ACCEPTED";
      report.pass = true;
    } else if (outcomes.every(x => x === "html-only-type-exclusion")) {
      report.status = "OBSERVED_OFFSCREEN_TYPE_EXCLUSION";
    } else {
      report.status = "MIXED_OR_UNEXPECTED";
    }
  } catch (error) {
    report.error = { name: String(error?.name), message: String(error?.message ?? error).slice(0, 4096) };
  } finally {
    writeFileSync(resolve(evidence, "report.json"), JSON.stringify(report, null, 2) + "\n");
    console.log(JSON.stringify({ status: report.status, pass: report.pass, modes: report.modes, error: report.error }));
  }
  // A measured type exclusion is intentionally a specific red, not a green
  // compile. Worker runtime has its own separate acceptance and exit status.
  process.exitCode = report.pass ? 0 : report.status === "OBSERVED_OFFSCREEN_TYPE_EXCLUSION" ? 1 : 2;
}
main();
