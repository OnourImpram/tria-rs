#!/usr/bin/env python3
"""Strict guard for explicitly missing additive native/TS snapshot APIs."""
import hashlib
import json
import pathlib
import re
import sys

root = pathlib.Path(sys.argv[1])
report_path = pathlib.Path(sys.argv[2])
archive_path = pathlib.Path(sys.argv[3])
consumer = pathlib.Path(sys.argv[4])
sha = lambda data: hashlib.sha256(data).hexdigest()

assert archive_path.stat().st_size == 2678808
assert sha(archive_path.read_bytes()) == "c7fee5eaf5d6c079f506ad30530ae219e63601653b5efff767947140a0df82ed"
report_raw = report_path.read_bytes()
assert len(report_raw) == 97307
assert sha(report_raw) == "3fca5e79e07839b873d74810168a74effadb997053d2bc94df633ac693148ae3"
report = json.loads(report_raw)
assert report["archiveSha256"] == sha(archive_path.read_bytes())
assert len(report["files"]) == 70
pkg = consumer / "node_modules/@tria-rs/web"
actual_rows = [
    {"path": p.relative_to(pkg).as_posix(), "bytes": len(b), "sha256": sha(b)}
    for p in sorted(pkg.rglob("*"))
    if p.is_file()
    for b in [p.read_bytes()]
]
assert actual_rows == report["files"]
inventory = sha(json.dumps([[r["path"], r["sha256"]] for r in actual_rows], separators=(",", ":")).encode())
assert inventory == "b46d9469eeecba639fc17f25a86a94a857e54b2b04f27ffda25ea64e4e476130"
assert (root / "type-inventory-before.txt").read_text().strip() == inventory
assert sha((consumer / "r60-texture-readpixels.types.ts").read_bytes()) == "5d1b46bcd1154d38d64575f2d7734285b8038d04848c685f28212fe38717af77"
assert (root / "tsc-version.txt").read_text().strip() == "Version 6.0.2"

expected_ts = [
    (2, 45, 2305, """Module '"@tria-rs/web"' has no exported member 'TexturePixelSnapshot'."""),
    (5, 46, 2339, "Property 'readPixels' does not exist on type 'Textures'."),
    (6, 48, 2339, "Property 'readPixels' does not exist on type 'Textures'."),
]

def ts_guard(text, rc):
    assert rc == 2
    lines = text.splitlines()
    rows = []
    for line in lines:
        m = re.fullmatch(r"(?:.*[/\\])?r60-texture-readpixels\.types\.ts\((\d+),(\d+)\): error TS(\d+): (.+)", line)
        assert m, line
        rows.append((int(m[1]), int(m[2]), int(m[3]), m[4]))
    assert rows == expected_ts
    return [{"line": a, "column": b, "code": f"TS{c}", "message": d} for a, b, c, d in rows]

def native_guard(raw, rc):
    assert rc == 101
    rows = [json.loads(line) for line in raw.splitlines() if line]
    errors = [r for r in rows if r.get("reason") == "compiler-message" and r["message"].get("level") == "error"]
    coded = [r for r in errors if r["message"].get("code") is not None]
    assert len(coded) == 1
    r = coded[0]
    m = r["message"]
    assert r["target"]["name"] == "tria_wasm"
    assert m["code"]["code"] == "E0599"
    assert m["message"] in (
        "no method named `texture_pixel_snapshot` found for reference `&TriaEngine` in the current scope",
        "no method named `texture_pixel_snapshot` found for reference `&textures::TriaEngine` in the current scope",
        "no method named `texture_pixel_snapshot` found for reference `&crate::TriaEngine` in the current scope",
    )
    spans = [s for s in m["spans"] if s["is_primary"]]
    assert len(spans) == 1
    s = spans[0]
    assert s["file_name"] in ("src/textures/r60_readback_tests.rs", "crates/tria-wasm/src/textures/r60_readback_tests.rs")
    assert s["line_start"] == s["line_end"] == 14
    assert "engine.texture_pixel_snapshot(id, max_bytes)" in s["text"][0]["text"].strip()
    summaries = [r["message"] for r in errors if r["message"].get("code") is None]
    assert len(summaries) <= 1
    assert all(m["message"] == "aborting due to 1 previous error" and not m.get("spans") for m in summaries)
    assert [r["success"] for r in rows if r.get("reason") == "build-finished"] == [False]
    return {"code": "E0599", "line": 14, "file": s["file_name"], "message": m["message"], "otherErrors": 0}

def read_result(name, checker):
    b = (root / (name + ".log")).read_bytes()
    rc = int((root / (name + ".exit")).read_text())
    return {"bytes": len(b), "sha256": sha(b), "exit": rc, "diagnostics": checker(b.decode(), rc)}

receipt = {
    "scope": "Actual missing additive texture snapshot native and installed strict Typescript, old accepted package only",
    "archive": {"bytes": 2678808, "sha256": report["archiveSha256"]},
    "members": 70, "inventoryBeforeAfter": inventory,
    "typescript": {name: read_result("types-"+name, ts_guard) for name in ("Bundler", "NodeNext")},
    "native": {name: read_result("native-"+name, native_guard) for name in ("base", "assets")},
    "allMissingOnly": True,
}
print(json.dumps(receipt, indent=2))
