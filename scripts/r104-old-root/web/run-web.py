#!/usr/bin/env python3
"""Shared R104 OLD source/installed Web proof: one existing canonical npm tar, no builds."""
import argparse
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import runpy
import sys
import tarfile
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from common import B, B_TREE, capture, dump, git, manifest, need, sha, sha_file, verify_lane

PATCHES = [
    ("sdk-web.patch", "103912ea8319d36ab4b5b51d390985a0b6da319f4abb672142ebfa09317ae3ab"),
    ("assets-native.patch", "6cf2804f4bee37869c80efeefebeeffe43bb42ba5bd8b1321f775cd65ad5c00f"),
    ("assets-web.patch", "53ca5390879b7660a69b153675a45ef6dadbaf426fb097f2b466d8a886142dd5"),
]
TREE = "a601f564d25c5038bc52ba4cea8c84659e23cc8e"
CHANGED = {
    "crates/tria/tests/r104_dds_bc2.rs": "9e00d495a761e24b37e13e202f770103c6c882b7",
    "packages/tria-web/test/r104-dds-bc2.test.mjs": "d48563bd65ede15618e6d60ea359edeecfcfa37c",
    "packages/tria-web/test/r104-uv-range-update.test.mjs": "5624abba6836fcdbc2a1998af27e96d4fd5a20f3",
    "packages/tria-web/test/r104-uv-range-update.types.ts": "6e8292acccf0428bdbcb6a024609237133ec742b",
    "scripts/r104-dds-bc2-official.mjs": "84e5a811e6ba62d69512633ef96da9c439da6f67",
    "scripts/verify-r104-dds-bc2-web.py": "acda92eb32279d7b4b86086141969c9c4c7f8770",
    "scripts/verify-r104-dds-bc2.py": "69c480a933a13aab1e6fe981abe894f6f5ce6908",
    "scripts/verify-r104-uv-range-update.py": "3558f4a272c274f533b81706e0d030be17602cc1",
}
OUTER_SHA = "3c81ddf0d7f1696f7db6144e6d6e61a5224064de1dd68fc599f4cbbb731886e6"
CANON_SHA = "b833184d47883bd4122d459df09b38807c63401b79cd9aacf5f55b74fb57b72b"
REPORT_SHA = "816c225e923d646698449db0512ae901dd44effbaaed487f211a10423f18c589"
EMIT_SHA = "2930e3da82ef87acdd0a29a1c3dadc79538a1a5cdce4de8013d296a2eee7fffd"
INPUT_SHA = "cc7590fb7d390d1b5cc68af295a7bdbab316a30e6ca0c26a688821d6a2047c24"
BINDING_SHA = "7466ddb069a76f5479742b7e1105f4b5eeb64b3c4860a2172a5eb024af5271ac"
OLD_SDK_MARKER = "405422d8177cd30f125cfba8e8cd0a609fd39dc7bd96b4734612c97674826977"
OLD_ASSET_MARKER = "e6fa46e64b1489899053926f42b52967785a18b48c086d6d9f014e51b1f18a98"
SDK_GUARD = "8b6197325e7b72670cb29586d0f34378296fe5f35330ce5cfac45650a3c24778"
ASSET_GUARD = "8dd8a8fd0958485972c070e3afdf0b68381215ffbc643ba383e3bf9ce06b3436"
ASSET_NATIVE_GUARD = "799ecb23c40f90f9b0028b08234370f9f4b59291fcc2c4f090439a29c1960af4"
SOURCE_ASSET = "fe09a7c31b15f8c45af026c793737007b4ec20217a432701d3a3411bdbdcfd25"
INST_ASSET = "9d63f7d6651c2272c8bfd8b0232b32e23a13d48b027e64c3709b9fa18c298e99"
SDK_RUNTIME = "r104-uv-range-update.test.mjs"
SDK_TYPES = "r104-uv-range-update.types.ts"
ASSET_RUNTIME = "r104-dds-bc2.test.mjs"


