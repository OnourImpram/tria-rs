#!/usr/bin/env node
// Test-only R36 real-browser content-box ray/pixel witness.
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { createServer } = require("node:http");
const { readFile, readdir, realpath, mkdir, writeFile } = require("node:fs/promises");
const { resolve, relative, sep, extname } = require("node:path");
const { isDeepStrictEqual } = require("node:util");

// Exact independently audited final R35 fresh package. These pins come from
// the successful producing job, never the runtime report or candidate contents.
const REFERENCE = Object.freeze({
  sourceCommit: "a33a6c9db66edbfacb0b170a12b2d2a06b3ab32a",
  sourceTree: "551e286c78712466cd5bc885eec445d7d05cc2ed",
  engineBlob: "3e3dce26cdabf2c98616b99c2d5f209b436b22d1",
  engineSourceBytes: 66807,
  engineSourceSha256: "8d294be51c283e74e4ee82d644341bd12c4125260ddfddbdf56d35c4e2371592",
  final: Object.freeze({
    "commit": "8ddb7fa709a0bbf0122143e6a5ab8f1b3995a54b",
    "tree": "63c88f31b2bdd3512353b1bf6251c839c90cd92e",
    "run": 51667174298,
    "job": 159710371133,
    "artifact": 17801893627,
    "archiveBytes": 4872600,
    "archiveSha256": "a0e8db3228bf7ef3ea221a9efa83b741f6a99234112d98d12534adfc336853db",
    "npmBytes": 2417726,
    "npmSha256": "3ea3fd123000b83b670d0c7d937e215ef593d95be9a2deb8e1a13b8d0543747a",
    "npmReportSha256": "0cb0a1b7c7fbcbcd7a35540fd773816e757f293b33a4d1b84f10e30d582f994d",
    "npmMembers": 65,
    "bindingSha256": "051b18981cf12f16c5e234c033fd164acf66c3c7b19ce274137f579be6886af9",
    "bindingInputSha256": "7e0fa5a5094841c0eef5a87693b0516e927624ebdd26e1509030347c682c1790",
    "bindingInputs": 208,
    "bindingOutputs": 11,
    "engineJsSha256": "91d8bcb1235b12a0b6a63601d2d76ec8f2c5d97db49e53eeb4aaa87b1cfd2ed6",
    "cpuWasmSha256": "a11117a3444b7c80dfe7bc07ef964a55b3309e5e84b5978937c6ca4c9f0d9e1d",
    "assetWasmSha256": "3c813794df6b21619676f2bd0d0e5df7ef38fc7dadb4af0bfdf6f2ed96cb7648"
  }),
});
const W = 128, H = 96;
const ENTRIES = ["cpu", "asset-module"];
const LAYOUTS = {
  plain: { client: [64,48], rect: [70,54], boxSizing: "content-box", width: "64px", height: "48px", padding: ["0px","0px","0px","0px"] },
  padded: { client: [96,96], rect: [102,102], boxSizing: "content-box", width: "64px", height: "48px", padding: ["16px","16px","24px","24px"] },
  borderBox: { client: [96,96], rect: [102,102], boxSizing: "border-box", width: "102px", height: "102px", padding: ["16px","16px","24px","24px"] },
  zeroContent: { client: [32,96], rect: [38,102], boxSizing: "content-box", width: "0px", height: "48px", padding: ["16px","16px","24px","24px"] },
  zeroPlain: { client: [0,48], rect: [6,54], boxSizing: "content-box", width: "0px", height: "48px", padding: ["0px","0px","0px","0px"] },
};
const RAW_KEYS = ["before", "after", ...Object.keys(LAYOUTS).map(n => "canvas-" + n)];
const sha = b => createHash("sha256").update(b).digest("hex");
const blob = b => createHash("sha1").update("blob " + b.length + "\0").update(b).digest("hex");
const item = b => ({ bytes: b.length, sha256: sha(b) });
const eq = isDeepStrictEqual;
const errorInfo = e => ({ name: e?.name ?? "Error", message: String(e?.message ?? e) });
const finiteVec = (v, n) => Array.isArray(v) && v.length === n && v.every(Number.isFinite);

