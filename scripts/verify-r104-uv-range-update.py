#!/usr/bin/env python3
"""Exact frozen R104 selected UV edit OLD/NEW source, installed, strict type and legacy native receipts."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct

SOURCE_SHA = "e8805780ec24871515b32f78a230cd2ae85902b2adbdb4d99fa658da4e31764a"
INSTALLED_SHA = "f4740c1120c9bf0531ff88675a62851e3eb076310070e1779032a2bcce273dc8"
SOURCE_TYPE_SHA = "09049c6b924fef64de85e297d839839079cb79c0cbb701fc65f13ff6d24a5fac"
INSTALLED_TYPE_SHA = "71d3cda98c98598a7fe7b70ed7cbd88336aee2d33d33a5c845f94032963c9289"
NATIVE_CONTROL_SHA = "fd1b9c12a93b50ba9a56e132a1e27f8363a76c54bd04371adae3315b46c621fc"
OLD_RAW_SHA = "405422d8177cd30f125cfba8e8cd0a609fd39dc7bd96b4734612c97674826977"
PREFIX = "# R104_UV_RANGE_UPDATE "
ENTRIES = ("CPU", "GPU-capable CPU")
TITLES = [entry + ": R104 " + name for entry in ENTRIES for name in (
    "legacy complete UV replacement and bounded selected-read control",
    "selected primary UV edit, exact rendered reference and ownership",
    "bounded UV edit transport and atomic denials")]
CONTROLS = {1, 4}
RUNTIME_REPLACEMENTS = [
    ("../src/index.ts", "@tria-rs/web"),
    ("../src/gpu.ts", "@tria-rs/web/gpu"),
    ("../wasm/tria_wasm.js", "@tria-rs/web/wasm/tria_wasm.js"),
    ("../wasm/tria_wasm_gpu.js", "@tria-rs/web/wasm/tria_wasm_gpu.js"),
    ('new URL("../wasm/tria_wasm_bg.wasm",import.meta.url)', 'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))'),
    ('new URL("../wasm/tria_wasm_gpu_bg.wasm",import.meta.url)', 'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))'),
]
TYPE_REPLACEMENTS = RUNTIME_REPLACEMENTS[:2]
NATIVE_TITLE = "geometry::r104_uv_range_controls::r104_uv_range_native_existing_whole_edit_and_hidden_uv0_control"
NATIVE_MARK = "R104_UV_RANGE_NATIVE_LEGACY payload=504 selected=16 full_partial_denied=true complete_cap=true hidden_uv0=true uv1=true owned=true clone=true exact_packet=true"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def pairs(items):
    result = {}
    for key, value in items:
        assert key not in result, "duplicate JSON key"
        result[key] = value
    return result


def strict_json(s):
    return json.loads(s, object_pairs_hook=pairs, parse_constant=lambda x: (_ for _ in ()).throw(ValueError(x)))


def literal(obj):
    return json.dumps(obj, separators=(",", ":"), allow_nan=False, ensure_ascii=False)


def convert(s, replacements):
    for a, b in replacements:
        assert s.count(a) == 1 and b not in s, ("nonunique literal replacement", a)
        s = s.replace(a, b)
    return s


def installed(source, types=False):
    assert sha(source) == (SOURCE_TYPE_SHA if types else SOURCE_SHA)
    replacements = TYPE_REPLACEMENTS if types else RUNTIME_REPLACEMENTS
    output = convert(source.decode("utf-8"), replacements).encode("utf-8")
    assert sha(output) == (INSTALLED_TYPE_SHA if types else INSTALLED_SHA)
    assert convert(output.decode("utf-8"), [(b, a) for a, b in reversed(replacements)]).encode("utf-8") == source
    return output


def words(xs):
    return [struct.unpack("<I", struct.pack("<f", x))[0] for x in xs]


def frame(changed):
    # Independent dyadic projected triangle oracle, complete 96x72 RGBA.
    red, green, black = bytes((255, 0, 0, 255)), bytes((0, 255, 0, 255)), bytes((0, 0, 0, 255))
    pixels = bytearray(black * (96 * 72))
    for shift, second in ((-24, red if changed else green), (0, green), (24, red if changed else green)):
        for left, color in ((36, red), (54, second)):
            for y in range(45, 51):
                for x in range(left + shift, left + shift + 6):
                    if 2 * abs(2*x + 1 - 2*(left + shift + 3)) < 2*y + 1 - 90:
                        at = (y*96 + x)*4
                        pixels[at:at+4] = color
    return sha(pixels)


def expected(mode):
    old_frame, new_frame = frame(False), frame(True)
    assert (old_frame, new_frame) == (
        "a28065d9b0e55f2f7d0ae7540e0a513030ef1774bf96628f8c0e5f615418be42",
        "24634b25867ac165560803166410fe77bd54c3d230c11e456391d765244092ed",
    )
    control = dict(completePayload=456, selectedPayload=24, oldWords=words([.75,.5]*3),
                   patchWords=words([.25,.5]*3), wholeCapDenied=True, wholePartialDenied=True,
                   legacyWholeEdit=True, cloneUnchanged=True, bindingsUnchanged=True, ownedRead=True,
                   oldFrame=old_frame, newFrame=new_frame)
    edit = dict(selectedBytes=24, completePayload=456, rawCalls=1, wholeCalls=0, metadataTouches=0,
                referenceExact=True, allOtherStreamsExact=True, ownedInput=True, oldSnapshotOwned=True,
                cloneUnchanged=True, bindingsUnchanged=True, rawExact=True, repeatNoOpValues=True,
                signedWords=words([-0.,1.5]), pointWords=words([-0.,-.25]), line=[0,0,2,-1],
                oldFrame=old_frame, newFrame=new_frame)
    deny = dict(js=69, rawCalls=0, coercions=0, native=5, rawTyped=11, disposedPrecall=True,
                reentrantDisposed=True, wholeCapNoOpDenied=True, unchanged=True)
    rows = []
    for entry in ENTRIES:
        rows.append(dict(entry=entry, case="control", old=control))
        if mode == "old":
            rows.extend(dict(entry=entry, case=case, types=["undefined","undefined"],
                             errorClass="TypeError", rawErrorClass="TypeError", unchanged=True)
                        for case in ("edit-absent","denials-absent"))
        else:
            rows.append(dict(entry=entry, case="edit", result=edit))
            rows.append(dict(entry=entry, case="denials", result=deny))
    return rows


def validate(stdout, stderr, exit_code, mode):
    assert mode in ("old","green")
    assert exit_code == (1 if mode == "old" else 0) and not stderr
    lines = stdout.splitlines()
    assert lines.count("TAP version 13") == lines.count("1..6") == 1
    summary = dict(tests=6, suites=0, **{"pass":2 if mode=="old" else 6,"fail":4 if mode=="old" else 0},
                   cancelled=0, skipped=0, todo=0)
    for key, value in summary.items():
        assert [line for line in lines if line.startswith("# "+key+" ")] == [f"# {key} {value}"]
    assert [line.removeprefix("# Subtest: ") for line in lines if line.startswith("# Subtest: ")] == TITLES
    found = [(i, m.groups()) for i, line in enumerate(lines) if (m := re.fullmatch(r"(ok|not ok) (\d+) - (.+)", line))]
    assert len(found) == 6
    for j, (i, (status, number, title)) in enumerate(found, 1):
        red = mode == "old" and j not in CONTROLS
        assert (status, number, title) == ("not ok" if red else "ok", str(j), TITLES[j-1])
        block = lines[i:(found[j][0] if j < len(found) else len(lines))]
        if red:
            for sentinel in ("  error: 'R104_UV_RANGE_UPDATE_REQUIRED'", "  code: 'ERR_ASSERTION'",
                             "  name: 'AssertionError'", "  operator: 'fail'", "  failureType: 'testCodeFailure'"):
                assert block.count(sentinel) == 1, (j,sentinel)
            assert sum("requireApi (" in line for line in block) == 1
        else:
            assert not any("failureType:" in line or "R104_UV_RANGE_UPDATE_REQUIRED" in line for line in block)
    raw = [line.removeprefix(PREFIX) for line in lines if line.startswith(PREFIX)]
    rows = expected(mode)
    assert len(raw) == 6 and sum("R104_UV_RANGE_UPDATE " in line for line in lines) == 6
    assert [strict_json(line) for line in raw] == rows
    assert raw == [literal(row) for row in rows]
    digest = sha("\n".join(raw).encode())
    if mode == "old":
        assert digest == OLD_RAW_SHA
    return dict(mode=mode, tests=6, passes=summary["pass"], requiredRed=summary["fail"], markerSha256=digest, rows=rows)


def validate_types(stdout, stderr, exit_code, mode):
    assert mode in ("old","green")
    if mode == "green":
        assert exit_code == 0 and not stdout and not stderr
        return dict(mode=mode, diagnostics=[])
    assert exit_code in (1, 2) and not stderr
    diagnostics = []
    for line in stdout.splitlines():
        match = re.fullmatch(r"(.*r104-uv-range-update\.types\.ts)\((\d+),(\d+)\): error TS(\d+): (.+)", line)
        assert match, ("unexpected compiler output", line)
        _, row, col, code, msg = match.groups()
        row, col, code = map(int,(row,col,code))
        assert code in (2339,2551) and msg.startswith("Property 'updateUvsRange' does not exist on type 'Geometries'.")
        if code == 2551:
            assert msg in [f"Property 'updateUvsRange' does not exist on type 'Geometries'. Did you mean '{suggestion}'?"
                           for suggestion in ("updateColorsRange","updatePositionsRange","updateIndexRange")]
        else:
            assert msg == "Property 'updateUvsRange' does not exist on type 'Geometries'."
        diagnostics.append(dict(line=row,column=col,code=code))
    assert [(d["line"], d["column"]) for d in diagnostics] == [(6,36),(7,37)], diagnostics
    return dict(mode=mode,diagnostics=diagnostics)


def validate_native(stdout, stderr, exit_code):
    assert exit_code == 0 and not re.search(r"(^|\n)error(?:\[|:)",stderr)
    assert stdout.count(NATIVE_MARK) == 1
    assert len(re.findall(r"(?m)^running [0-9]+ tests?$", stdout)) == 1
    assert re.search(r"(?m)^running 1 test$",stdout)
    assert re.search(r"(?m)^test "+re.escape(NATIVE_TITLE)+r" \.\.\. (?:"
                     +re.escape(NATIVE_MARK)+r"\n)?ok$",stdout)
    results = re.findall(r"(?m)^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out; .+$",stdout)
    assert len(results) == 1
    return dict(nativeLegacyTests=1,marker=NATIVE_MARK,hiddenUv0=True,completePayload=504,noAbsentSymbol=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("installed")
    p.add_argument("source", type=Path)
    p.add_argument("target", type=Path)
    p.add_argument("--types", action="store_true")
    p = sub.add_parser("verify")
    p.add_argument("mode",choices=("old","green"))
    p.add_argument("stdout",type=Path)
    p.add_argument("stderr",type=Path)
    p.add_argument("exit",type=int)
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--types",action="store_true")
    modes.add_argument("--native",action="store_true")
    a = parser.parse_args()
    if a.action=="installed":
        assert not a.target.exists()
        a.target.write_bytes(installed(a.source.read_bytes(),a.types))
    else:
        stdout,stderr=a.stdout.read_text(),a.stderr.read_text()
        result = validate_types(stdout,stderr,a.exit,a.mode) if a.types else validate_native(stdout,stderr,a.exit) if a.native else validate(stdout,stderr,a.exit,a.mode)
        print(json.dumps(result,sort_keys=True,indent=2))
