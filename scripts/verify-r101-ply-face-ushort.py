#!/usr/bin/env python3
"""Strict R101 PLY selected face-color evidence guard; no build or execution."""
import argparse
import hashlib
import json
import re
from pathlib import Path

BASE = "04604566bb3818e2dc8721cf27d21734ddabc000"
TREE = "067aa0537c9001a71e2251ed8ae2c8a498906c2a"
SOURCE_SHA = "0d3189b5bf739944d6db79588ef372dbae8bfcd168021128a66d22e9aa0190ac"
INSTALLED_SHA = "34e3f330cdb604bbe8a1986c0f7a221f115779dc24a4722cbd0869e688681766"
OLD_MARKERS_SHA = "7fa723c8ea9fd5acf26a6826823341404bbf0cb71821d0b3ca50b12e5ed597a7"
OLD_CANONICAL_SHA = "cdbdcd57739acbb0a376794d742bfc63e37c025c4b00d518fe0501d737f968de"
PREFIX = "# R101_PLY_FACE_U16 "
ENTRIES = ("CPU", "GPU-capable CPU")
BOOL = ("false", "true")
FORMS = [(enc, order, alpha) for enc in ("ascii", "le", "be") for order in BOOL for alpha in BOOL]
DOMAINS = ("negative", "overflow", "fraction", "nonfinite", "alpha", "duplicate_rgb", "duplicate_alpha")
MIXED = ("mixed_rgb", "mixed_alpha", "partial", "float", "alias")
PLAIN = [0, 1, 2, 0, 3, 1, 0, 3, 1]
SEAM = [0, 1, 2, 5, 3, 6, 5, 3, 6]
NATIVE_PRIOR = {
    "r101_prior_uchar_and_uint8_all_encodings_orders_alpha",
    "r101_prior_ushort_vertex_and_unsupported_mixed_face_groups",
    "r101_prior_binary_truncation_and_small_index_budget",
}
NATIVE_REDS = {
    "r101_desired_ushort_uint16_face_color_all_encodings_orders_alpha": "R101 all 24 valid homogeneous uint16 observations must retain color seams and precision",
    "r101_desired_equal_cross_depth_colors_and_vertex_fallback": "equivalent cross-depth face colors and uncolored vertex fallback must retain semantics",
    "r101_desired_selected_ushort_domain_and_limits": "selected uint16 faces must reject invalid property domains before mutation/allocation",
    "r101_desired_uint16_with_existing_uv_chart": "existing UV seam must retain selected U16 face RGB(A) without extra duplicate vertices",
}
REPLACEMENTS = (
    ("../src/index.ts", "@tria-rs/web"),
    ("../src/gpu.ts", "@tria-rs/web/gpu"),
    ('new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)', 'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    ('new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)', 'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def literal(value):
    return json.dumps(value, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def json_pairs(pairs):
    result = {}
    for k, v in pairs:
        assert k not in result, f"duplicate JSON key: {k}"
        result[k] = v
    return result


def parse_row(raw):
    value = json.loads(raw, object_pairs_hook=json_pairs, parse_constant=lambda v: (_ for _ in ()).throw(ValueError(v)))
    assert literal(value) == raw, "noncanonical literal marker"
    return value


def convert(source, replacements):
    for a, b in replacements:
        # @tria-rs/web is also a prefix of other replacements; exact source
        # occurrence count and final byte digest close substitution ambiguity.
        assert source.count(a) == 1, f"nonunique replacement {a}"
        source = source.replace(a, b)
    return source


def installed_fixture(source):
    assert sha(source) == SOURCE_SHA
    result = convert(source.decode("utf-8"), REPLACEMENTS).encode("utf-8")
    assert sha(result) == INSTALLED_SHA
    # Quoted module specifiers avoid matching the prefix of /gpu or /wasm.
    inverse = ((b, a) for a, b in reversed(REPLACEMENTS[2:]))
    reverse = convert(result.decode("utf-8"), inverse)
    for a, b in reversed(REPLACEMENTS[:2]):
        reverse = convert(reverse, ((f'"{b}"', f'"{a}"'),))
    assert reverse.encode("utf-8") == source
    return result


def web_guard(mode, stdout, stderr, status):
    old_mode = mode == "old"
    assert status == (1 if old_mode else 0)
    assert not stderr
    lines = stdout.splitlines()
    titles = []
    for entry in ENTRIES:
        titles.append(entry + ": R101 prior U8 face, U16 vertex and unsupported-schema controls")
        titles.extend(f"{entry}: R101 U16 face {enc} colorFirst={order} alpha={alpha}" for enc, order, alpha in FORMS)
        titles.append(entry + ": R101 U16 selected domain rejection atomic")
    assert len(titles) == 28
    assert lines.count("TAP version 13") == lines.count("1..28") == 1
    summary = {"tests":28, "suites":0, "pass":2 if old_mode else 28, "fail":26 if old_mode else 0, "cancelled":0, "skipped":0, "todo":0}
    for key, val in summary.items():
        assert [line for line in lines if line.startswith(f"# {key} ")] == [f"# {key} {val}"]
    assert [line.removeprefix("# Subtest: ") for line in lines if line.startswith("# Subtest: ")] == titles
    found = [(i, m.groups()) for i, line in enumerate(lines) if (m := re.fullmatch(r"(ok|not ok) (\d+) - (.+)", line))]
    assert len(found) == 28
    for index, (i, (result, number, title)) in enumerate(found, 1):
        red = old_mode and index not in (1, 15)
        assert (result, number, title) == ("not ok" if red else "ok", str(index), titles[index-1])
        block = lines[i:found[index][0] if index < len(found) else len(lines)]
        if red:
            sentinel = ("R101 selected unsigned-short face scalar and duplicate domains must be rejected" if index in (14,28) else "R101 homogeneous U16 face RGB(A) must match complete baked oracle")
            for expected in ("  failureType: 'testCodeFailure'", f"  error: '{sentinel}'", "  code: 'ERR_ASSERTION'", "  name: 'AssertionError'"):
                assert block.count(expected) == 1, (title, expected)
        else:
            assert not any("failureType:" in line for line in block)
    raw = [line.removeprefix(PREFIX) for line in lines if line.startswith(PREFIX)]
    assert len(raw) == 28
    rows = [parse_row(line) for line in raw]
    for k, entry in enumerate(ENTRIES):
        block = rows[k*14:(k+1)*14]
        assert all(row["entry"] == entry for row in block)
        assert block[0]["case"] == "control" and block[0]["forms"] == 12 and block[0]["mixedFallback"] == 5
        assert [(r["enc"], str(r["order"]).lower(), str(r["alpha"]).lower()) for r in block[0]["rows"]] == FORMS
        for row, (enc, order, alpha) in zip(block[1:13], FORMS):
            assert row["case"] == "u16"
            assert (row["enc"], str(row["order"]).lower(), str(row["alpha"]).lower()) == (enc,order,alpha)
            assert row["old"] is old_mode and row["desired"] is not old_mode
            assert row["owned"] is True and row["geometryExact"] is True
            assert row["vertices"] == (5 if old_mode else 7)
            assert row["indices"] == (PLAIN if old_mode else SEAM)
            assert row["rgba"] == row["oldRgba" if old_mode else "goldRgba"]
            assert row["glb"] == row["oldGlb" if old_mode else "goldGlb"]
            assert row["oldRgba"] != row["goldRgba"] and row["oldGlb"] != row["goldGlb"]
        assert block[13]["case"] == "domain"
        assert [row["name"] for row in block[13]["rows"]] == list(DOMAINS)
        for d in block[13]["rows"]:
            assert d["old"] is old_mode and d["desired"] is not old_mode and d["atomic"] is True
    original_hash = sha("\n".join(raw).encode())
    # Exact inverse for the only allowed change from OLD to corrected rows.
    for r in rows:
        if r["case"] == "u16":
            r.update(old=True, desired=False, vertices=5, indices=PLAIN, rgba=r["oldRgba"], glb=r["oldGlb"])
        elif r["case"] == "domain":
            for d in r["rows"]:
                d.update(old=True, desired=False)
    prior_hash = sha("\n".join(map(literal,rows)).encode())
    assert prior_hash == OLD_MARKERS_SHA, "non-red marker bytes/controls changed"
    if old_mode:
        assert original_hash == OLD_MARKERS_SHA
        # Local receipt uses canonical concatenated sorted-key rows.
        canonical = sha("\n".join(json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False) for x in rows).encode())
        assert canonical == OLD_CANONICAL_SHA
    return {"mode":mode,"tests":28,"passes":summary["pass"],"requiredRed":summary["fail"],"markerSha256":original_hash,"inverseOldMarkerSha256":prior_hash}


def native_guard(mode, output, status):
    old_mode = mode == "old"
    assert status == (101 if old_mode else 0)
    assert re.search(r"^running 7 tests$", output, re.M)
    summary = f"test result: {'FAILED' if old_mode else 'ok'}. {3 if old_mode else 7} passed; {4 if old_mode else 0} failed; 0 ignored; 0 measured; 0 filtered out"
    assert output.count(summary) == 1
    names = re.findall(r"^test (r101_[a-z0-9_]+) \.\.\.", output, re.M)
    assert len(names) == 7 and set(names) == NATIVE_PRIOR | NATIVE_REDS.keys()
    failures = re.findall(r"^    (r101_[a-z0-9_]+)$",output,re.M)
    assert sorted(failures) == (sorted(NATIVE_REDS) if old_mode else [])
    for sentinel in NATIVE_REDS.values():
        assert output.count(sentinel) == (1 if old_mode else 0), sentinel
    encs = ("ascii","binary_little_endian","binary_big_endian")
    flags = f"old={str(old_mode).lower()} desired={str(not old_mode).lower()}"
    markers = [
        f"R101_PLY_PRIOR encoding={enc} color_first={order} alpha={alpha} uchar_exact=true both=true"
        for enc in encs for order in BOOL for alpha in BOOL
    ] + [
        f"R101_PLY_PRIOR mode={case} vertex_fallback_exact=true both=true" for case in MIXED
    ] + ["R101_PLY_PRIOR truncated_binary_and_index_cap=true"] + [
        f"R101_PLY_U16 encoding={enc} color_first={order} alpha={alpha} bounded={bounded} {flags} geometry_exact=true"
        for enc in encs for order in BOOL for alpha in BOOL for bounded in BOOL
    ] + [
        f"R101_PLY_MIXED_ELEMENTS bounded={bounded} {flags} equal_rgba_no_split=true" for bounded in BOOL
    ] + [
        f"R101_PLY_FALLBACK bounded={bounded} {flags} vertex_fallback=true" for bounded in BOOL
    ] + [
        f"R101_PLY_DOMAIN case={case} bounded={bounded} {flags}" for case in DOMAINS for bounded in BOOL
    ] + [
        f"R101_PLY_DOMAIN case={case} {flags}" for case in ("output_vertex_cap","aggregate_vertices")
    ] + [
        f"R101_PLY_UV bounded={bounded} {flags} no_extra_split=true" for bounded in BOOL
    ]
    raw = re.findall(r"R101_PLY_[A-Z0-9_]+ [^\n\r]+",output)
    assert len(raw) == len(markers) == 64
    assert sorted(raw) == sorted(markers), "unexpected native PLY measurement"
    return {"mode":mode,"tests":7,"passes":3 if old_mode else 7,"requiredRed":4 if old_mode else 0,"markers":64,"markerSha256":sha("\n".join(raw).encode())}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("old","green","installed-fixture"))
    p.add_argument("kind", choices=("web","native"))
    p.add_argument("fixture", type=Path)
    p.add_argument("stdout", type=Path)
    p.add_argument("stderr", type=Path, nargs="?")
    p.add_argument("exit", type=int, nargs="?")
    p.add_argument("--installed", action="store_true")
    p.add_argument("--fixture-sha")
    a = p.parse_args()
    fixture = a.fixture.read_bytes()
    if a.mode == "installed-fixture":
        assert a.kind == "web" and not a.installed
        assert a.stderr is None and a.exit is None
        a.stdout.write_bytes(installed_fixture(fixture))
        return
    assert a.stderr is not None and a.exit is not None
    output = a.stdout.read_bytes()
    stderr = a.stderr.read_bytes()
    if a.kind == "web":
        assert sha(fixture) == (INSTALLED_SHA if a.installed else SOURCE_SHA)
        result = web_guard(a.mode, output.decode(),stderr.decode(),a.exit)
    else:
        assert not a.installed and a.fixture_sha is not None and sha(fixture) == a.fixture_sha
        assert not stderr,"native log must be merged once to preserve actual test ordering"
        result = native_guard(a.mode,output.decode(),a.exit)
    print(json.dumps({"fixtureSha256":sha(fixture),"stdoutSha256":sha(output),"stderrSha256":sha(stderr),**result},sort_keys=True,indent=2))


if __name__ == "__main__":
    main()