async function inventory(root) {
  const files = {};
  async function visit(dir) {
    for (const row of await readdir(dir, { withFileTypes: true })) {
      const pathname = resolve(dir, row.name);
      assert.ok(!row.isSymbolicLink(), "package symlink");
      if (row.isDirectory()) await visit(pathname);
      else {
        assert.ok(row.isFile(), "unexpected package entry");
        const key = relative(root, pathname).split(sep).join("/");
        files[key] = item(await readFile(pathname));
      }
    }
  }
  await visit(root);
  return files;
}

async function verifyPackage() {
  const p = REFERENCE.final;
  assert.ok(p, "R36 requires exact audited final R35 package pins");
  for (const key of ["commit","tree"]) assert.match(p[key], /^[0-9a-f]{40}$/);
  for (const key of ["archiveSha256","npmSha256","npmReportSha256","bindingSha256","bindingInputSha256",
    "engineJsSha256","cpuWasmSha256","assetWasmSha256"]) assert.match(p[key], /^[0-9a-f]{64}$/);
  for (const key of ["run","job","artifact","archiveBytes","npmBytes","npmMembers","bindingInputs","bindingOutputs"]) assert.ok(Number.isSafeInteger(p[key]) && p[key] > 0);
  const root = await realpath(process.env.TRIA_R36_PACKAGE_DIR);
  const reportBytes = await readFile(process.env.TRIA_R36_PACKAGE_REPORT);
  assert.equal(sha(reportBytes), p.npmReportSha256);
  const report = JSON.parse(reportBytes);
  assert.equal(report.name, "@tria-rs/web");
  assert.equal(report.version, "1.0.0");
  assert.equal(report.archiveSha256, p.npmSha256);
  const expected = {};
  for (const { path, bytes, sha256 } of report.files) {
    assert.ok(!Object.hasOwn(expected, path) && !path.startsWith("/") && !path.split("/").includes(".."));
    expected[path] = { bytes, sha256 };
  }
  const got = await inventory(root);
  assert.equal(Object.keys(got).length, p.npmMembers);
  assert.equal(report.files.length, p.npmMembers);
  assert.deepEqual(got, expected);
  assert.equal(Object.values(got).reduce((sum,f)=>sum+f.bytes,0), report.unpackedBytes);
  const manifest=JSON.parse(await readFile(resolve(root,"package.json")));
  assert.equal(manifest.name,"@tria-rs/web");
  assert.equal(manifest.version,"1.0.0");
  assert.equal(manifest.exports["."].import,"./dist/index.js");
  assert.equal(manifest.exports["./gpu"].import,"./dist/gpu.js");
  const source = await readFile(resolve(root, "src/engine.ts"));
  assert.equal(blob(source), REFERENCE.engineBlob);
  assert.deepEqual(item(source), { bytes: REFERENCE.engineSourceBytes, sha256: REFERENCE.engineSourceSha256 });
  assert.equal(got["dist/engine.js"].sha256, p.engineJsSha256);
  assert.equal(got["wasm/tria_wasm_bg.wasm"].sha256, p.cpuWasmSha256);
  assert.equal(got["wasm/tria_wasm_gpu_bg.wasm"].sha256, p.assetWasmSha256);
  const bindingBlob = await readFile(resolve(root, "wasm/BUILD_BINDING.json"));
  assert.equal(sha(bindingBlob), p.bindingSha256);
  const binding = JSON.parse(bindingBlob);
  assert.equal(binding.schema, "tria-build-input-binding-v1");
  assert.equal(binding.kind, "web");
  assert.equal(binding.mode, "fresh_build");
  assert.equal(binding.inputs.sha256, p.bindingInputSha256);
  assert.equal(Object.keys(binding.inputs.files).length, p.bindingInputs);
  assert.equal(Object.keys(binding.outputs).length, p.bindingOutputs);
  const canonical=Object.fromEntries(Object.entries(binding.inputs.files).sort(([a],[b])=>a<b?-1:a>b?1:0));
  assert.equal(sha(Buffer.from(JSON.stringify(canonical))),p.bindingInputSha256);
  for (const [k, h] of Object.entries(binding.outputs)) {
    assert.ok(k.startsWith("packages/tria-web/"));
    assert.equal(got[k.slice("packages/tria-web/".length)].sha256, h, "bound output " + k);
  }
  return { root, files: got, identity: { reference: REFERENCE, npmMembers: p.npmMembers,
    engineBlob: blob(source), engineJs: got["dist/engine.js"].sha256,
    wasm: { cpu: p.cpuWasmSha256, asset: p.assetWasmSha256 }, binding: p.bindingSha256 } };
}

