#!/usr/bin/env python3
"""R102 corrected geometry proof: bind exact frozen oracle to admitted old originals.

This wrapper does not run Rust, reference JavaScript, or any external service.
It rejects incomplete and mixed-profile evidence and never produces a corrected
receipt from the old archive alone.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import subprocess
import zipfile


OLD_ZIP_BYTES = 19959
OLD_ZIP_SHA = "a519d49fef78a4bcefaa5005949ecf01c06096fc0125193fc592a38202b1f217"
OLD_INVENTORY_SHA = "2896da966e37721b70e50fb0829b3b5999216b9e7abe845a6efd2a890f5a6bc8"
OLD_MEMBERS = {
    "debug-receipt.json", "debug.exit", "debug.stderr", "debug.stdout",
    "ROOT-SHA256SUMS", "host-source-origin.txt", "reference.exit",
    "reference.stderr", "reference.stdout", "release-receipt.json",
    "release.exit", "release.stderr", "release.stdout",
}
OLD_ORIGIN = (
    "c772b76e6b25258448312b75deae327ab8ed5833\n"
    "adfd70c3ddf88cb15800fbed109f328cb52390dc\n"
    "b8465c192957617fd6f1878a92afa9322f8e443f\n"
    "42ad672e6b66f1e9b69f3ee86d32a7cd36ed66d9\n"
    "A\tcrates/tria-geometry/tests/r102_lathe_profile_normals.rs\n"
    "A\tscripts/r102-lathe-profile-reference.mjs\n"
    "A\tscripts/verify-r102-lathe-profile-normals.py\n"
).encode()
FROZEN = {
    "crates/tria-geometry/tests/r102_lathe_profile_normals.rs":
        "7ccad8f8f64886732b39efbde23c31e760a072ec99342e6f458c580ec270c505",
    "scripts/r102-lathe-profile-reference.mjs":
        "e2f818e2485af4a7dce87d4d958aec9b46f3bb08d1d71aca4b5b9ade0e165114",
    "scripts/verify-r102-lathe-profile-normals.py":
        "02fe20ac275c51e3c2d2134bc40ea128387cccb2962b999a45f1491217611c90",
}
PRODUCT = {
    "crates/tria-geometry/src/advanced.rs":
        "f97e8013f2019aaa4b047466a8a1a6fbcd69346c5304f51cebc50ba8cebfb5c8",
}
TARGETS = {"thin-lip": 18, "tiny-slope": 18, "large-slope": 18,
           "tiny-chord": 27, "tiny-capsule": 90}


def need(ok, label):
    if not ok:
        raise ValueError(label)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pair(raw):
    return {"bytes": len(raw), "sha256": sha(raw)}


def old_admitted(path, oracle):
    raw = path.read_bytes()
    need(len(raw) == OLD_ZIP_BYTES and sha(raw) == OLD_ZIP_SHA,
         "exact original provider geometry ZIP")
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        need(len(names) == len(OLD_MEMBERS) and set(names) == OLD_MEMBERS,
             "exact unique original members")
        need(z.testzip() is None, "original ZIP CRC")
        data = {p: z.read(p) for p in names}
    inv = data["ROOT-SHA256SUMS"]
    need(sha(inv) == OLD_INVENTORY_SHA, "original inventory literal SHA")
    indexed = {}
    for line in inv.decode("ascii").splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  \./([A-Za-z0-9._-]+)", line)
        need(m and m[2] not in indexed, "exact original inventory line")
        indexed[m[2]] = m[1]
    need(set(indexed) == OLD_MEMBERS - {"ROOT-SHA256SUMS"} and
         all(sha(data[n]) == h for n, h in indexed.items()),
         "complete original inventory hashes")
    need(data["host-source-origin.txt"] == OLD_ORIGIN, "original lane origin")
    need(data["reference.exit"] == b"0\n" and not data["reference.stderr"],
         "actual original official reference success")
    ref = oracle["validate_reference"](data["reference.stdout"])
    need(ref["rawLog"]["sha256"] ==
         "b1dc9330dd339b5ca4d2e55e5b1fe10052b4fae24d7823700a1354cda277bb2d",
         "exact original reference stdout")
    old = {}
    for mode in ("debug", "release"):
        out, err, ex = (data[f"{mode}.{ch}"] for ch in ("stdout", "stderr", "exit"))
        need(ex == b"101\n", "literal original process exit")
        statuses = oracle["test_status"](out.decode(), err.decode(), True, 101)
        parsed = oracle["parse_native"](out.decode())
        oracle["validate_native"](parsed, True)
        old[mode] = parsed
        receipt = {
            "schema": "tria-r102-lathe-profile-raw-v1", "mode": "old",
            "stdout": pair(out), "stderr": pair(err), "exit": pair(ex),
            "statuses": statuses, "rawMeshes": 14, "rawRings": 48,
            "rawVertices": 432, "rawTriangles": 544, "invalidControls": 7,
            "officialReference": ref, "priorActualComparison": None,
        }
        literal = json.dumps(receipt, sort_keys=True, indent=2) + "\n"
        need(literal.encode() == data[f"{mode}-receipt.json"],
             f"byte-identical original {mode} frozen receipt replay")
    need(data["debug.stdout"] == data["release.stdout"],
         "exact original debug and release raw stdout equality")
    return data, old, ref, pair(raw)


def source_identity(source):
    pins = {}
    git = lambda *args: subprocess.check_output(
        ["git", "-C", str(source), *args])
    for path, expected in {**FROZEN, **PRODUCT}.items():
        raw = (source / path).read_bytes()
        need(sha(raw) == expected and raw == git("show", f"HEAD:{path}"),
             f"exact tracked corrected source bytes: {path}")
        pins[path] = pair(raw)
    need(not git("status", "--porcelain", "--untracked-files=no"),
         "clean tracked corrected candidate")
    return {"commit": git("rev-parse", "HEAD").decode().strip(),
            "tree": git("rev-parse", "HEAD^{tree}").decode().strip(),
            "files": pins}


def corrected(source, evidence, oracle, original, old, ref):
    src = source_identity(source)
    origin = (evidence / "current-source-origin.txt").read_bytes()
    origin_fields = origin.decode("ascii").splitlines()
    need(len(origin_fields) == 2 and all(re.fullmatch(r"[0-9a-f]{40}", x)
                                        for x in origin_fields) and
         origin_fields[1] == src["tree"],
         "actual hosted current source tree equals independently inspected candidate")
    toolchain = (evidence / "toolchain.txt").read_bytes()
    need(b"rustc 1.101.0" in toolchain and b"cargo 1.101.0" in toolchain,
         "same admitted original Rust and Cargo version")
    joined = {}
    parsed_modes = {}
    for mode in ("debug", "release"):
        out, err, ex = ((evidence / f"{mode}.{ch}").read_bytes()
                        for ch in ("stdout", "stderr", "exit"))
        need(ex == b"0\n", f"literal actual corrected {mode} exit0")
        statuses = oracle["test_status"](out.decode(), err.decode(), False, 0)
        parsed = oracle["parse_native"](out.decode())
        oracle["validate_native"](parsed, False)
        guard_receipt = (evidence / f"{mode}-receipt.json").read_bytes()
        guard_out, guard_err, guard_exit = (
            (evidence / f"{mode}-guard.{ch}").read_bytes()
            for ch in ("stdout", "stderr", "exit")
        )
        need(guard_exit == b"0\n" and guard_err == b"" and
             guard_out == b"R102_LATHE_GUARD corrected: exact ten tests, 14 meshes, 48 rings, 432 vertices, 544 triangles\n",
             f"actual hosted {mode} frozen current-only guard process success")
        current_receipt = {
            "schema": "tria-r102-lathe-profile-raw-v1", "mode": "corrected",
            "stdout": pair(out), "stderr": pair(err), "exit": pair(ex),
            "statuses": statuses, "rawMeshes": 14, "rawRings": 48,
            "rawVertices": 432, "rawTriangles": 544, "invalidControls": 7,
            "officialReference": None, "priorActualComparison": None,
        }
        need((json.dumps(current_receipt, sort_keys=True, indent=2) + "\n").encode() ==
             guard_receipt, f"byte-identical replay actual hosted {mode} guard receipt")
        compare = oracle["compare_previous"](parsed, old[mode])
        need(compare["allPositionsUvAndIndexWordsLiteral"] and
             compare["ordinaryRowsLiteral"] == 27,
             "literal positions UV indices and 27 retained ordinary rows")
        _, rows, *_ = parsed
        _, old_rows, *_ = old[mode]
        changed = dict.fromkeys(TARGETS, 0)
        vertical_zero_changes = 0
        for (case, j), row in rows.items():
            old_row = old_rows[(case, j)]
            for a, b in zip(oracle["vertices"](row),
                            oracle["vertices"](old_row), strict=True):
                if case in changed:
                    changed[case] += int(a[3:6] != b[3:6])
                elif case == "vertical-tiny":
                    need(a[:4] == b[:4] and a[5:] == b[5:] and
                         a[4] in (0, 0x80000000) and b[4] in (0, 0x80000000),
                         "tiny vertical only axial signed-zero difference allowed")
                    vertical_zero_changes += int(a[4] != b[4])
        need(changed == TARGETS, "all 171 intended target normals corrected")
        need(compare["normalWordsChangedVertices"] ==
             sum(changed.values()) + vertical_zero_changes,
             "entire corrected normal delta accounted for")
        joined[mode] = {
            "stdout": pair(out), "stderr": pair(err), "exit": pair(ex),
            "statuses": statuses, "actualGuardReceipt": pair(guard_receipt),
            "actualGuardStdout": pair(guard_out), "actualGuardStderr": pair(guard_err),
            "actualGuardExit": pair(guard_exit),
            "oldStdout": pair(original[f"{mode}.stdout"]),
            "oldStderr": pair(original[f"{mode}.stderr"]),
            "oldExit": pair(original[f"{mode}.exit"]),
            "comparison": compare, "changedByTarget": changed,
            "tinyVerticalAxialSignedZeroOnly": vertical_zero_changes,
        }
        parsed_modes[mode] = parsed
    need(parsed_modes["debug"] == parsed_modes["release"],
         "corrected actual debug/release complete raw rows identical")
    return {"source": src, "actualHostedOrigin": {
                "commit": origin_fields[0], "tree": origin_fields[1], **pair(origin)},
            "actualToolchain": pair(toolchain),
            "reference": ref, "profiles": joined,
            "rawMeshesPerProfile": 14, "rawRingsPerProfile": 48,
            "rawVerticesPerProfile": 432, "rawTrianglesPerProfile": 544,
            "invalidControlsPerProfile": 7, "rawWordsIdenticalBetweenProfiles": True}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--old-zip", type=Path, required=True)
    ap.add_argument("--oracle", type=Path, required=True)
    ap.add_argument("--source", type=Path)
    ap.add_argument("--evidence", type=Path)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--old-only", action="store_true")
    a = ap.parse_args()
    need(sha(a.oracle.read_bytes()) == FROZEN["scripts/verify-r102-lathe-profile-normals.py"],
         "exact unchanged frozen oracle SHA")
    oracle = runpy.run_path(str(a.oracle))
    data, old, ref, archive = old_admitted(a.old_zip, oracle)
    if a.old_only:
        need(a.source is None and a.evidence is None, "old-only is not corrected proof")
        receipt = {"schema": "tria-r102-lathe-old-admission-replay-v1",
                   "classification": "old-only", "oldZip": archive, "reference": ref,
                   "byteIdenticalOldReceipts": True}
    else:
        need(a.source is not None and a.evidence is not None, "actual new proof inputs required")
        receipt = {"schema": "tria-r102-lathe-corrected-joined-v1",
                   "classification": "corrected-native-two-profile",
                   "oldZip": archive, "originalReceiptsByteIdentical": True,
                   **corrected(a.source, a.evidence, oracle, data, old, ref)}
    need(not a.output.exists(), "new output only; never overwrite evidence")
    a.output.write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
    print("R102_LATHE_JOIN " + receipt["classification"])


if __name__ == "__main__":
    main()
