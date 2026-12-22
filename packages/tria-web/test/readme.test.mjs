// Every TypeScript block of the README compiles, and the Tria side of its table runs.
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { existsSync, mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { stripTypeScriptTypes } from "node:module";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { initTriaSync, rgb, TriaEngine } from "../src/gpu.ts";
import { Element, fakePage } from "./shared.mjs";

const root = fileURLToPath(new URL("..", import.meta.url));
const readme = readFileSync(join(root, "README.md"), "utf8");
const blocks = (language, text = readme) =>
  [...text.matchAll(new RegExp("^```" + language + "\\n(.*?)^```$", "gms"))].map(([, code]) => code);
const table = readme.slice(readme.indexOf("<table>"), readme.indexOf("</table>"));
const examples = blocks("ts", table);

/** What the blocks take for granted. */
const GIVEN = `import type { GeometryOptions, GpuRenderer, MaterialId, NodeId, OrbitControls, TriaEngine } from "@tria-rs/web/gpu";
import type { rgb as Rgb } from "@tria-rs/web/gpu";
declare global {
  const engine: TriaEngine;
  const renderer: GpuRenderer;
  const canvas: HTMLCanvasElement;
  const rgb: typeof Rgb;
  const positions: Float32Array;
  const indices: Uint32Array;
  const material: MaterialId;
  const copper: MaterialId;
  const mesh: NodeId;
}
`;

function compiler() {
  const local = fileURLToPath(new URL("../../../node_modules/typescript/bin/tsc", import.meta.url));
  if (existsSync(local)) return [process.execPath, local];
  try {
    execFileSync("tsc", ["--version"]);
    return ["tsc"];
  } catch {
    return null;
  }
}

function typecheck([command, ...before], sources) {
  const folder = mkdtempSync(join(tmpdir(), "tria-readme-"));
  try {
    for (const [name, code] of Object.entries(sources)) writeFileSync(join(folder, name), code);
    const options = {
      extends: join(root, "tsconfig.json"),
      compilerOptions: {
        noEmit: true,
        rootDir: "/",
        // A block shows a value and need not use it.
        noUnusedLocals: false,
        noUnusedParameters: false,
        types: [],
        lib: ["ES2022", "DOM", "ESNext.Disposable"],
        paths: {
          "@tria-rs/web": [join(root, "src/index.ts")],
          "@tria-rs/web/gpu": [join(root, "src/gpu.ts")],
          "node:fs": [join(folder, "node.d.ts")],
        },
      },
      include: ["*.ts"],
    };
    writeFileSync(join(folder, "tsconfig.json"), JSON.stringify(options));
    execFileSync(command, [...before, "-p", folder], { encoding: "utf8" });
    return "";
  } catch (error) {
    return error.stdout || String(error);
  } finally {
    rmSync(folder, { recursive: true });
  }
}

test("the README has eleven examples next to three.js", () => {
  assert.equal(examples.length, 11);
  assert.equal(blocks("js", table).length, 11);
});

test("every TypeScript block of the README compiles", { skip: compiler() ? false : "there is no tsc" }, () => {
  const node = "export function readFileSync(path: URL): Uint8Array<ArrayBuffer>;\n";
  const sources = { "given.d.ts": GIVEN, "node.d.ts": node };
  const all = blocks("ts");
  assert.ok(all.length >= 14);
  all.forEach((code, i) => {
    // An import or export makes it a module, where await and own names are allowed.
    sources[`block${i + 1}.ts`] = `${code}\nexport {};\n`;
  });
  const errors = typecheck(compiler(), sources);
  assert.equal(errors, "");
  // The check itself notices a mistake.
  sources["wrong.ts"] = "engine.materials.create({ metalness: 1 });\nexport {};\n";
  assert.match(typecheck(compiler(), sources), /wrong\.ts.*metalness/);
});

test("the published types have a comment everywhere and no any", { skip: compiler() ? false : "there is no tsc" }, () => {
  const [command, ...before] = compiler();
  const folder = mkdtempSync(join(tmpdir(), "tria-types-"));
  try {
    const flags = ["--declaration", "--emitDeclarationOnly", "--sourceMap", "false", "--outDir", folder];
    execFileSync(command, [...before, "-p", root, ...flags], { encoding: "utf8" });
    const missing = [];
    for (const name of readdirSync(folder)) {
      let previous = "";
      for (const line of readFileSync(join(folder, name), "utf8").split("\n")) {
        const comment = /^\s*(\/?\*|\/\/)/.test(line);
        if (!comment && /\bany\b/.test(line)) missing.push(`${name}: any in ${line}`);
        // Exported names and the members of classes and interfaces.
        const member = /^(export (?!type \*|\{)|    (?!private|protected|constructor|readonly \[K|\[|#|\}|\/))/.test(line);
        if (member && !comment && !previous.trimEnd().endsWith("*/")) missing.push(`${name}: ${line}`);
        previous = line;
      }
    }
    assert.deepEqual(missing, []);
  } finally {
    rmSync(folder, { recursive: true });
  }
});

test("the examples of the table run in their order", async (t) => {
  initTriaSync(readFileSync(new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)));
  const page = fakePage(t);
  const glb = readFileSync(new URL("../../../crates/tria-assets/fixtures/ribbon.glb", import.meta.url));
  const saved = { fetch: globalThis.fetch, createImageBitmap: globalThis.createImageBitmap, OffscreenCanvas: globalThis.OffscreenCanvas };
  t.after(() => Object.assign(globalThis, saved));
  document.baseURI = "https://example.org/";
  globalThis.fetch = async () => new Response(glb);
  globalThis.createImageBitmap = async () => ({ width: 1, height: 1, close() {} });
  globalThis.OffscreenCanvas = class {
    getContext() {
      return { canvas: this, drawImage() {}, getImageData: () => ({ data: new Uint8ClampedArray(4) }) };
    }
  };

  const engine = new TriaEngine(200, 100);
  const canvas = new Element();
  const material = engine.materials.create();
  let drawn = 0;
  const renderer = { state: "ready", render: () => (drawn += 1), free: () => (renderer.state = "freed") };
  // The names of the file differ from those of a robot.
  const code = examples.join("\n").replace('"Walk"', '"Lift and billow"').replace('"Head"', '"Lift"');
  const cleaning = code.lastIndexOf("engine.scene.remove(mesh)");
  assert.ok(cleaning > 0);
  const lines = [];
  const names = { engine, canvas, renderer, rgb, material, page, console: { log: (...all) => lines.push(all) } };
  names.positions = Float32Array.from([0, 0, 0, 1, 0, 0, 0, 1, 0]);
  names.indices = Uint32Array.from([0, 1, 2]);
  names.look = (values) => {
    page.tick(0);
    page.tick(50);
    assert.equal(drawn, 2);
    assert.ok(values.robot.time > 0 && values.head !== undefined && values.box !== null);
    engine.camera.lookAt({ eye: [0, 1, 4], target: [0, 1, 0] });
    engine.scene.setVisible(values.robot.root, false);
    canvas.dispatchEvent(Object.assign(new Event("click"), { offsetX: 100, offsetY: 50 }));
    assert.equal(lines[0][0], "ball");
  };
  const AsyncFunction = (async () => {}).constructor;
  const source = `${code.slice(0, cleaning)}\nlook({ robot, head, box });\n${code.slice(cleaning)}`;
  const run = new AsyncFunction(...Object.keys(names), `${stripTypeScriptTypes(source)}\nreturn { loop };`);
  const { loop } = await run(...Object.values(names));
  assert.equal(loop.running, false);
  assert.equal(canvas.style.touchAction, "pan-y");
});