function rgbaPixel(bytes, x, y) {
  return Array.from(bytes.subarray(4 * (y * W + x), 4 * (y * W + x + 1)));
}
function requireRay(r) {
  assert.ok(r && finiteVec(r.origin,3) && finiteVec(r.direction,3));
  assert.ok(Math.abs(Math.hypot(...r.direction) - 1) < 1e-5, "unit ray");
}
function requirePick(hit, id) {
  assert.ok(hit && hit.nodeId === id && finiteVec(hit.position,3) && finiteVec(hit.uv,2));
  assert.ok(Number.isFinite(hit.depth) && hit.depth >= 0 && hit.depth < 1);
  assert.equal(hit.primitive.kind, "triangle");
  assert.ok(Number.isInteger(hit.primitive.index) && hit.primitive.index >= 0);
}
function classifyTarget(q, direct) {
  const padded = ["padded","borderBox"].map(name => {
    const v = q[name];
    const old = eq(v.centerRay, direct.oldPaddedRay) && v.centerPick === null && eq(v.rightPick, direct.wrongRightPick);
    const good = eq(v.centerRay, direct.centerRay) && eq(v.centerPick, direct.centerPick) && v.rightPick === null;
    return { name, old, good };
  });
  const z = q.zeroContent;
  const zero = { name: "zeroContent", old: eq(z.zeroRay, direct.oldZeroRay) && eq(z.zeroPick, direct.wrongZeroPick),
    good: z.zeroRay === null && z.zeroPick === null };
  const rows = [...padded, zero];
  if (rows.every(r => r.old && !r.good)) return { classification: "confirmed_guarded_red", rows };
  if (rows.every(r => r.good && !r.old)) return { classification: "no_gap_observed", rows };
  return { classification: "inconclusive", rows };
}

