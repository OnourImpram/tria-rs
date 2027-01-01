#!/usr/bin/env python3
"""R110 Orbit source/installed proof: one existing canonical consumer, no build."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/tria-web"
SCOPE = "actual SDK and tracked candidate WASM under Node synthetic EventTarget; no browser or physical GPU"
PINS = {
    "r110-orbit-option-admission.test.mjs": (
        "238c53863387fd198abf35d550f3bc1a3bd762e76fe350e232c38f8f9c83267d",
        "470880fbe2a0fabf371a89a41bdbdda839dba0cb1649591795dfc17c141f045e"),
    "r110-orbit-option-snapshot.test.mjs": (
        "c4d187ba3dec0f99622d36b3895de7d5158c6174e555e4346f29ebbefffae70e",
        "0cbbddebb935a569780df3b1e493c78dbde136dbcb90560360dbda5cbd1ccee0"),
}
SHARED = "2a47f948998c2c0eab993068c21dd2b86dac47cfdb089edc58e1f7711049e8df"
CONTROLS = "9152e3ee62396f8b5f3e81cf9da761c1554e810e0f480f08771b7c9393ad0adf"
REPLACEMENTS = (
    (b'"../src/index.ts"', b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
    (b'new URL(`../wasm/tria_wasm${suffix}_bg.wasm`, import.meta.url)',
     b'new URL(import.meta.resolve(`@tria-rs/web/wasm/tria_wasm${suffix}_bg.wasm`))'),
)
ENTRIES = ("CPU", "GPU module")
TITLES = {
    list(PINS)[0]: [
        f"{entry}: {title}"
        for entry in ENTRIES
        for title in (
            "invalid JS orbit pan=true rejects atomically",
            'invalid JS orbit pan="groundd" rejects atomically',
            'invalid JS orbit zoom="false" rejects atomically',
            "invalid JS orbit rotate=0 rejects atomically",
            "omitted and valid orbit modes retain real input and ownership behavior",
        )
    ],
    list(PINS)[1]: [
        f"{entry}: {title}"
        for entry in ENTRIES
        for title in (
            "explicit undefined orbit flags match omitted defaults",
            "validated flag getters are read once and event guards use admitted values",
        )
    ],
}
ALL_TITLES = [title for titles in TITLES.values() for title in titles]
COMMAND = ["node", "--test", "--test-reporter=tap", *PINS]
assert len(ALL_TITLES) == len(set(ALL_TITLES)) == 14


def sha(data):
    return hashlib.sha256(data).hexdigest()


def measure(data):
    return {"bytes": len(data), "sha256": sha(data)}


def read(path):
    assert path.is_file() and not path.is_symlink(), path
    return path.read_bytes()


def strict_json(raw):
    def unique(items):
        out = {}
        for key, value in items:
            assert key not in out, key
            out[key] = value
        return out
    return json.loads(raw, object_pairs_hook=unique)


def write(path, data):
    with path.open("xb") as f:
        f.write(data)


def emit(path, value):
    write(path, (json.dumps(value, sort_keys=True, indent=2) + "\n").encode())


def transform(raw, name):
    assert sha(raw) == PINS[name][0]
    installed = raw
    for old, new in REPLACEMENTS:
        assert installed.count(old) == 1 and installed.count(new) == 0
        installed = installed.replace(old, new, 1)
    assert sha(installed) == PINS[name][1]
    back = installed
    for old, new in reversed(REPLACEMENTS):
        assert back.count(new) == 1 and back.count(old) == 0
        back = back.replace(new, old, 1)
    assert back == raw
    return installed


def selected(lines, pattern):
    matches = [m[1] for line in lines if (m := pattern.fullmatch(line))]
    assert len(matches) == 14 and len(set(matches)) == 14 and set(matches) == set(ALL_TITLES)
    # The aggregate reporter can schedule distinct files independently. Keep
    # the exact title inventory in each scope without depending on file order.
    scopes = {name: [title for title in matches if title in titles]
              for name, titles in TITLES.items()}
    assert scopes == TITLES
    return scopes


def source_observation(raw):
    lines = raw.decode("utf8", errors="strict").splitlines()
    totals = [line for line in lines if line.startswith("ℹ tests ")]
    assert len(totals) == 1 and re.fullmatch(r"ℹ tests [1-9][0-9]*", totals[0])
    total = int(totals[0].split()[-1])
    assert total >= 14
    for key, value in {"pass": total, "suites": 0, "fail": 0,
                       "cancelled": 0, "skipped": 0, "todo": 0}.items():
        assert [line for line in lines if line.startswith("ℹ " + key + " ")] == [f"ℹ {key} {value}"]
    own = "|".join(re.escape(title) for title in ALL_TITLES)
    scopes = selected(lines, re.compile(r"✔ (" + own + r") \([0-9]+(?:\.[0-9]+)?ms\)"))
    return {"reporter": "spec", "aggregateTests": total, "aggregatePasses": total,
            "tests": 14, "passed": 14, "scopedTitles": scopes}


def tap_observation(raw, stderr, exit_code):
    assert exit_code == 0 and not stderr
    lines = raw.decode("utf8", errors="strict").splitlines()
    assert lines.count("TAP version 13") == 1
    assert [line for line in lines if re.fullmatch(r"1\.\.[0-9]+", line)] == ["1..14"]
    for key, value in {"tests": 14, "pass": 14, "fail": 0, "suites": 0,
                       "cancelled": 0, "skipped": 0, "todo": 0}.items():
        assert [line for line in lines if line.startswith("# " + key + " ")] == [f"# {key} {value}"]
    rows = [m.groups() for line in lines if (m := re.fullmatch(r"(ok|not ok) ([1-9][0-9]*) - (.+)", line))]
    assert len(rows) == 14 and [int(n) for _, n, _ in rows] == list(range(1, 15))
    assert all(status == "ok" for status, _, _ in rows)
    assert [line.removeprefix("# Subtest: ") for line in lines if line.startswith("# Subtest: ")] == [title for _, _, title in rows]
    own = "|".join(re.escape(title) for title in ALL_TITLES)
    scopes = selected(lines, re.compile(r"ok [1-9][0-9]* - (" + own + r")"))
    return {"reporter": "tap", "tests": 14, "passed": 14, "scopedTitles": scopes}


def git(*args):
    return subprocess.check_output(["git", "-C", str(ROOT), *args],
                                   env={**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"})


def archive_inventory(archive, report):
    archive_bytes = read(archive)
    assert measure(archive_bytes) == {"bytes": report["archiveBytes"], "sha256": report["archiveSha256"]}
    assert archive.name == report["archive"]
    expected = {row["path"]: {"bytes": row["bytes"], "sha256": row["sha256"]} for row in report["files"]}
    assert len(expected) == len(report["files"]) == 70
    actual = {}
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar:
            assert member.isfile() and not member.linkname and not member.pax_headers
            assert member.name.startswith("package/")
            name = member.name.removeprefix("package/")
            assert name not in actual and "\\" not in name and ":" not in name
            assert all(part not in ("", ".", "..") for part in name.split("/"))
            data = tar.extractfile(member).read()
            assert len(data) == member.size
            actual[name] = data
    assert {k: measure(v) for k, v in actual.items()} == expected
    return actual


def current_origin(archive, report, members):
    # Independent static closure check against the fresh tracked candidate,
    # never accepts manually rebound or historical OLD WASM bytes.
    from package import project
    from web_sources import verify_current
    assert not git("status", "--porcelain", "--untracked-files=no")
    binding = verify_current(ROOT, {name for name, _ in project()}, require_tracked=True)
    assert binding["mode"] == "fresh_build"
    assert sha(read(PACKAGE / "src/controls.ts")) == CONTROLS
    source_files = sorted(name for name in members if name.startswith(("src/", "wasm/")))
    assert len([name for name in source_files if name.startswith("src/")]) == 10
    assert len([name for name in source_files if name.startswith("wasm/")]) == 10
    assert all(members[name] == read(PACKAGE / name) for name in source_files)
    assert {"wasm/tria_wasm_bg.wasm", "wasm/tria_wasm_gpu_bg.wasm",
            "wasm/BUILD_BINDING.json", "wasm/SOURCES.sha256"} <= set(source_files)
    assert strict_json(members["wasm/BUILD_BINDING.json"]) == binding
    compiled = sorted(name for name in members if name.startswith("dist/"))
    assert len(compiled) == 30
    assert {"dist/controls.js", "dist/index.js", "dist/gpu.js"} <= set(compiled)
    inventory = {name: measure(data) for name, data in members.items()}
    meta = strict_json(members["package.json"])
    assert meta["name"] == "@tria-rs/web"
    assert meta["exports"]["."]["import"] == "./dist/index.js"
    assert meta["exports"]["./gpu"]["import"] == "./dist/gpu.js"
    assert meta["exports"]["./wasm/*"] == "./wasm/*"
    return {"sourceCommit": git("rev-parse", "HEAD").decode().strip(),
            "sourceTree": git("rev-parse", "HEAD^{tree}").decode().strip(),
            "canonical": measure(read(archive)), "canonicalMembers": len(members),
            "canonicalInventorySha256": sha(json.dumps(inventory, sort_keys=True, separators=(",", ":")).encode()),
            "compilerInputCount": len(binding["inputs"]["files"]),
            "compilerInputSha256": binding["inputs"]["sha256"],
            "buildBindingSha256": sha(members["wasm/BUILD_BINDING.json"]),
            "sourceAndWasmMembers": {name: inventory[name] for name in source_files},
            "compiledMembers": {name: inventory[name] for name in compiled}}


def check_packed_orbit(stage, consumer, archive, report, evidence):
    """Called once in npm_consumer's existing offline installed package."""
    evidence.mkdir(parents=True)
    members = archive_inventory(archive, report)
    origin = current_origin(archive, report, members)
    installed_package = consumer / "node_modules/@tria-rs/web"
    assert installed_package.is_dir() and installed_package.resolve() == installed_package
    actual = {str(path.relative_to(installed_package)): read(path)
              for path in installed_package.rglob("*") if path.is_file()}
    assert actual == members
    assert all(not path.is_symlink() for path in installed_package.rglob("*"))
    assert all(read(stage / name) == members[name] for name in members)
    shared = read(stage / "test/shared.mjs")
    assert sha(shared) == SHARED and shared == read(PACKAGE / "test/shared.mjs")
    write(consumer / "shared.mjs", shared)
    write(evidence / "shared.mjs", shared)
    files = {}
    for name in PINS:
        raw = read(stage / "test" / name)
        assert raw == read(PACKAGE / "test" / name)
        installed = transform(raw, name)
        write(consumer / name, installed)
        write(evidence / ("source-" + name), raw)
        write(evidence / ("installed-" + name), installed)
        files[name] = {"source": measure(raw), "installed": measure(installed),
                       "literalReplacements": 3, "inverseExact": True}
    emit(evidence / "installed.command.json", COMMAND)
    try:
        result = subprocess.run(COMMAND, cwd=consumer, capture_output=True, check=False, timeout=300)
        code, stdout, stderr = result.returncode, result.stdout, result.stderr
    except subprocess.TimeoutExpired as exc:
        code, stdout, stderr = 124, exc.stdout or b"", exc.stderr or b""
    write(evidence / "installed.stdout", stdout)
    write(evidence / "installed.stderr", stderr)
    write(evidence / "installed.exit", f"{code}\n".encode())
    parsed = tap_observation(stdout, stderr, code)
    value = {"schema": "tria-r110-orbit-ordinary-installed-v1", "status": "PASS",
             "scope": SCOPE, "origin": origin, "fixtures": files, "shared": measure(shared),
             "run": {"exit": code, "stdout": measure(stdout), "stderr": measure(stderr),
                     "actualTapStdout": stdout.decode("utf8", errors="strict"), **parsed}}
    emit(evidence / "installed-receipt.json", value)
    return value


