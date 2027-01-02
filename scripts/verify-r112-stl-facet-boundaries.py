#!/usr/bin/env python3
"""Frozen R112 ASCII STL actual OLD/NEW raw observer. No product invocation."""
import argparse
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = "crates/tria-geometry/tests/r112-stl-facet-boundaries.tsv"
NATIVE = "crates/tria-geometry/tests/r112_stl_facet_boundaries.rs"
WEB = "packages/tria-web/test/r112-stl-facet-boundaries.test.mjs"
CORPUS_SHA = "0066a76d5d6ae8ea857f8af26dc884afa93ed3d1a4a4a2206618989f998939e6"
NATIVE_SHA = "67f72a970f7c992156955c536382619a658c375834babfd435e8901b16633a01"
SOURCE_SHA = "96d1f4aa37f3bda12f3a346e0403ffd7c3823ba10ee21667ca8a40979590fd57"
INSTALLED_SHA = "39049352793e9be0988e60df14255c037dd6988eb4cc2f171476cfede1a246a9"
TESTS = ("r112_stl_facet_boundary_controls", "r112_stl_facet_boundary_prior_denials",
         "r112_stl_facet_boundary_required")
GROUPS = ("healthy", "deny", "target")
ENTRIES = ("base", "asset")
TITLES = tuple(f"R112 {entry} STL {label}" for entry in ENTRIES for label in
               ("healthy controls", "prior denials", "facet boundary required"))