// Pure guard: independently compare archived raw pixels and actual DOM/native
// query results. Never accept a generic exception or an unexpected mismatch.
function validateCase(row, raw, entry, origin) {
  assert.equal(row.schema, 1);
  assert.equal(row.entry, entry);
  assert.deepEqual(row.scope, { windowType: "object", documentType: "object", secureContext: true,
    href: origin + "/scene/?entry=" + entry, devicePixelRatio: 1, moduleVersion: "1.0.0" });
  assert.ok(Number.isSafeInteger(row.geometry));
  assert.deepEqual(row.names, ["red-center","green-old-right-edge","blue-old-zero-content"]);
  assert.equal(new Set(row.ids).size, 3);
  assert.ok(row.ids.every(Number.isSafeInteger));
  const halfHeight = 4 * Math.tan(Math.PI / 6);
  const point = (x,y) => [(x/W*2-1)*halfHeight*W/H,(1-y/H*2)*halfHeight,0];
  const positions = [[0,0,0],point(85.5,24.5),point(0.5,24.5)];
  assert.ok(row.positions.length===3 && row.positions.every((p,i)=>finiteVec(p,3)&&
    p.every((v,j)=>Math.abs(v-positions[i][j])<1e-12)));
  assert.deepEqual(Object.keys(row.layouts), Object.keys(LAYOUTS));
  for (const [name, expected] of Object.entries(LAYOUTS)) {
    assert.deepEqual(row.layouts[name], { actualCanvas: true, connected: true, physical: [W,H],
      client: expected.client, offset: expected.rect, rect: expected.rect, boxSizing: expected.boxSizing,
      width: expected.width, height: expected.height, padding: expected.padding,
      border: ["3px","3px","3px","3px"], transform: "none" });
  }
  assert.deepEqual(Object.keys(raw).sort(), [...RAW_KEYS].sort());
  const rgba = raw.before;
  assert.equal(rgba.length, W * H * 4);
  assert.ok(rgba.equals(raw.after), "same scene after queries");
  for (const name of RAW_KEYS) {
    assert.equal(raw[name].length, W * H * 4);
    assert.ok(raw[name].equals(rgba), "actual canvas/reference pixels " + name);
  }
  let nonblank = 0;
  for (let i = 0; i < rgba.length; i += 4) {
    assert.equal(rgba[i+3], 255);
    if (rgba[i] || rgba[i+1] || rgba[i+2]) nonblank++;
  }
  assert.ok(nonblank > 0 && nonblank < W * H);
  assert.ok(Number.isSafeInteger(row.initialFrame) && row.initialFrame >= 0);
  assert.equal(row.before.frame, row.initialFrame + 1);
  assert.equal(row.before.nodes, 3);
  assert.deepEqual(row.before.viewport, [W,H]);
  assert.deepEqual(row.before.sceneIds, row.ids);
  assert.ok(row.before.matrices.length === 3 && row.before.matrices.every(v => finiteVec(v,16)));
  row.before.matrices.forEach((v,i)=>assert.deepEqual(v.slice(12,15),row.positions[i].map(Math.fround)));
  assert.deepEqual(row.before.camera.eye, [0,0,4]);
  assert.deepEqual(row.before.camera.target, [0,0,0]);
  assert.deepEqual(row.before.up, [0,1,0]);
  assert.ok(typeof row.before.sceneJson === "string" && row.before.sceneJson.length > 0);
  assert.deepEqual(row.afterQueries, row.before, "queries do not advance frames or mutate scene/camera");
  assert.deepEqual(row.afterRender, { ...row.before, frame: row.before.frame + 1 });
  const d = row.direct;
  [d.centerRay,d.oldPaddedRay,d.oldZeroRay,d.outsideRay,d.centerPhysicalRay].forEach(requireRay);
  assert.deepEqual(d.centerPhysicalRay, d.centerRay);
  assert.ok(!eq(d.centerRay,d.oldPaddedRay) && !eq(d.centerRay,d.oldZeroRay) && !eq(d.oldPaddedRay,d.oldZeroRay));
  requirePick(d.centerPick, row.ids[0]);
  requirePick(d.wrongRightPick, row.ids[1]);
  requirePick(d.wrongZeroPick, row.ids[2]);
  assert.equal(d.wrongCenterPick, null, "nonvacuous wrong-pixel miss");
  assert.equal(d.rightOutsidePick, null);
  const pixels = { center: rgbaPixel(rgba,64,48), wrongCenter: rgbaPixel(rgba,42,24),
    wrongRight: rgbaPixel(rgba,85,24), wrongZero: rgbaPixel(rgba,0,24), corner: rgbaPixel(rgba,0,95) };
  assert.deepEqual(pixels, { center:[255,0,0,255], wrongCenter:[0,0,0,255],
    wrongRight:[0,255,0,255], wrongZero:[0,0,255,255], corner:[0,0,0,255] });
  assert.deepEqual(d.pixels, pixels);
  const q = row.queries;
  assert.deepEqual(Object.keys(q), Object.keys(LAYOUTS));
  assert.deepEqual(q.plain.centerRay, d.centerRay);
  assert.deepEqual(q.plain.centerPick, d.centerPick);
  assert.equal(q.plain.rightPick, null);
  assert.deepEqual(q.plain.outsideRay, d.outsideRay, "outside continuous ray remains supported");
  assert.ok(Object.values(q.zeroPlain).every(v => v === null), "actual unpadded zero-width control");
  for (const v of Object.values(q)) {
    assert.equal(v.leftOutsidePick,null);
    assert.equal(v.bottomOutsidePick,null);
  }
  const target = classifyTarget(q,d);
  assert.notEqual(target.classification,"inconclusive","mixed or unexpected content-box result");
  return { ...target, nonblank, raw: Object.fromEntries(Object.entries(raw).map(([key,b]) => [key,item(b)])) };
}

