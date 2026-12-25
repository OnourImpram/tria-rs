#!/usr/bin/env python3
"""R42 bounded pure guard audit on genuine local writer bytes and synthetic logs.
No second writer run and no native execution; temporary modifications only.
"""
import contextlib
import gzip
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import sys
import tempfile

draft, original = map(Path, sys.argv[1:])
g = runpy.run_path(str(draft / "witness.py"))
verify_writer = g["verify_writer"]
verify_native = g["verify_native"]
gzip_member = g["gzip_member"]
verify_wire = g["verify_wire"]
expected_wire = g["expected_wire"]
results = {}

def rejected(name, call, expected):
    try:
        call()
    except (ValueError, g["zlib"].error) as exc:
        if expected not in str(exc):
            raise AssertionError(f"{name}: wrong rejection {exc!s}") from exc
        results[name] = {"rejected": True, "cause": str(exc)}
    else:
        raise AssertionError(f"{name}: false acceptance")

# Actual unchanged original; no second producer invocation.
observed = verify_writer(original)
assert observed == json.loads((original / "writer-receipt.json").read_text())
results["actual_original_replay"] = True
raw = gzip_member((original / "outputs/v3-raw-aa.spz").read_bytes())
for label, offset in (("header", 8), ("position", 16), ("alpha", 34), ("DC", 36),
                      ("scale", 42), ("rotation", 48), ("SH", 56)):
    bad = bytearray(raw)
    bad[offset] ^= 1
    rejected(f"wire_{label}", lambda bad=bad: verify_wire(bytes(bad), expected_wire(), "mutant"),
             f"{label} wire mismatch")
compressed = (original / "outputs/v3-raw-aa.spz").read_bytes()
rejected("gzip_trailing", lambda: gzip_member(compressed + b"x"), "trailing")
rejected("gzip_concat", lambda: gzip_member(compressed + compressed), "concatenated")
rejected("gzip_truncated", lambda: gzip_member(compressed[:-1]), "invalid")
bad_crc = bytearray(compressed)
bad_crc[-8] ^= 1
rejected("gzip_crc", lambda: gzip_member(bytes(bad_crc)), "incorrect data check")
rejected("gzip_oversize", lambda: gzip_member(gzip.compress(b"x" * 147)), "wrong decompressed length")

with tempfile.TemporaryDirectory(prefix="tria-r42-pure-guard-") as tmp:
    root = Path(tmp)
    for rel in ("compile.exit", "source-pins.json", "source-pins.after.json",
                "writer.exit", "writer.log", "fixtures", "outputs"):
        src, dst = original / rel, root / rel
        if src.is_dir():
            shutil.copytree(src, dst)
        else:
            shutil.copyfile(src, dst)
    @contextlib.contextmanager
    def mutate(rel, data):
        p = root / rel
        old = p.read_bytes()
        p.write_bytes(data)
        try:
            yield
        finally:
            p.write_bytes(old)
    with mutate("compile.exit", b"1\n"):
        rejected("compile_exit", lambda: verify_writer(root), "compile exit")
    with mutate("writer.exit", b"1\n"):
        rejected("writer_exit", lambda: verify_writer(root), "writer exit")
    receipt = json.loads((root / "source-pins.json").read_text())
    receipt["verified_blobs"]["LICENSE"]["git_blob"] = "0" * 40
    with mutate("source-pins.json", json.dumps(receipt).encode()):
        rejected("source_pin", lambda: verify_writer(root), "source pin mismatch")
    log = (root / "writer.log").read_bytes()
    with mutate("writer.log", log + b"R42_WRITER_INPUT count=2 degree=3 mapping=verified\n"):
        rejected("writer_duplicate_marker", lambda: verify_writer(root), "mapping marker")
    with mutate("writer.log", log.replace(b"mode=v3-rdf-aa", b"mode=wrong")):
        rejected("writer_wrong_mode", lambda: verify_writer(root), "marker set/order")
    (root / "outputs/extra.spz").write_bytes(b"unwanted")
    rejected("extra_output", lambda: verify_writer(root), "output member set")
    (root / "outputs/extra.spz").unlink()

    # Synthetic native guard-only row exercise. This does not run Tria.
    source = "3a8b5d6b5b1d90404e927c8458432b07c508cd1a"
    names, markers = g["NATIVE_TESTS"], g["NATIVE_MARKERS"]
    chunks = [markers[:1], markers[1:3], markers[3:5], markers[5:]]
    native_log = "running 4 tests\n" + "".join(
        f"test {name} ... " + "\n".join(group) + "\nok\n"
        for name, group in zip(names, chunks)
    ) + "test result: ok. 4 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n"
    for filename in ("tria.expected", "tria.before", "tria.after"):
        (root / filename).write_text(source + "\n")
    for filename in ("tria.status.before", "tria.status.after"):
        (root / filename).write_bytes(b"")
    (root / "native.exit").write_text("0\n")
    (root / "native.log").write_text(native_log)
    assert verify_native(root, source)["native"]["passed"] == 4
    results["synthetic_native_guard_positive_not_runtime"] = True
    with mutate("native.exit", b"101\n"):
        rejected("native_exit", lambda: verify_native(root, source), "native exit")
    with mutate("tria.after", b"0" * 40 + b"\n"):
        rejected("native_wrong_source", lambda: verify_native(root, source), "wrong Tria source pin")
    with mutate("tria.status.after", b"?? changed\n"):
        rejected("native_dirty_checkout", lambda: verify_native(root, source), "unclean Tria source")
    with mutate("native.log", native_log.replace(names[0], "wrong_test").encode()):
        rejected("native_wrong_row", lambda: verify_native(root, source), "test inventory/order")
    with mutate("native.log", native_log.replace(markers[0], "missing").encode()):
        rejected("native_missing_marker", lambda: verify_native(root, source), "marker inventory/order")
    with mutate("native.log", native_log.replace("4 passed;", "3 passed;").encode()):
        rejected("native_wrong_count", lambda: verify_native(root, source), "exact result")
    with mutate("native.log", (native_log + markers[-1] + "\n").encode()):
        rejected("native_duplicate_marker", lambda: verify_native(root, source), "marker inventory/order")
print(json.dumps({"scope": "actual original writer replay + pure synthetic corruption and native guard controls; no native runtime",
                  "writer_receipt_sha256": hashlib.sha256((original / "writer-receipt.json").read_bytes()).hexdigest(),
                  "controls": len(results), "results": results}, indent=2, sort_keys=True))
