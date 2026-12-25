#!/usr/bin/env python3
"""Read-only R40 native renderer CPU/GPU and asset original audit.

Use the three immutable provider ZIPs once, exact common Git objects and exact
temporary helper workflow source. Replays only the archived real test stdout
through original strict classifiers; no Cargo, compiler, browser or renderer.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import subprocess
import sys
import tempfile
import zipfile

FINAL = "1f5a977e8ba2483683a30eb0477fcaf36140da16"
COMMON = "d0555936863adf454fa232f2e0ae8fb04f06af80"
COMMON_TREE = "acb109a1fde682b0c29e6d585cf1ccf61b9ec34d"
HELPER = "bb50786e0bc87689776e7613967d6ef58d1ca68c"
HELPER_TREE = "29c591845ffcad037201117e3bdf80be38667667"
HELPER_SHA = "08909b4d7ad938305a480706ec30f8cc2ea343a65efad7155d6de46f4dbd0157"
HELPER_BLOB = "22cea49f92e68ffc384e22e06f22e9f3eb4d54ac"
RUN = 51711464604
ASSET_GUARD_SHA = "ec3a789e7d8bee38b1184128ee95d0cbb142a81e8bb687e46211ac6dbd71b972"
RENDER_GUARD_PATH = "scripts/verify-r40-orthographic-transparency.py"
RENDER_GUARD_SHA = "bb8fa658675b318d6724e72a5f2e9a79d7666d67369ed8c416d706bc21247b1e"
SHARED = ("source.txt", "source-paths.txt", "source-pins.tsv", "helper-paths.txt",
          "launch-head.txt", "toolchain.txt")
PROVIDERS = {
    "cpu": {"job": 159856390249, "artifact": 17819193987, "bytes": 8667,
            "sha256": "dd7ef6067edf8e075d0377d202f5325c8f6e3ee9167814c6188e47b0b99230ab",
            "entries": 11, "log": "renderer.log", "exit": "renderer.exit",
            "name": "tria-r40-render-cpu-baseline"},
    "gpu": {"job": 159856390190, "artifact": 17818758517, "bytes": 10119,
            "sha256": "903756f32a528ad9e0f93df19fb1aa43f3d47b80588f48146206a3626b4bd6fd",
            "entries": 14, "log": "renderer.log", "exit": "renderer.exit",
            "name": "tria-r40-render-gpu-baseline"},
    "assets": {"job": 159856390220, "artifact": 17819825708, "bytes": 12477,
               "sha256": "bf51f730fd5a642b1faeab0953144e86aa976baa92c8ca5ae8b393e363d8763e",
               "entries": 12, "log": "assets.log", "exit": "assets.exit",
               "name": "tria-r40-assets-baseline"},
}
SPECIFIC = {
    "cpu": {"backend.txt", "renderer.log", "renderer.exit", "classification.json"},
    "gpu": {"backend.txt", "renderer.log", "renderer.exit", "classification.json",
            "vulkan-icd.json", "vulkan-icd.sha256", "vulkan-packages.log"},
    "assets": {"asset-guard.py", "assets.log", "assets.exit", "classification.json",
               "guard-self-test.json"},
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(("blob %d\0" % len(data)).encode() + data).hexdigest()


def inv(data):
    return {"bytes": len(data), "sha256": sha(data), "blob": blob(data)}


def safe(n):
    p = PurePosixPath(n)
    return bool(p.parts) and len(p.parts) == 1 and p.as_posix() == n and n not in (".", "..")


def read_zip(path, name):
    provider = PROVIDERS[name]
    raw = path.read_bytes()
    assert len(raw) == provider["bytes"] and sha(raw) == provider["sha256"]
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) == len({n.casefold() for n in names}) == provider["entries"]
        assert z.testzip() is None and all(safe(n) and not z.getinfo(n).is_dir()
                and stat.S_IFMT(z.getinfo(n).external_attr >> 16) in (0, stat.S_IFREG) for n in names)
        assert set(names) == set(SHARED) | SPECIFIC[name] | {"SHA256SUMS"}
        files = {n: z.read(n) for n in names}
    manifest = files["SHA256SUMS"]
    rows = [(n.removeprefix("./"), h) for h, n in (line.split("  ", 1)
            for line in manifest.decode().splitlines())]
    actual = dict(rows)
    assert len(rows) == len(actual) == len(files) - 1 and set(actual) == set(files) - {"SHA256SUMS"}
    assert all(re.fullmatch(r"[0-9a-f]{64}", h) and sha(files[n]) == h for n, h in rows)
    assert files[provider["exit"]] == b"101\n"
    return files


def main(argv):
    assert len(argv) == 6, "usage: audit.py REPO HELPER_WORKFLOW CPU_ZIP GPU_ZIP ASSET_ZIP"
    repo, workflow, *paths = map(lambda p: Path(p).resolve(), argv[1:])
    git = lambda *args: subprocess.check_output(["git", "-C", str(repo), *args])
    assert git("rev-parse", COMMON + "^{tree}").decode().strip() == COMMON_TREE
    assert git("cat-file", "-p", COMMON).decode().splitlines()[:2] == [
        "tree " + COMMON_TREE, "parent " + FINAL]
    actual_paths = git("diff", "--name-only", FINAL, COMMON).decode().splitlines()
    assert len(actual_paths) == 21
    w = workflow.read_bytes()
    assert sha(w) == HELPER_SHA and blob(w) == HELPER_BLOB
    lines = w.decode().splitlines(keepends=True)
    open_line = '        cat > "$e/asset-guard.py" <<\'ASSET_GUARD\'\n'
    end_line = "        ASSET_GUARD\n"
    assert lines.count(open_line) == lines.count(end_line) == 1
    start, end = lines.index(open_line), lines.index(end_line)
    assert end > start and all(line == "\n" or line.startswith("        ") for line in lines[start+1:end])
    asset_guard = "".join(line[8:] if line.startswith("        ") else line
                          for line in lines[start+1:end]).encode()
    assert len(asset_guard) == 13315 and sha(asset_guard) == ASSET_GUARD_SHA
    renderer = git("show", COMMON + ":" + RENDER_GUARD_PATH)
    assert len(renderer) == 11507 and sha(renderer) == RENDER_GUARD_SHA
    all_files = {n:read_zip(path, n) for n, path in zip(PROVIDERS, paths, strict=True)}
    files = all_files["cpu"]
    assert all(all(v[n] == files[n] for n in SHARED) for v in all_files.values())
    assert files["source.txt"].decode().splitlines() == [HELPER, HELPER_TREE, COMMON, COMMON_TREE, FINAL]
    assert files["launch-head.txt"] == (HELPER + "\n").encode()
    assert files["helper-paths.txt"].decode().splitlines() == [
        ".github/workflows/ci.yml", ".github/workflows/r40-guarded-native-baselines.yml"]
    assert files["source-paths.txt"].decode().splitlines() == actual_paths
    pins = [line.split("\t") for line in files["source-pins.tsv"].decode().splitlines()]
    assert [r[4] for r in pins] == actual_paths and len(pins) == 21
    for mode, git_blob, digest, size, path in pins:
        assert mode == "100644"
        assert git("ls-tree", COMMON, "--", path).decode().split("\t")[0].split() == [
            mode, "blob", git_blob]
        data = git("show", COMMON + ":" + path)
        assert (len(data), sha(data), blob(data)) == (int(size), digest, git_blob)
    assert all_files["assets"]["asset-guard.py"] == asset_guard
    out = {}
    # The real test logs are immutable; only execute the original pure
    # standalone classifiers again on temporary exact copies.
    with tempfile.TemporaryDirectory(prefix="tria-r40-native-original-audit-") as tmp:
        t = Path(tmp)
        rg = t / "renderer.py"
        ag = t / "asset-guard.py"
        rg.write_bytes(renderer)
        ag.write_bytes(asset_guard)
        asset_self = subprocess.run([sys.executable, "-B", str(ag), "--self-test"],
                                    capture_output=True, check=True)
        assert asset_self.stderr == b"" and asset_self.stdout == all_files["assets"]["guard-self-test.json"]
        for name, data in all_files.items():
            sub = t / name
            sub.mkdir()
            log = sub / PROVIDERS[name]["log"]
            ex = sub / PROVIDERS[name]["exit"]
            log.write_bytes(data[log.name])
            ex.write_bytes(data[ex.name])
            if name == "assets":
                run = subprocess.run([sys.executable, "-B", str(ag), str(log), str(ex)],
                                     capture_output=True, check=True)
                receipt = run.stdout
            else:
                r = sub / "receipt.json"
                run = subprocess.run([sys.executable, "-B", str(rg), name, str(log), "101", str(r)],
                                     capture_output=True, check=True)
                receipt = r.read_bytes()
            assert run.stderr == b"" and receipt == data["classification.json"]
            parsed = json.loads(receipt)
            if name == "assets":
                assert parsed["status"] == "confirmed_documented_compatibility_gap" and parsed["exit"] == 101
                assert len(parsed["rows"]) == 14 and len(parsed["observations"]) == 8
                assert sum(r[1] == "ok" for r in parsed["rows"]) == 6
                assert sum(r[1] == "FAILED" for r in parsed["rows"]) == 8
                counts = {"positive": 6, "targetFaults": 8, "nativeGuardPureSelfTests": 17}
            else:
                expected = (6, 16, 0) if name == "cpu" else (12, 42, 3)
                assert parsed["status"] == "confirmed_guarded_red" and parsed["cargo_exit"] == 101
                assert parsed["mode"] == name.upper()
                assert (parsed["witnesses"], parsed["controls"], len(parsed["adapters"])) == expected
                assert parsed["differing"] == expected[0] and len(parsed["witness_rows"]) == expected[0]
                assert len(parsed["control_rows"]) == expected[1]
                assert all(r["legacy_diff"] == 0 and r["diff"] > 0 for r in parsed["witness_rows"])
                counts = {"witnesses": expected[0], "controls": expected[1],
                          "targetFaults": expected[0], "adapterRows": expected[2]}
            out[name] = {**PROVIDERS[name], "run": RUN, "cargoOriginalExit": 101,
                         "classification": parsed["status"], "strictClassifierReplay": True,
                         "manifestRows": len(data)-1, "counts": counts,
                         "nonSharedFiles": {n: inv(b) for n, b in sorted(data.items()) if n not in SHARED}}
    print(json.dumps({"scope": "Exact original provider ZIPs audited read-only; classifier replay, not a new product runtime",
                      "common": COMMON, "commonTree": COMMON_TREE, "helper": HELPER,
                      "helperTree": HELPER_TREE, "helperWorkflow": inv(w),
                      "final": FINAL, "sourcePinRows": len(pins),
                      "exactCommonSourceBytes": True, "assetGuardInlineExact": inv(asset_guard),
                      "rendererGuard": {"path": RENDER_GUARD_PATH, **inv(renderer)},
                      "sharedFilesByteIdenticalAllThree": {n: inv(files[n]) for n in SHARED},
                      "scopes": out, "allReplayExact": True}, indent=2))


if __name__ == "__main__":
    main(sys.argv)