REPLACE = (
    (b"../src/index.ts", b"@tria-rs/web"),
    (b"../src/gpu.ts", b"@tria-rs/web/gpu"),
    (b"../wasm/tria_wasm_bg.wasm", b"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"),
    (b"../wasm/tria_wasm_gpu_bg.wasm", b"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"),
    (b"../../../crates/tria-geometry/tests/r112-stl-facet-boundaries.tsv", b"./r112-stl-facet-boundaries.tsv"),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def fnv(data):
    h = 0xcbf29ce484222325
    for b in data:
        h = ((h ^ b) * 0x100000001b3) & ((1 << 64) - 1)
    return f"{h:016x}"


def transform(data):
    assert sha(data) == SOURCE_SHA
    for old, new in REPLACE:
        assert data.count(old) == 1
        data = data.replace(old, new)
    assert sha(data) == INSTALLED_SHA
    inverse = data
    for old, new in reversed(REPLACE):
        assert inverse.count(new + b'"') == 1
        inverse = inverse.replace(new + b'"', old + b'"')
    assert sha(inverse) == SOURCE_SHA
    return data


def fixtures(root):
    corpus = (root / CORPUS).read_bytes()
    assert sha(corpus) == CORPUS_SHA
    rows = corpus.decode("ascii").splitlines()
    assert rows[0] == "case\tgroup\twire\tdesired\told"
    data = [dict(zip(("case","group","wire","desired","old"), row.split("\t"), strict=True))
            for row in rows[1:]]
    assert len(data) == len({r["case"] for r in data}) == 18
    assert [sum(r["group"] == group for r in data) for group in GROUPS] == [6,6,6]
    for row in data:
        wire = bytes.fromhex(row["wire"])
        assert wire.hex() == row["wire"] and wire and len(wire) < 1024
        assert (row["desired"] != row["old"]) == (row["group"] == "target")
    return data


def expected_rows(rows, old, entry=None):
    result = []
    for group in GROUPS:
        for row in rows:
            if row["group"] == group:
                wire = bytes.fromhex(row["wire"])
                fields = [row["case"], group, str(len(wire)), fnv(wire),
                          row["old"] if old else row["desired"]]
                result.append("\t".join(([entry] if entry else []) + fields))
    return result


def native(root, stdout, stderr, rc, old):
    assert sha((root / NATIVE).read_bytes()) == NATIVE_SHA
    assert rc == (101 if old else 0)
    combined = stdout + "\n" + stderr
    assert re.findall(r"(?m)^test ([A-Za-z0-9_]+) \.\.\. ", stdout) == list(TESTS)
    summaries = re.findall(r"(?m)^test result: (.*)$", stdout)
    summary = f"{'FAILED' if old else 'ok'}. {2 if old else 3} passed; {1 if old else 0} failed; 0 ignored; 0 measured; 0 filtered out;"
    assert len(summaries) == 1 and summaries[0].startswith(summary)
    for name in TESTS:
        assert len(re.findall(r"(?m)^\s+"+name+r"$", stdout)) == int(old and name==TESTS[-1])
    assert len(re.findall(r"(?m)^thread .* panicked at ", combined)) == int(old)
    assert combined.count("R112_STL_BOUNDARY_REQUIRED") == int(old)
    if old:
        assert re.findall(r"(?m)^thread '([^']+)'(?: \(\d+\))? panicked at ", combined) == [TESTS[-1]]
        assert re.findall(r"(?m)^\s*left: (\d+)\s*$", combined) == ["6"]
        assert re.findall(r"(?m)^\s*right: (\d+)\s*$", combined) == ["0"]
    assert not re.search(r"(?m)^error(?:\[[^\]]+\])?: (?!test failed)", stderr)
    literal = []
    for line in stdout.splitlines():
        if "R112_STL_NATIVE " in line:
            prefix, row = line.split("R112_STL_NATIVE ", 1)
            assert not prefix or re.fullmatch(r"test [A-Za-z0-9_]+ \.\.\. ", prefix)
            literal.append(row)
    rows = fixtures(root)
    assert literal == expected_rows(rows, old)
    return {"tests":3, "passed":2 if old else 3, "failed":int(old), "rows":18,
            "divergences":6 if old else 0, "retained":12, "markerSha256":sha("\n".join(literal).encode())}


def web(root, stdout, stderr, rc, old, route, executed_fixture):
    source = (root / WEB).read_bytes()
    transformed = transform(source)
    assert executed_fixture.read_bytes() == (source if route == "source" else transformed)
    assert rc == (1 if old else 0) and stderr == ""
    statuses = re.findall(r"(?m)^(ok|not ok) (\d+) - (.+)$", stdout)
    assert statuses == [("not ok" if old and i in (3,6) else "ok", str(i), title)
                        for i,title in enumerate(TITLES, 1)]
    assert re.findall(r"(?m)^1\.\.(\d+)$", stdout) == ["6"]
    for k,v in {"tests":6,"suites":0,"pass":4 if old else 6,"fail":2 if old else 0,
                "cancelled":0,"skipped":0,"todo":0}.items():
        assert re.findall(rf"(?m)^# {k} (\d+)$",stdout) == [str(v)]
    assert stdout.count("R112_STL_WEB_BOUNDARY_REQUIRED") == (2 if old else 0)
    if old:
        assert re.findall(r"(?m)^  expected: (.+)$",stdout) == ["0","0"]
        assert re.findall(r"(?m)^  actual: (.+)$",stdout) == ["6","6"]
    literal = []
    for line in stdout.splitlines():
        if "R112_STL_WEB " in line:
            assert line.startswith("# R112_STL_WEB ")
            literal.append(line[len("# R112_STL_WEB "):])
    rows = fixtures(root)
    # Node TAP retains the console rows with tab separators escaped as
    # literal backslash-t. Verify the exact raw representation first, then
    # report a separate canonical marker digest. Never normalize anything
    # outside the six explicitly delimited fields.
    expected = [v for e in ENTRIES for v in expected_rows(rows,old,e)]
    tap_separator = chr(92) * 2 + "t"  # actual Node24 TAP escapes the tab twice
    assert literal == [v.replace("\t", tap_separator) for v in expected]
    canonical = [v.replace(tap_separator, "\t") for v in literal]
    assert canonical == expected
    return {"tests":6,"passed":4 if old else 6,"failed":2 if old else 0,"rows":36,
            "divergences":12 if old else 0,"retained":24,"markerSha256":sha("\n".join(literal).encode()),
            "canonicalMarkerSha256":sha("\n".join(canonical).encode()),
            "sourceFixtureSha256":SOURCE_SHA,"executedFixtureSha256":sha(executed_fixture.read_bytes()),
            "route":route,"literalReplacements":5 if route=="installed" else 0}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, default=ROOT)
    p.add_argument("--mode", choices=("old","new"), required=True)
    p.add_argument("--route", choices=("native","source","installed"), required=True)
    p.add_argument("--stdout", type=Path, required=True)
    p.add_argument("--stderr", type=Path, required=True)
    p.add_argument("--exit", type=Path, required=True)
    p.add_argument("--executed-fixture", type=Path)
    a=p.parse_args()
    stdout=a.stdout.read_bytes().decode("utf8",errors="strict")
    stderr=a.stderr.read_bytes().decode("utf8",errors="strict")
    value=a.exit.read_text(encoding="ascii")
    assert re.fullmatch(r"(?:0|1|101)\n",value)
    rc=int(value); old=a.mode=="old"
    if a.route=="native":
        assert a.executed_fixture is None
        result=native(a.root,stdout,stderr,rc,old)
    else:
        assert a.executed_fixture is not None
        result=web(a.root,stdout,stderr,rc,old,a.route,a.executed_fixture)
    print(json.dumps(result,sort_keys=True))


if __name__ == "__main__":
    main()