def artifact_origin(out, diagnostic, web):
    # Root's prepare owns the one authenticated artifact retrieval. An optional
    # complete accompanying metadata triplet is verified and preserved if
    # supplied; no network request is made here. Exact original outer digest
    # and size always identify accepted main artifact 18348814996.
    meta_names=("provider-main-run.json","provider-main-job.json","provider-main-artifacts.json")
    metadata=[diagnostic.parent / name for name in meta_names]
    present=[p.is_file() for p in metadata]
    if all(present):
        run,job,arts=(json.loads(p.read_bytes()) for p in metadata)
        need((run["id"],run["head_sha"],run["status"],run["conclusion"]) ==
             (53008637816,B,"completed","success"),"accepted exact main run")
        need((job["id"],job["run_id"],job["status"],job["conclusion"]) ==
             (164132625815,53008637816,"completed","success"),"accepted exact main Linux job")
        need(len([s for s in job["steps"] if 1<=s["number"]<=28])==28 and
             all(s["conclusion"]=="success" for s in job["steps"]),"main all steps success")
        matches=[a for a in arts["artifacts"] if a["id"]==18348814996]
        need(len(matches)==1,"exact main artifact identity")
        a=matches[0]
        need((a["name"],a["size_in_bytes"],a["digest"],a["expired"]) ==
             ("tria-linux-diagnostics",58455006,"sha256:"+OUTER_SHA,False),"exact artifact metadata")
        for path in metadata:
            (out/path.name).write_bytes(path.read_bytes())
    else:
        need(not any(present),"partial provider metadata triplet")
    need(diagnostic.stat().st_size == 58455006 and sha_file(diagnostic) == OUTER_SHA, "original outer bytes")
    with zipfile.ZipFile(diagnostic) as z:
        ns = z.namelist()
        need(len(ns) == len(set(ns)) == 1000 and z.testzip() is None, "original diagnostic safe inventory/CRC")
        tar = z.read("npm/tria-rs-web-1.0.0.tgz")
        report_raw = z.read("npm/web-package-report.json")
    need(len(tar) == 3463024 and sha(tar) == CANON_SHA and sha(report_raw) == REPORT_SHA,
         "exact canonical and report")
    report = json.loads(report_raw)
    need(report["archiveBytes"] == len(tar) and report["archiveSha256"] == CANON_SHA, "canonical report origin")
    with tarfile.open(fileobj=io.BytesIO(tar), mode="r:gz") as t:
        members = t.getmembers()
        need(all(m.isfile() and m.name.startswith("package/") and ".." not in PurePosixPath(m.name).parts
                 for m in members), "safe canonical package files")
        files = {m.name.removeprefix("package/"): t.extractfile(m).read() for m in members}
    need(len(members) == len(files) == 70, "exact canonical package inventory")
    inv = [dict(path=k, bytes=len(v), sha256=sha(v)) for k, v in sorted(files.items())]
    need(inv == report["files"], "literal canonical member manifest")
    need(all((web / k).read_bytes() == v for k, v in files.items() if not k.startswith("dist/")),
         "every nonemitted canonical byte exact accepted source")
    emits = {k: sha(v) for k, v in files.items() if k.startswith("dist/")}
    need(len(emits) == 30 and sha(json.dumps(emits, sort_keys=True, separators=(",", ":")).encode()) == EMIT_SHA,
         "exact actual 30 emitted declarations/runtime/sourcemaps")
    (out / "canonical-old-main.tgz").write_bytes(tar)
    (out / "canonical-old-main-package-report.json").write_bytes(report_raw)
    origin = {"artifact": 18348814996, "run": 53008637816, "job": 164132625815, "head": B, "tree": B_TREE,
              "outerBytes": diagnostic.stat().st_size, "outerSHA": OUTER_SHA, "canonicalBytes": len(tar),
              "canonicalSHA": CANON_SHA, "canonicalReportSHA": REPORT_SHA, "members": 70,
              "emittedFiles": 30, "emittedDigest": EMIT_SHA, "canonicalNonEmitExactSource": True,
              "providerMetadataTripletVerifiedByRunner": all(present), "authenticatedArtifactRetrievalOwnedByPrepare": True}
    dump(out / "canonical-origin.json", origin)
    return files, origin


def literal_markers(result, prefix, count, expected_sha, out, name):
    rows = [line[len(prefix):] for line in result.stdout.splitlines() if line.startswith(prefix)]
    need(len(rows) == count and sha(b"\n".join(rows)) == expected_sha, f"{name} literal marker oracle")
    (out / f"{name}.raw.jsonl").write_bytes(b"\n".join(rows))
    return rows