def join(source_log, package_report, archive, evidence):
    report_raw = read(package_report)
    report = strict_json(report_raw)
    packed = report["orbitOptionAdmissionWitness"]
    assert set(packed) == {"schema", "status", "scope", "origin", "fixtures", "shared", "run"}
    assert packed["schema"] == "tria-r110-orbit-ordinary-installed-v1"
    assert packed["status"] == "PASS" and packed["scope"] == SCOPE
    assert strict_json(read(evidence / "installed-receipt.json")) == packed
    members = archive_inventory(archive, report)
    assert current_origin(archive, report, members) == packed["origin"]
    assert set(packed["fixtures"]) == set(PINS)
    for name in PINS:
        raw = read(PACKAGE / "test" / name)
        installed = transform(raw, name)
        assert read(evidence / ("source-" + name)) == raw
        assert read(evidence / ("installed-" + name)) == installed
        assert packed["fixtures"][name] == {"source": measure(raw), "installed": measure(installed),
                                          "literalReplacements": 3, "inverseExact": True}
    shared = read(PACKAGE / "test/shared.mjs")
    assert sha(shared) == SHARED and read(evidence / "shared.mjs") == shared
    assert packed["shared"] == measure(shared)
    assert strict_json(read(evidence / "installed.command.json")) == COMMAND
    stdout, stderr = read(evidence / "installed.stdout"), read(evidence / "installed.stderr")
    assert read(evidence / "installed.exit") == b"0\n"
    observed = tap_observation(stdout, stderr, 0)
    assert packed["run"] == {"exit": 0, "stdout": measure(stdout), "stderr": measure(stderr),
                             "actualTapStdout": stdout.decode("utf8", errors="strict"), **observed}
    source_raw = read(source_log)
    source = source_observation(source_raw)
    assert source["scopedTitles"] == observed["scopedTitles"]
    return {"schema": "tria-r110-orbit-ordinary-source-installed-v1", "scope": SCOPE,
            "status": "PASS", "origin": packed["origin"], "sourceLog": measure(source_raw),
            "packageReport": measure(report_raw), "source": source,
            "installed": observed, "installedRaw": {"stdout": measure(stdout), "stderr": measure(stderr)},
            "exactNamedAssertionParity": True, "noRepeatedRuntime": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source-log", "package-report", "archive", "evidence"):
        parser.add_argument("--" + name, required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(join(args.source_log, args.package_report, args.archive, args.evidence),
                     sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
