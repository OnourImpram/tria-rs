#!/usr/bin/env python3
"""R42 test-only fixture and independent strict oracle, no third-party code imported."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import struct
import sys
import zlib
from pathlib import Path

PIN = "affd0ecea7fbb4c265ee119475af7ee5b2997482"
SOURCE_PINS = {
    "LICENSE": "0a161ebec334e83539b823c56ae15a90942326ab",
    "src/cc/load-spz.cc": "59930fb20c2227577921dd09c3d38649475b339c",
    "src/cc/load-spz.h": "a20c94160945e63dedfd6d4f260417a987dcd42e",
    "src/cc/splat-types.cc": "7369bc42e15ba3cc02eab76316faceb0ea358278",
    "src/cc/splat-types.h": "4ac5606cbdf98727b1b5758add0f83c81ff6ca29",
    "src/cc/splat-c-types.cc": "94489f2389d474fef405ac9c8296ea7fa58ac58d",
    "src/cc/splat-c-types.h": "97ab5e935161db7b2cda7fda11428c11c5659ac7",
    "src/cc/splat-utils.h": "443d5c398c8d2b732af012b0b02794672fb6cba8",
}
MAX_BYTES = 4096
MODES = ("v3-raw-aa", "v3-raw-noaa", "v3-rdf-aa", "v4-default")
POS_UNITS = ((1536.25, -2560.25, 4608.25), (-5120.25, 2048.25, -3584.25))
POS_EXPECTED = ((1536, -2560, 4608), (-5120, 2048, -3584))
LOG_SCALE = ((-2.25, -1.1875, -3.015625), (-1.75, -2.546875, -.875))
SCALE_BYTES = ((124, 141, 112), (132, 119, 146))
Q_WXYZ = ((.8, .1, -.4, math.sqrt(.19)), (.25, -.9, -.2, math.sqrt(.0875)))
ALPHA_LOGIT = (0., math.log(3.))
ALPHA_BYTES = (128, 191)
DC = ((.3, -.4, .7), (-.6, .2, -.1))
DC_BYTES = ((139, 112, 154), (105, 135, 124))
# Sparse entries use the PLY logical channel, SH index, value triple.
SH = (
    ((0, 1, .23), (0, 3, .34), (0, 11, .23),
     (1, 0, -.21), (1, 5, -.23), (1, 8, .14),
     (2, 2, .14), (2, 6, .14), (2, 12, -.34)),
    ((0, 0, -.13), (0, 4, .23), (0, 13, .12),
     (1, 1, .37), (1, 7, .36), (1, 10, -.23),
     (2, 2, -.19), (2, 3, -.36), (2, 14, .36)),
)
# Independently specified quantized values, not derived from writer output.
SH_EXPECTED = (
    ((0, 1, .25), (0, 3, .375), (0, 11, .25),
     (1, 0, -.1875), (1, 5, -.25), (1, 8, .125),
     (2, 2, .125), (2, 6, .125), (2, 12, -.375)),
    ((0, 0, -.125), (0, 4, .25), (0, 13, .125),
     (1, 1, .375), (1, 7, .375), (1, 10, -.25),
     (2, 2, -.1875), (2, 3, -.375), (2, 14, .375)),
)
# Real SH polynomial parity under (x,y,z)->(x,-y,-z), degree1..3.
RDF_FLIP_SH = (-1, -1, 1, -1, 1, 1, -1, 1, -1, 1, -1, -1, 1, -1, 1)

NATIVE_TESTS = (
    "r42_pinned_spz_data_and_aa_metadata",
    "r42_pinned_spz_original_loss_and_directional_sh",
    "r42_pinned_spz_projection_and_basis_control",
    "r42_pinned_spz_version_and_budget_boundary",
)
NATIVE_MARKERS = (
    "R42_NATIVE_DATA count=2 degree=3 aa_metadata=0,1 all_streams=verified",
    "R42_NATIVE_LOSS original_quantization_bounds=verified",
    "R42_NATIVE_SH directions=4 all_channels=verified",
    "R42_NATIVE_BASIS explicit_rdf=verified raw_unchanged=verified",
    "R42_NATIVE_PROJECT views=3 count=2 covariance=verified",
    "R42_NATIVE_BOUNDARY default_v4=rejected count_limit1=rejected",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def bounded_read(path: Path, cap=MAX_BYTES) -> bytes:
    require(path.is_file() and not path.is_symlink(), f"missing or symlink: {path}")
    with path.open("rb") as file:
        data = file.read(cap + 1)
    require(len(data) <= cap, f"size cap: {path}")
    return data


def sha(data):
    return hashlib.sha256(data).hexdigest()


def blob(data):
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()


def verify_sources(source: Path):
    rows = {}
    for name, expected in SOURCE_PINS.items():
        data = bounded_read(source / name, 256 * 1024)
        require(blob(data) == expected, f"source blob mismatch: {name}")
        rows[name] = {"git_blob": expected, "sha256": sha(data), "bytes": len(data)}
    return {"pin": PIN, "verified_blobs": rows, "source_read_only": True}


def f32(x):
    return struct.unpack("<f", struct.pack("<f", x))[0]


def sh_values(entries, channel_major, flip=False):
    values = [0.] * 45
    for channel, k, value in entries:
        index = channel * 15 + k if channel_major else k * 3 + channel
        values[index] = value * (RDF_FLIP_SH[k] if flip else 1)
    return values


def pack_ply(records):
    fields = (
        ["x", "y", "z", "nx", "ny", "nz"]
        + [f"f_dc_{k}" for k in range(3)]
        + [f"f_rest_{k}" for k in range(45)]
        + ["opacity"]
        + [f"scale_{k}" for k in range(3)]
        + [f"rot_{k}" for k in range(4)]
    )
    header = ("ply\nformat binary_little_endian 1.0\nelement vertex 2\n"
              + "".join(f"property float {field}\n" for field in fields)
              + "end_header\n").encode("ascii")
    require(len(fields) == 62 and len(records) == 2, "fixture arity")
    return header + b"".join(struct.pack("<62f", *record) for record in records)


def original_ply():
    return pack_ply([
        [*(value / 4096. for value in POS_UNITS[i]), 0., 0., 0.,
         *DC[i], *sh_values(SH[i], True), ALPHA_LOGIT[i], *LOG_SCALE[i], *Q_WXYZ[i]]
        for i in range(2)
    ])


def round_away(x):
    return math.floor(x + .5) if x >= 0 else math.ceil(x - .5)


def quaternion_oracle(i, flip=False):
    # Mathematical quantization oracle for smallest-three, with source f32
    # rounding but f64 normalization; inputs deliberately avoid half buckets.
    w, x, y, z = map(f32, Q_WXYZ[i])
    q = [x, -y if flip else y, -z if flip else z, w]
    length = math.sqrt(sum(value * value for value in q))
    q = [value / length for value in q]
    omitted = max(range(4), key=lambda j: abs(q[j]))
    require(omitted == (3, 0)[i], "fixture omitted quaternion index")
    if q[omitted] < 0.:
        q = [-value for value in q]
    code = omitted
    dequantized = [0.] * 4
    for j, value in enumerate(q):
        if j == omitted:
            continue
        mag_f = 511. * abs(value) * math.sqrt(2.)
        require(abs(mag_f - (math.floor(mag_f) + .5)) > .01,
                "fixture too close to quaternion quantizer half")
        magnitude = round_away(mag_f)
        require(0 <= magnitude <= 511, "quaternion fixture magnitude")
        code = (code << 10) | (int(value < 0.) << 9) | magnitude
        dequantized[j] = magnitude / (511. * math.sqrt(2.)) * (-1. if value < 0. else 1.)
    dequantized[omitted] = math.sqrt(1. - sum(value * value for value in dequantized))
    x, y, z, w = dequantized
    return code, (w, x, y, z)


def expected_wire(aa=True, flip=False):
    # Independently hard-coded expected quantized streams; never use output as oracle.
    header = struct.pack("<4sIIBBBB", b"NGSP", 3, 2, 3, 12, int(aa), 0)
    signs = (1, -1, -1) if flip else (1, 1, 1)
    pos = b"".join((value * signs[j]).to_bytes(3, "little", signed=True)
                   for row in POS_EXPECTED for j, value in enumerate(row))
    rotations = b"".join(struct.pack("<I", quaternion_oracle(i, flip)[0]) for i in range(2))
    sh = bytes(round_away(value * 128) + 128
               for i in range(2) for value in sh_values(SH_EXPECTED[i], False, flip))
    raw = (header + pos + bytes(ALPHA_BYTES) + bytes(sum(DC_BYTES, ()))
           + bytes(sum(SCALE_BYTES, ())) + rotations + sh)
    require(len(raw) == 146, "expected wire arity")
    return raw


def reference_ply(flip=False):
    signs = (1, -1, -1) if flip else (1, 1, 1)
    records = []
    for i in range(2):
        alpha = ALPHA_BYTES[i] / 255.
        records.append([
            *(value * signs[j] / 4096. for j, value in enumerate(POS_EXPECTED[i])), 0., 0., 0.,
            *((value / 255. - .5) / .15 for value in DC_BYTES[i]),
            *sh_values(SH_EXPECTED[i], True, flip), math.log(alpha / (1. - alpha)),
            *(value / 16. - 10. for value in SCALE_BYTES[i]), *quaternion_oracle(i, flip)[1],
        ])
    return pack_ply(records)


def expected_fixtures():
    return {
        "input.ply": original_ply(),
        "reference-raw.ply": reference_ply(),
        "reference-rdf.ply": reference_ply(True),
    }


def prepare(root: Path):
    root.mkdir(parents=True, exist_ok=False)
    fixtures = root / "fixtures"
    fixtures.mkdir()
    (root / "outputs").mkdir()
    for filename, data in expected_fixtures().items():
        require(len(data) <= MAX_BYTES, "fixture cap")
        (fixtures / filename).write_bytes(data)
    return {"fixture_draft": {name: {"sha256": sha(data), "bytes": len(data)}
                              for name, data in expected_fixtures().items()},
            "writer_executed": False}


def gzip_member(data):
    require(data[:3] == b"\x1f\x8b\x08", "not gzip")
    dec = zlib.decompressobj(wbits=31)
    raw = dec.decompress(data, 147)
    require(dec.eof and not dec.unused_data and not dec.unconsumed_tail,
            "invalid, concatenated, trailing, or oversized gzip member")
    require(len(raw) == 146, "wrong decompressed length")
    crc, size = struct.unpack("<II", data[-8:])
    require(crc == zlib.crc32(raw) and size == 146, "wrong gzip CRC/ISIZE")
    return raw


def verify_wire(observed, expected, mode):
    for label, lo, hi in (
        ("header", 0, 16), ("position", 16, 34), ("alpha", 34, 36),
        ("DC", 36, 42), ("scale", 42, 48), ("rotation", 48, 56), ("SH", 56, 146),
    ):
        require(observed[lo:hi] == expected[lo:hi], f"{mode}: {label} wire mismatch")


def verify_writer(root: Path):
    require(bounded_read(root / "compile.exit", 32).strip() == b"0", "writer compile exit not zero")
    raw_source = bounded_read(root / "source-pins.json", 64 * 1024)
    source = json.loads(raw_source)
    require(source.get("pin") == PIN and source.get("source_read_only") is True,
            "source pin receipt")
    verified = source.get("verified_blobs", {})
    require(set(verified) == set(SOURCE_PINS), "source pin path set")
    for name, expected in SOURCE_PINS.items():
        row = verified[name]
        require(row.get("git_blob") == expected, f"source pin mismatch: {name}")
        require(re.fullmatch(r"[0-9a-f]{64}", row.get("sha256", "")) is not None
                and isinstance(row.get("bytes"), int) and 0 < row["bytes"] <= 256 * 1024,
                f"invalid source pin receipt: {name}")
    for filename, data in expected_fixtures().items():
        require(bounded_read(root / "fixtures" / filename) == data,
                f"fixture mismatch: {filename}")
    outputs = root / "outputs"
    require(sorted(path.name for path in outputs.iterdir()) == sorted(f"{m}.spz" for m in MODES),
            "unexpected output member set")
    require(bounded_read(root / "writer.exit", 32).strip() == b"0", "writer exit not zero")
    log = bounded_read(root / "writer.log", 64 * 1024).decode("utf-8", "strict")
    require(log.count("R42_WRITER_INPUT count=2 degree=3 mapping=verified") == 1,
            "genuine mapping marker absent/duplicated")
    require("R42_WRITER_ERROR" not in log and "[SPZ ERROR]" not in log and "[SPZ: ERROR]" not in log,
            "upstream writer error")
    markers = re.findall(r"^R42_WRITER_OUTPUT mode=([^ ]+) bytes=([0-9]+)$", log, re.MULTILINE)
    require([mode for mode, _ in markers] == list(MODES), "writer output marker set/order")
    results = {}
    raw_wires = {}
    for mode, length in markers:
        data = bounded_read(outputs / f"{mode}.spz")
        require(len(data) == int(length), "writer marker size mismatch")
        results[mode] = {"bytes": len(data), "sha256": sha(data)}
        if mode == "v4-default":
            require(data[:8] == struct.pack("<4sI", b"NGSP", 4),
                    "default writer did not emit version4")
            continue
        raw = gzip_member(data)
        expected = expected_wire(aa=mode != "v3-raw-noaa", flip=mode == "v3-rdf-aa")
        verify_wire(raw, expected, mode)
        raw_wires[mode] = raw
        results[mode].update(wire_bytes=len(raw), wire_sha256=sha(raw),
                             gzip_crc32=f"{zlib.crc32(raw):08x}", all_streams=True)
    a, b = raw_wires["v3-raw-aa"], raw_wires["v3-raw-noaa"]
    require([i for i, (x, y) in enumerate(zip(a, b)) if x != y] == [14],
            "AA-only wire difference not isolated")
    require(raw_wires["v3-raw-aa"] != raw_wires["v3-rdf-aa"],
            "explicit RDF control did not differ")
    return {"writer_mapping": "verified", "pin": PIN, "source_pin_receipt_sha256": sha(raw_source),
            "outputs": results,
            "aa_only_raw_byte": 14, "explicit_rdf_control": "verified",
            "original_fixture_sha256": sha(original_ply()),
            "raw_reference_sha256": sha(reference_ply()),
            "rdf_reference_sha256": sha(reference_ply(True))}


def verify_native(root: Path, expected_tria_source: str):
    result = verify_writer(root)
    require(re.fullmatch(r"[0-9a-f]{40}", expected_tria_source) is not None,
            "exact Tria source pin required")
    for name in ("tria.expected", "tria.before", "tria.after"):
        require(bounded_read(root / name, 128).strip().decode("ascii") == expected_tria_source,
                f"wrong Tria source pin: {name}")
    for name in ("tria.status.before", "tria.status.after"):
        require(bounded_read(root / name, 4096) == b"", f"unclean Tria source: {name}")
    require(bounded_read(root / "source-pins.json", 64 * 1024)
            == bounded_read(root / "source-pins.after.json", 64 * 1024), "upstream pins changed")
    require(bounded_read(root / "native.exit", 32).strip() == b"0", "native exit not zero")
    log = bounded_read(root / "native.log", 512 * 1024).decode("utf-8", "strict")
    require(re.findall(r"^running ([0-9]+) tests?$", log, re.MULTILINE) == ["4"],
            "unexpected native running rows")
    require(re.findall(r"^test (r42_[A-Za-z0-9_]+) \.\.\.", log, re.MULTILINE)
            == list(NATIVE_TESTS), "native exact test inventory/order")
    require(re.findall(r"^test result: ok\. ([0-9]+) passed; ([0-9]+) failed; ([0-9]+) ignored; ([0-9]+) measured; ([0-9]+) filtered out;", log, re.MULTILINE)
            == [("4", "0", "0", "0", "0")], "native exact result")
    markers = re.findall(r"R42_NATIVE_[A-Z_]+ [^\r\n]+", log)
    require(markers == list(NATIVE_MARKERS), "native exact marker inventory/order")
    require("panicked at" not in log, "native panic")
    result.update(native={"tests": list(NATIVE_TESTS), "markers": list(NATIVE_MARKERS),
                          "passed": 4, "failed": 0, "ignored": 0},
                  classification="confirmed_pinned_niantic_spz_v3_writer",
                  tria_source=expected_tria_source,
                  scope="synthetic native data and projection only; no Apple model/code or renderer parity")
    return result


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("check-source", "prepare", "verify-writer", "verify-native"):
        command = commands.add_parser(name)
        command.add_argument("directory", type=Path)
        if name == "verify-native":
            command.add_argument("--expected-tria-source", required=True)
    args = parser.parse_args()
    if args.command == "verify-native":
        result = verify_native(args.directory, args.expected_tria_source)
    else:
        result = {
            "check-source": verify_sources,
            "prepare": prepare,
            "verify-writer": verify_writer,
        }[args.command](args.directory)
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, KeyError, AttributeError, zlib.error) as exc:
        print(f"R42_INCONCLUSIVE {exc}", file=sys.stderr)
        raise SystemExit(1)