def asset_convert(original):
    pairs = [
        (b'"../src/index.ts"', b'"@tria-rs/web"'),
        (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
        (b'new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)', b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
        (b'new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)', b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
    ]
    need(sha(original) == SOURCE_ASSET, "asset source fixture hash")
    converted = original
    for before, after in pairs:
        need(converted.count(before) == 1 and after not in converted, "literal asset import replacement")
        converted = converted.replace(before, after)
    need(sha(converted) == INST_ASSET, "installed asset fixture hash")
    reverse = converted
    for before, after in reversed(pairs):
        need(reverse.count(after) == 1 and before not in reverse, "inverse asset import replacement")
        reverse = reverse.replace(after, before)
    need(reverse == original, "asset inverse exact source")
    return converted


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("host", "lane", "out", "diagnostic", "consumer"):
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    host, lane, out, diagnostic, consumer = (getattr(a, n).resolve() for n in ("host","lane","out","diagnostic","consumer"))
    origin = verify_lane(host, lane, out, [(HERE / name, h) for name, h in PATCHES], CHANGED, TREE)
    web = lane / "packages/tria-web"
    names = set(git(lane, "ls-files").splitlines())
    sys.path.insert(0, str(lane / "scripts"))
    from web_sources import verify_current
    binding = verify_current(lane, names, require_tracked=True)
    need(binding["mode"] == "fresh_build" and binding["inputs"]["sha256"] == INPUT_SHA
         and len(binding["inputs"]["files"]) == 453 and len(binding["outputs"]) == 11, "old Web binding")
    need(sha_file(web / "wasm/BUILD_BINDING.json") == BINDING_SHA, "exact accepted binding file")
    files, canonical_origin = artifact_origin(out, diagnostic, web)
    sdk_path = lane / "scripts/verify-r104-uv-range-update.py"
    asset_path = lane / "scripts/verify-r104-dds-bc2-web.py"
    need(sha_file(sdk_path) == SDK_GUARD and sha_file(asset_path) == ASSET_GUARD
         and sha_file(lane / "scripts/verify-r104-dds-bc2.py") == ASSET_NATIVE_GUARD, "exact frozen guards")
    sdk = runpy.run_path(str(sdk_path), run_name="r104_sdk_guard")
    assets = runpy.run_path(str(asset_path), run_name="r104_assets_guard")
    old_runtime = (web / "test" / SDK_RUNTIME).read_bytes()
    old_types = (web / "test" / SDK_TYPES).read_bytes()
    old_asset = (web / "test" / ASSET_RUNTIME).read_bytes()
    installed_sdk = sdk["installed"](old_runtime,False)
    installed_types = sdk["installed"](old_types,True)
    installed_asset = asset_convert(old_asset)
    for name, data in (("sdk-source-fixture.mjs",old_runtime),("sdk-source-types.ts",old_types),
                       ("sdk-installed-fixture.mjs",installed_sdk),("sdk-installed-types.ts",installed_types),
                       ("asset-source-fixture.mjs",old_asset),("asset-installed-fixture.mjs",installed_asset)):
        (out / name).write_bytes(data)
    package_pins = {"package.json":"ee70a9263f30865086032fca5387c11d495056e04201f24f0cc18492aa5b5840",
                    "package-lock.json":"c881cbc10c80e29ab03fa79b421676351de87f8891149668a4290dd7d2ac7037",
                    "tsconfig.json":"8c556da3e8185816a118a4e1b8f422d85e200f8b0ad8b4cd5c6c22c2ac9a0404"}
    need(all(sha_file(web / k) == v for k,v in package_pins.items()), "exact locked source compiler config")
    lock = json.loads((web / "package-lock.json").read_bytes())["packages"]["node_modules/typescript"]
    need(lock["version"] == "6.0.2" and lock["integrity"] ==
         "sha512-bGdAIrZ0wiGDo5l8c++HWtbaNCWTS4UTv7RaTH/ThVIgjkveJt83m74bBHMJkuCbslY8ixgLBVZJIOiQlQTjfQ==",
         "exact locked TypeScript compiler")
    dump(out / "compiler-lock.json", {"files":package_pins,"typescript":lock})
    capture(out,"node-version",["node","--version"],web,{0})
    capture(out,"npm-version",["npm","--version"],web,{0})
    # One lockfile install of the compiler only; never prepack, build, emit or pack.
    capture(out,"npm-compiler-ci",["npm","ci","--ignore-scripts","--no-audit","--no-fund"],web,{0})
    compiler_root=web / "node_modules/typescript"
    compiler=compiler_root / "bin/tsc"
    need(json.loads((compiler_root / "package.json").read_bytes())["version"] == "6.0.2", "actual compiler version")
    version=capture(out,"typescript-version",["node",compiler,"--version"],web,{0})
    need(version.stdout.strip()==b"Version 6.0.2", "actual TSC identity")
    compiler_inventory={f.relative_to(compiler_root).as_posix():sha_file(f) for f in sorted(compiler_root.rglob("*")) if f.is_file()}
    need(len(compiler_inventory)==140, "complete actual TypeScript file inventory")
    dump(out/"compiler-file-inventory.json",compiler_inventory)
    need(not consumer.exists(), "fresh isolated package consumer")
    consumer.mkdir()
    (consumer/"package.json").write_text('{"private":true,"type":"module"}\n')
    capture(out,"npm-canonical-install",["npm","install","--offline","--ignore-scripts","--no-audit","--no-fund",
             "--no-save","--no-package-lock",out/"canonical-old-main.tgz"],consumer,{0})
    package=consumer/"node_modules/@tria-rs/web"
    actual={f.relative_to(package).as_posix():f.read_bytes() for f in package.rglob("*") if f.is_file()}
    need(actual==files and len(actual)==70, "all actual offline-installed member bytes canonical")
    dump(out/"installed-member-proof.json",{"members":70,"literalCanonicalExact":True})
    for name,data in ((SDK_RUNTIME,installed_sdk),(SDK_TYPES,installed_types),(ASSET_RUNTIME,installed_asset)):
        (consumer/name).write_bytes(data)
    receipts={}
    marker_sets={}
    for label,cwd,fixture in (("sdk-source",web,web/"test"/SDK_RUNTIME),
                              ("sdk-installed",consumer,consumer/SDK_RUNTIME),
                              ("assets-source",web,web/"test"/ASSET_RUNTIME),
                              ("assets-installed",consumer,consumer/ASSET_RUNTIME)):
        r=capture(out,label,["node","--test","--test-reporter=tap",fixture],cwd,{1})
        need(not r.stderr,f"{label} empty fixture stderr")
        if label.startswith("sdk"):
            q=sdk["validate"](r.stdout.decode(),r.stderr.decode(),r.returncode,"old")
            need(q["passes"]==2 and q["requiredRed"]==4 and q["tests"]==6, "actual exact SDK old status")
            rows=literal_markers(r,b"# R104_UV_RANGE_UPDATE ",6,OLD_SDK_MARKER,out,label)
        else:
            q=assets["guard"](lane,"old",r.stdout.decode(),r.stderr.decode(),r.returncode)
            need(q["passed"]==2 and q["failed"]==2 and q["tests"]==4,"actual exact assets old status")
            rows=literal_markers(r,b"# R104_BC2_WEB ",21,OLD_ASSET_MARKER,out,label)
        dump(out/f"{label}.receipt.json",q)
        receipts[label]=q
        marker_sets[label]=rows
    need(marker_sets["sdk-source"]==marker_sets["sdk-installed"] and
         marker_sets["assets-source"]==marker_sets["assets-installed"], "actual literal source installed streams identical")
    type_receipts={}
    for where,fixture in (("source",web/"test"/SDK_TYPES),("installed",consumer/SDK_TYPES)):
        for module,resolution in (("ESNext","Bundler"),("NodeNext","NodeNext")):
            label=f"types-{where}-{resolution}"
            config={"compilerOptions":{"target":"ES2022","module":module,"moduleResolution":resolution,
                    "allowImportingTsExtensions":True,"lib":["ES2022","DOM"],"strict":True,
                    "skipLibCheck":False,"noEmit":True,"types":[]},"files":[str(fixture.resolve())]}
            config_file=out/f"{label}.json"
            dump(config_file,config)
            r=capture(out,label,["node",compiler,"--project",config_file,"--pretty","false"],consumer,{1,2})
            q=sdk["validate_types"](r.stdout.decode(),r.stderr.decode(),r.returncode,"old")
            need(len(q["diagnostics"])==2,"two exact intended absence TypeScript diagnostics")
            dump(out/f"{label}.receipt.json",q)
            type_receipts[label]=q
    need(not git(lane,"status","--porcelain","--untracked-files=no"),"frozen tracked lane unchanged after actual proofs")
    need(verify_current(lane,names,require_tracked=True)==binding,"binding unchanged after tests")
    dump(out/"receipt.json",{"schema":"r104-old-shared-web-v1","origin":origin,"canonical":canonical_origin,
         "compiler":"6.0.2","compilerFiles":140,"sourceAndInstalledLiteralExact":True,
         "sdk":{k:receipts[k]for k in ("sdk-source","sdk-installed")},
         "assets":{k:receipts[k]for k in ("assets-source","assets-installed")},
         "types":type_receipts,"noWasmBuildOrNpmPackOrEmit":True,"runtimeInvocations":4})
    manifest(out)


if __name__=="__main__":
    main()
