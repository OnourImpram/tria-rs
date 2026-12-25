"""Independent offline replay of the R38 implicit glTF material diagnostics.

This evidence-only script verifies the preserved native originals, the canonical
joint Web ZIP's asset lane, and optionally the exact R37 fresh package archive.
It does not invoke Rust, WASM, the renderer, a browser, npm or the network.
"""
import argparse
import hashlib
import io
import json
import re
import tarfile
import zipfile
from pathlib import Path, PurePosixPath

V1 = (8214, "4f3e93190b2d5b4eacee1a23dbe3fe354f86a73c978059972d57230b833571f7")
V2 = (8141, "d8d634f3cd23a8a61c2bd047678dcc902109b19582ce06f2f78c0fff70ce06ce")
WEB = (80841, "d48150c4b20994ee725b2dc4f2acd0d1769d85a5746bba637fb8cbae40e200fe")
FRESH = (4916364, "61b700f92a1ae23603ed693e09e5bcc7349f36059adbf0b010e187eea5f266a5")
GUARD = "b39da4619e2ac2048e25a681dc86b9da80266bb1a628f47aa6d9c14143023b2f"
OLD_TEST = "508fc152e6ecbd838888846e6862d87b0391df6eaf3b673bad2767ae042f9c22"
NEW_TEST = "26f09cd67360857ad9b346f2868833deb8d48ab17f37f02ca48ac60c59d8da6e"
RAW_TEST = "144080a0dd006be0a700474c4bfd0e9f126e31e01eb5f2463c3062789c2ebf0d"
ADAPTED = "c2f2311f024a89ecbfeeafa95a3d5e7daae0240e1343ba945a81a6f6e0891a5f"
TAR = "f9d87a9b4f9ad3603427730bc4a7f260a1a1690e01fb970a8ac0363fd67dceae"
NATIVE_PATH = "crates/tria/tests/r38_gltf_default_material.rs"
RAW_PATH = "packages/tria-web/test/r38-default-material-raw.test.mjs"
COMMON = "58eaa7fb9463174b0f5016a80c0ca83383078588"
REVISED = "6a46762b8fe26465a9b886227fb7d743009e9da3"
BASE = "ad9391c249681ae1e474d73f525ccce0743fa429"
V1_HELPER = "e41773bb494dd4d2e8c4f283062f294362bf85c7"
V2_HELPER = "9d0bfe214e0588001e9fb0bb22ab632900fc05d2"
WEB_HELPER = "e5ee9e3d38a7b7359feb46d0dfe262b6eab6fefe"
ORIGINAL_FAILED_CONTROL = "r38_gltf_default_material_legacy_asset_and_obj_defaults_unchanged"
REPLACEMENTS = [
    (b'"../src/index.ts"', b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
    (b'"../wasm/tria_wasm.js"', b'"@tria-rs/web/wasm"'),
    (b'"../wasm/tria_wasm_gpu.js"', b'"@tria-rs/web/wasm/tria_wasm_gpu.js"'),
    (b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)',
     b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    (b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)',
     b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
]


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read_json(z, name):
    return json.loads(z.read(name))


def open_verified(path, pin):
    data = Path(path).read_bytes()
    assert (len(data), sha(data)) == pin, path
    z = zipfile.ZipFile(io.BytesIO(data))
    names = z.namelist()
    assert len(names) == len(set(names)) and z.testzip() is None
    assert all(not PurePosixPath(n).is_absolute() and ".." not in PurePosixPath(n).parts
               and "\\" not in n and not z.getinfo(n).is_dir() for n in names)
    rows = [(n.removeprefix("./"), h) for h, n in
            (line.split(maxsplit=1) for line in z.read("SHA256SUMS").decode().splitlines())]
    manifest = dict(rows)
    assert len(manifest) == len(rows) and set(manifest) == set(names) - {"SHA256SUMS"}
    assert all(sha(z.read(name)) == h for name, h in manifest.items())
    return z, {"bytes": len(data), "sha256": sha(data), "members": len(names),
               "memberDigests": len(manifest), "crcClean": True}


def fixture_pin(z, path, expected_hash, expected_blob):
    pins = dict((p, h) for h, p in
                (line.split(maxsplit=1) for line in z.read("source-fixtures.sha256").decode().splitlines()))
    assert len(pins) == 10 and pins[path] == expected_hash
    rows = z.read("source-fixtures.git-tree.txt").decode().splitlines()
    assert "100644 blob " + expected_blob + "\t" + path in rows and len(rows) == 10


def replay(z, guard_name, log_name, exit_name, receipt_name, fn):
    code = z.read(guard_name)
    assert len(code) == 8125 and sha(code) == GUARD
    # This is the exact pinned, previously authored stdlib-only classifier.
    ns = {}
    exec(compile(code, "<pinned R38 classifier>", "exec"), ns)
    log = z.read(log_name).decode()
    rc = int(z.read(exit_name))
    report = ns[fn](log, rc)
    actual = (json.dumps(report, indent=2) + "\n").encode()
    assert actual == z.read(receipt_name)
    return ns, log, rc, report, sha(actual)


def inspect(v1path, v2path, webpath, freshpath=None):
    assert __debug__
    v1, a = open_verified(v1path, V1)
    v2, b = open_verified(v2path, V2)
    web, c = open_verified(webpath, WEB)
    for z in (v1, web):
        fixture_pin(z, NATIVE_PATH, OLD_TEST, "04c04d3496c33f463c4d29a724af684160cb2867")
        fixture_pin(z, RAW_PATH, RAW_TEST, "50824e504116176e40671d3db644707b0a57d472")
    fixture_pin(v2, NATIVE_PATH, NEW_TEST, "08bc26a2302adbbb838ec67ee463f80484f46314")
    fixture_pin(v2, RAW_PATH, RAW_TEST, "50824e504116176e40671d3db644707b0a57d472")
    assert v1.read("source.txt").decode().splitlines() == [
        V1_HELPER, "040421301b461bb7a85ac865c2c3d67634c5f6c4",
        COMMON, "53d497e44c8118fd09dfbd5014df9d9d7f082819", BASE]
    assert v2.read("source.txt").decode().splitlines() == [
        V2_HELPER, "1197dfdf30f1cc179d5f9608f8a33e3aa90c9ff5",
        REVISED, "521c34568d51e20d3bb277a0dc2218ed8ac0b6f4", COMMON]
    assert web.read("source.txt").decode().splitlines() == [
        WEB_HELPER, "1a8a033f70a2bc79ac18af7a025ad04400ac7fc8",
        COMMON, "53d497e44c8118fd09dfbd5014df9d9d7f082819", BASE]
    ns, log, rc, report, digest = replay(
        v1, "assets-guard.py", "assets.log", "assets.exit", "assets-classification.json", "classify_native")
    assert rc == 101 and report == {"status": "inconclusive", "exit": 101,
                                     "reason": "three positive native controls"}
    rows = re.findall(r"(?m)^test (r38_gltf_default_material_\w+) \.\.\. (ok|FAILED)$", log)
    assert len(rows) == len(dict(rows)) == 8
    assert [name for name, state in rows if state == "FAILED"] == [ORIGINAL_FAILED_CONTROL]
    assert all(dict(rows)[name] == "ok" for name in ns["NATIVE_RED"])
    assert log.count("panicked at ") == 1 and "assertion failed: source.materials.is_empty()" in log
    a.update({"strictReceiptSha256": digest, "originalExit": rc, "classification": report,
              "rows": rows, "allFivePredictedGapTestsPassed": True,
              "qualification": "One incorrect test oracle, no production defect demonstrated."})
    _, _, rc, report, digest = replay(
        v2, "assets-guard.py", "assets.log", "assets.exit", "assets-classification.json", "classify_native")
    assert rc == 0 and report["status"] == "observed_no_gap" and len(report["rows"]) == 8
    assert all(row[1] == "ok" for row in report["rows"])
    b.update({"strictReceiptSha256": digest, "originalExit": rc, "classification": report,
              "qualification": "Only existing test oracle changed; no product correction."})
    _, _, rc, report, digest = replay(
        web, "asset-material-guard.py", "default-material.log", "default-material-exit.txt",
        "default-material-receipt.json", "classify_raw")
    assert rc == 0 and int(web.read("default-material-guard-exit.txt")) == 0
    assert report["status"] == "observed_no_gap" and len(report["rows"]) == 4
    assert all(row[1] == "ok" for row in report["rows"])
    assert sorted(report["witness"], key=lambda v: v["route"]) == [
        {"route":"GLB","actual":[1,1],"reference":[1,1]},
        {"route":"JSON","actual":[1,1],"reference":[1,1]}]
    old = web.read("r38-default-material-raw.test.original.mjs")
    new = web.read("r38-default-material-raw.test.installed.mjs")
    assert (len(old), sha(old)) == (5263, RAW_TEST)
    assert (len(new), sha(new)) == (5298, ADAPTED)
    adapted = old
    for left, right in REPLACEMENTS:
        assert adapted.count(left) == 1 and right not in adapted
        adapted = adapted.replace(left, right)
    assert adapted == new
    for left, right in reversed(REPLACEMENTS):
        assert adapted.count(right) == 1 and left not in adapted
        adapted = adapted.replace(right, left)
    assert adapted == old
    changed = [i + 1 for i, (x, y) in enumerate(zip(old.splitlines(), new.splitlines())) if x != y]
    assert len(old.splitlines()) == len(new.splitlines()) and changed == [6,7,8,9,67,68]
    verification = read_json(web, "original-package-verification.json")
    installed = read_json(web, "installed-member-receipt.json")
    post = read_json(web, "post-installed-member-receipt.json")
    assert verification["artifact"] == FRESH[1] and verification["npmSha256"] == TAR
    assert verification["zipMembers"] == 178 and verification["manifestRows"] == 177
    assert verification["npmMembers"] == installed["members"] == post["members"] == 65
    assert verification["exactPackageSourceAndRawOutputs"] and installed["exactAllBytes"] and post["exactAllBytes"]
    assert installed["archiveSha256"] == post["archiveSha256"] == TAR
    manifest = {x["path"]: [x["bytes"], x["sha256"]] for x in
                read_json(web, "npm-web-package-report.json")["files"]}
    assert manifest == installed["packageMembers"] and len(manifest) == 65
    assert web.read("fresh-binding-before.log") == web.read("fresh-binding-after.log")
    assert b"Bound 208 source files and 11 generated files" in web.read("fresh-binding-after.log")
    freshProof = None
    if freshpath is not None:
        fresh, freshProof = open_verified(freshpath, FRESH)
        assert fresh.read("SHA256SUMS") == web.read("build-original-SHA256SUMS")
        assert fresh.read("npm/web-package-report.json") == web.read("npm-web-package-report.json")
        tar = fresh.read("npm/tria-rs-web-1.0.0.tgz")
        assert (len(tar), sha(tar)) == (2424756, TAR)
        with tarfile.open(fileobj=io.BytesIO(tar), mode="r:gz") as t:
            members = t.getmembers()
            assert all(m.isfile() and m.name.startswith("package/") for m in members)
            actual = {m.name.removeprefix("package/"): [m.size, sha(t.extractfile(m).read())] for m in members}
            assert len(members) == len(actual) == 65 and actual == manifest
        for n in ["wasm/tria_wasm_bg.wasm", "wasm/tria_wasm_gpu_bg.wasm"]:
            assert actual[n][1] == sha(fresh.read(n))
        freshProof.update({"npmTarBytes":len(tar),"npmTarSha256":sha(tar),"exactInstalledMembers":65,
                           "wasmCpuSha256":actual["wasm/tria_wasm_bg.wasm"][1],
                           "wasmGpuSha256":actual["wasm/tria_wasm_gpu_bg.wasm"][1]})
    c.update({"strictReceiptSha256":digest,"originalExit":rc,"guardExit":0,"classification":report,
              "rawOriginalSourceSha256":sha(old),"rawAdaptedSourceSha256":sha(new),
              "changedLines":changed,"inverseExact":True,"packageMemberCount":65,
              "jointBrowserGuardExit":int(web.read("loss-resize-guard-exit.txt")),
              "qualification":"Installed raw asset CPU-only no gap; unrelated joint browser failure retained."})
    return {"scope":"R38 implicit glTF default material no-gap audit; no production modification or renderer execution by this replay.",
            "nativeV1":a,"nativeV2":b,"installedRaw":c,"priorFreshArchiveIndependentComparison":freshProof}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("native_original")
    p.add_argument("native_revised")
    p.add_argument("joint_web_original")
    p.add_argument("--prior-fresh", default=None)
    args = p.parse_args()
    print(json.dumps(inspect(args.native_original, args.native_revised, args.joint_web_original, args.prior_fresh), indent=2))