async function main() {
  const { chromium } = require("playwright");
  const evidence = resolve(process.env.TRIA_R36_CONTENT_BOX_EVIDENCE_DIR);
  await mkdir(evidence, { recursive: false });
  const report = { schema: 1, status: "INCONCLUSIVE", pass: false, cases: [], requests: [], errors: [],
    scope: "Actual genuine Chromium DOM, both public module CPU paths, explicit content-box offsets only. No GPU, CSS transforms or event-offset semantics." };
  let pkg, server, browser;
  try {
    pkg = await verifyPackage();
    report.package = pkg.identity;
    const fixture = await readFile(resolve(__dirname,"r36-css-content-box-fixture.mjs"));
    report.fixture = item(fixture);
    const routes = report.requests;
    server = createServer(async (req,res) => {
      const url = new URL(req.url, "http://127.0.0.1");
      routes.push({ method: req.method, url: url.pathname + url.search });
      const send = (code,type,b) => { res.writeHead(code,{"Content-Type":type,"Cache-Control":"no-store"});res.end(b); };
      try {
        if (req.method !== "GET") return send(405,"text/plain","GET only");
        if (url.pathname === "/scene/") return send(200,"text/html","<!doctype html><meta charset=utf-8><title>R36 content-box queries</title><body></body>");
        if (url.pathname === "/favicon.ico") return send(204,"text/plain","");
        if (url.pathname === "/fixtures/r36-css-content-box-fixture.mjs" && !url.search)
          return send(200,"text/javascript",fixture);
        if (!url.search && ["/dist/","/wasm/"].some(prefix => url.pathname.startsWith(prefix))) {
          const file = resolve(pkg.root, "."+url.pathname);
          assert.ok(file.startsWith(pkg.root+sep));
          const key = relative(pkg.root,file).split(sep).join("/");
          assert.ok(Object.hasOwn(pkg.files,key), "unlisted package route");
          const data = await readFile(file);
          assert.deepEqual(item(data),pkg.files[key]);
          return send(200,extname(file)===".wasm"?"application/wasm":"text/javascript",data);
        }
        return send(404,"text/plain","unlisted route");
      } catch (e) {
        report.errors.push({ route:url.pathname,error:errorInfo(e) });
        return send(500,"text/plain","fixture route failed");
      }
    });
    await new Promise((done,fail)=>{server.once("error",fail);server.listen(0,"127.0.0.1",done);});
    const origin = "http://127.0.0.1:"+server.address().port;
    report.origin = origin;
    browser = await chromium.launch({ headless:true });
    report.browser = browser.version();
    report.node = process.version;
    for (const entry of ENTRIES) {
      let ctx;const start = routes.length;
      let row = { schema:1,entry,verified:false };
      try {
        ctx = await browser.newContext({ viewport:{width:800,height:600},deviceScaleFactor:1 });
        const page = await ctx.newPage();
        const pageErrors=[],otherOrigins=[],failedRequests=[];
        page.on("pageerror",e=>pageErrors.push(errorInfo(e)));
        page.on("request",r=>{if(new URL(r.url()).origin!==origin)otherOrigins.push(r.url());});
        page.on("requestfailed",r=>failedRequests.push({url:r.url(),error:r.failure()?.errorText}));
        await page.goto(origin+"/scene/?entry="+entry);
        row = await page.evaluate(async entry=>{
          const { runQueries } = await import("/fixtures/r36-css-content-box-fixture.mjs");
          return runQueries(entry);
        },entry);
        row.pageErrors=pageErrors;row.otherOrigins=otherOrigins;row.failedRequests=failedRequests;
        assert.deepEqual(pageErrors,[]);
        assert.deepEqual(otherOrigins,[]);
        assert.deepEqual(failedRequests,[]);
        const raw = {};
        assert.deepEqual(Object.keys(row.rgba).sort(),[...RAW_KEYS].sort());
        for (const key of RAW_KEYS) {
          const list=row.rgba[key];
          assert.ok(Array.isArray(list)&&list.length===W*H*4&&list.every(v=>Number.isInteger(v)&&v>=0&&v<=255));
          raw[key]=Buffer.from(list);
          await writeFile(resolve(evidence,entry+"-"+key+".rgba"),raw[key]);
        }
        delete row.rgba;
        row.guard = validateCase(row,raw,entry,origin);
        row.requests = routes.slice(start);
        const urls = row.requests.map(r=>r.url);
        assert.ok(row.requests.every(r=>r.method==="GET"));
        assert.ok(urls.includes("/scene/?entry="+entry));
        assert.ok(urls.includes("/fixtures/r36-css-content-box-fixture.mjs"));
        const suffix=entry==="cpu"?"":"_gpu",other=entry==="cpu"?"_gpu":"";
        assert.ok(urls.includes("/dist/"+(entry==="cpu"?"index.js":"gpu.js")));
        assert.ok(urls.includes("/wasm/tria_wasm"+suffix+"_bg.wasm"));
        assert.ok(!urls.includes("/wasm/tria_wasm"+other+"_bg.wasm"));
        row.verified=true;
      } catch (e) {
        delete row.rgba;
        row.verified=false;row.error=errorInfo(e);
      } finally {
        if (ctx) await ctx.close();
      }
      report.cases.push(row);
      await writeFile(resolve(evidence,entry+"-case.json"),JSON.stringify(row,null,2)+"\n");
    }
    assert.deepEqual(report.errors,[]);
    assert.ok(report.requests.every(r=>r.method==="GET"&&(r.url==="/favicon.ico"||
      ENTRIES.some(e=>r.url==="/scene/?entry="+e)||r.url==="/fixtures/r36-css-content-box-fixture.mjs"||
      r.url.startsWith("/dist/")||r.url.startsWith("/wasm/"))));
    const functional = rows=>rows.filter(r=>r.url!=="/favicon.ico");
    assert.deepEqual(functional(report.requests),functional(report.cases.flatMap(r=>r.requests??[])));
    assert.deepEqual(await inventory(pkg.root),pkg.files,"installed package unchanged");
    if (report.cases.length===2 && report.cases.every(r=>r.verified&&r.guard.classification==="confirmed_guarded_red"))
      report.status="OBSERVED_CONTENT_BOX_QUERY_MISMATCH";
    else if (report.cases.length===2 && report.cases.every(r=>r.verified&&r.guard.classification==="no_gap_observed")) {
      report.status="CONTENT_BOX_QUERIES_SUPPORTED";report.pass=true;
    }
  } catch(e) { report.error=errorInfo(e); }
  finally {
    try { if(browser)await browser.close();if(server)await new Promise((done,fail)=>server.close(e=>e?fail(e):done())); }
    catch(e){report.cleanupError=errorInfo(e);report.status="INCONCLUSIVE";report.pass=false;}
    await writeFile(resolve(evidence,"report.json"),JSON.stringify(report,null,2)+"\n");
    console.log(JSON.stringify({status:report.status,pass:report.pass,cases:report.cases.length}));
  }
  return report.status==="CONTENT_BOX_QUERIES_SUPPORTED"?0:report.status==="OBSERVED_CONTENT_BOX_QUERY_MISMATCH"?1:2;
}
// Pure synthetic target classification controls only. These do not instantiate
// Tria, a canvas, Chromium, or claim actual layout behavior.
function selfTest() {
  const d={ centerRay:{ray:1},oldPaddedRay:{ray:2},oldZeroRay:{ray:3},
    centerPick:{id:1},wrongRightPick:{id:2},wrongZeroPick:{id:3} };
  const old={ centerRay:d.oldPaddedRay,centerPick:null,rightPick:d.wrongRightPick };
  const good={ centerRay:d.centerRay,centerPick:d.centerPick,rightPick:null };
  const zOld={ zeroRay:d.oldZeroRay,zeroPick:d.wrongZeroPick },zGood={ zeroRay:null,zeroPick:null };
  const check=(p,b,z,want)=>assert.equal(classifyTarget({padded:p,borderBox:b,zeroContent:z},d).classification,want);
  check(old,old,zOld,"confirmed_guarded_red");
  check(good,good,zGood,"no_gap_observed");
  check(old,good,zOld,"inconclusive");
  check(good,good,zOld,"inconclusive");
  check(old,old,zGood,"inconclusive");
  check({...old,rightPick:null},old,zOld,"inconclusive");
  check({...good,centerPick:{id:2}},good,zGood,"inconclusive");
  check({...old,centerRay:{ray:99}},old,zOld,"inconclusive");
  console.log("Pure target-classification controls: 2 positives, 6 negatives; no product/browser execution.");
}
module.exports = { validateCase, classifyTarget, LAYOUTS, RAW_KEYS, REFERENCE };
if (require.main===module) {
  if (process.argv.slice(2).join(" ")==="--self-test") selfTest();
  else main().then(code=>{process.exitCode=code;},e=>{console.error(e);process.exitCode=2;});
}
