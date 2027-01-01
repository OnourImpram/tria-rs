#!/usr/bin/env python3
"""R111 frozen literal wire/actual OLD/NEW observer; never runs a product command."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import re
import struct
import zlib

CORPUS = "crates/tria/tests/r111-tga32-alpha.tsv"
FIXTURE = "packages/tria-web/test/r111-tga32-alpha.test.mjs"
H = "adeb861a3159598615a58c6193c5ddef0146a470f52dae74749de87bd9e4ce26"
W = "4bf3f3fd178a868fe30db20c3fdce9720001d468a4e2904abeab856ea9788db4"
NATIVE = (
    "r111_tga32_declared_alpha_and_legacy_decode",
    "r111_tga32_declared_alpha_and_legacy_owned_model",
    "r111_tga32_malformed_and_budget_controls",
    "r111_tga32_no_attribute_decode_is_opaque",
    "r111_tga32_no_attribute_owned_model_is_opaque",
)
WEB = (
    "R111 TGA32 base entry remains model-free",
    "R111 TGA32 declared alpha and legacy model controls",
    "R111 TGA32 absent attribute bits require opaque sidecar pixels",
    "R111 TGA32 malformed model imports remain atomic",
)
TRANSFORMS = (
    (b'"../src/index.ts"', b'"@tria-rs/web"'),
    (b'"../src/gpu.ts"', b'"@tria-rs/web/gpu"'),
    (b'"../wasm/tria_wasm_bg.wasm"', b'"./node_modules/@tria-rs/web/wasm/tria_wasm_bg.wasm"'),
    (b'"../wasm/tria_wasm_gpu_bg.wasm"', b'"./node_modules/@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"'),
    (b'"../../../crates/tria/tests/r111-tga32-alpha.tsv"', b'"./r111-tga32-alpha.tsv"'),
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def exact_hex(text):
    data = bytes.fromhex(text)
    assert data.hex() == text
    return data


def unique_json(text):
    def pairs(items):
        out = {}
        for key, value in items:
            assert key not in out
            out[key] = value
        return out
    return json.loads(text, object_pairs_hook=pairs)


def transform(source):
    assert sha(source) == W
    installed = source
    for before, after in TRANSFORMS:
        assert installed.count(before) == 1 and installed.count(after) == 0
        installed = installed.replace(before, after, 1)
    inverse = installed
    for before, after in reversed(TRANSFORMS):
        assert inverse.count(after) == 1 and inverse.count(before) == 0
        inverse = inverse.replace(after, before, 1)
    assert inverse == source
    return installed


def positive_oracle(row):
    b = exact_hex(row["wire"])
    assert struct.unpack_from("<HH", b, 12) == (4, 2)
    assert b[0] == 0 and b[17] & 0xc0 == 0
    size = b[16] // 8
    payload = b[18:]
    palette = None
    if b[2] == 1:
        assert b[1] == 1 and b[3:8] == bytes([17, 0, 4, 0, 24])
        palette = payload[:12]
        payload = payload[12:]
    else:
        assert b[1] == 0 and b[3:8] == bytes(5)
    records = []
    if b[2] < 9:
        assert len(payload) == 8 * size
        records = [payload[i:i+size] for i in range(0, len(payload), size)]
    else:
        p = 0
        literal = repeat = False
        while len(records) < 8:
            packet = payload[p]
            p += 1
            n = (packet & 127) + 1
            assert n <= 8 - len(records) and n <= 4 - len(records) % 4
            if packet & 128:
                repeat = True
                records.extend([payload[p:p+size]] * n)
                p += size
            else:
                literal = True
                records.extend(payload[i:i+size] for i in range(p, p+n*size, size))
                p += n * size
        assert p == len(payload) and literal and repeat
    assert len(records) == 8 and all(len(r) == size for r in records)
    old, desired = [None] * 8, [None] * 8
    for i, record in enumerate(records):
        y, x = divmod(i, 4)
        at = (y if b[17] & 32 else 1-y) * 4 + (3-x if b[17] & 16 else x)
        if b[2] in (2, 10) and size == 4:
            blue, green, red, alpha = record
            assert b[17] & 15 in (0, 8)
            px = (red, green, blue, alpha)
            corrected = (red, green, blue, alpha if b[17] & 15 == 8 else 255)
        elif b[2] in (2, 10) and size == 3:
            blue, green, red = record
            px = corrected = (red, green, blue, 255)
        elif b[2] in (2, 10) and size == 2:
            assert b[17] & 15 == 0
            word, = struct.unpack("<H", record)
            px = corrected = tuple(round(((word >> shift) & 31) * 255 / 31) for shift in (10, 5, 0)) + (255,)
        elif palette is not None:
            j = (record[0] - 17) * 3
            blue, green, red = palette[j:j+3]
            px = corrected = (red, green, blue, 255)
        else:
            assert b[2] == 3 and size == 1
            px = corrected = (record[0],) * 3 + (255,)
        old[at], desired[at] = px, corrected
    pack = lambda pixels: bytes(v for px in pixels for v in px).hex()
    assert (pack(old), pack(desired)) == (row["old_rgba"], row["new_rgba"])
    assert (old != desired) == (row["group"] == "target")
    if row["group"] == "target":
        assert {p[-1] for p in old} == {0, 1, 127, 255} and all(p[-1] == 255 for p in desired)
    return b


def fixtures(repo):
    raw = (repo / CORPUS).read_bytes()
    assert sha(raw) == H
    rows = list(csv.DictReader(raw.decode().splitlines(), delimiter="\t"))
    assert len(rows) == 28 and len({row["case"] for row in rows}) == 28
    assert Counter(row["group"] for row in rows) == {"target": 8, "healthy": 12, "deny": 8}
    assert Counter(row["group"] for row in rows if row["web"] == "1") == {"target": 8, "healthy": 12, "deny": 5}
    by_name = {row["case"]: row for row in rows}
    for row in rows:
        b = exact_hex(row["wire"])
        assert int(row["byte_cap"]) <= len(b)
        if row["group"] != "deny":
            positive_oracle(row)
            assert row["direct"] == row["detected"] == "-"
            assert (int(row["byte_cap"]), int(row["dim_cap"]), int(row["pixel_cap"])) == (len(b), 4, 8)
        else:
            assert row["old_rgba"] == row["new_rgba"] == "-"
            assert row["direct"].startswith(("D:", "L:")) and row["detected"].startswith(("D:", "L:"))
        if row["group"] == "target":
            peer = by_name[row["case"].replace("attr0-", "attr8-", 1)]
            p = exact_hex(peer["wire"])
            assert b[:17] == p[:17] and b[17] ^ p[17] == 8 and b[18:] == p[18:]
            assert row["old_rgba"] == peer["old_rgba"] == peer["new_rgba"]
    return rows


def png_rgba(b):
    assert b[:8] == b"\x89PNG\r\n\x1a\n"
    p = 8
    idat = []
    header = None
    while p < len(b):
        n = struct.unpack_from(">I", b, p)[0]
        tag, data = b[p+4:p+8], b[p+8:p+8+n]
        assert zlib.crc32(tag + data) == struct.unpack_from(">I", b, p+8+n)[0]
        p += 12+n
        if tag == b"IHDR":
            header = struct.unpack(">IIBBBBB", data)
        if tag == b"IDAT":
            idat.append(data)
        if tag == b"IEND":
            break
    assert p == len(b) and header
    w, h, depth, color, cm, fm, im = header
    assert (w, h) == (4, 2) and depth == 8 and color in (2, 6) and cm == fm == im == 0
    q = 3 if color == 2 else 4
    size = w*q
    raw = zlib.decompress(b"".join(idat))
    assert len(raw) == h*(size+1)
    prev = [0]*size
    result = []
    def paeth(a, b, c):
        p = a+b-c
        da, db, dc = abs(p-a), abs(p-b), abs(p-c)
        return a if da <= db and da <= dc else b if db <= dc else c
    for y in range(h):
        f = raw[y*(size+1)]
        line = list(raw[y*(size+1)+1:(y+1)*(size+1)])
        assert 0 <= f <= 4
        for i in range(size):
            a, b, c = line[i-q] if i >= q else 0, prev[i], prev[i-q] if i >= q else 0
            line[i] = (line[i] + (0, a, b, (a+b)//2, paeth(a,b,c))[f]) & 255
        for i in range(0, size, q):
            result.extend(line[i:i+q] + ([255] if q == 3 else []))
        prev = line
    return bytes(result)


def glb_pixels(data):
    assert data[:4] == b"glTF" and struct.unpack_from("<II", data, 4) == (2, len(data))
    n, kind = struct.unpack_from("<I4s", data, 12)
    assert kind == b"JSON"
    doc = json.loads(data[20:20+n])
    size, kind = struct.unpack_from("<I4s", data, 20+n)
    start = 28+n
    assert kind == b"BIN\0" and start+size == len(data)
    assert len(doc["materials"]) == 1
    slot = doc["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    image = doc["images"][doc["textures"][slot]["source"]]
    assert image["mimeType"] == "image/png"
    view = doc["bufferViews"][image["bufferView"]]
    assert view["buffer"] == 0
    off = view.get("byteOffset", 0)
    return png_rgba(data[start+off:start+off+view["byteLength"]]).hex()


def native_records(stdout):
    out = []
    literal = []
    for line in stdout.splitlines():
        if "R111_TGA_NATIVE " not in line:
            continue
        prefix, row = line.split("R111_TGA_NATIVE ", 1)
        assert not prefix or re.fullmatch(r"test [A-Za-z0-9_:]+ \.\.\. ", prefix)
        d = {}
        for item in row.split():
            k, v = item.split("=", 1)
            assert k not in d
            d[k] = v
        literal.append(row)
        out.append(d)
    assert len(out) == 48 and len({(r["route"], r["case"]) for r in out}) == 48
    return out, literal


def native(rows, stdout, stderr, rc, old):
    assert rc == (101 if old else 0)
    actual = re.findall(r"(?m)^test ([A-Za-z0-9_]+) \.\.\. ", stdout)
    assert actual == list(NATIVE), actual
    failed = set(NATIVE[3:]) if old else set()
    assert re.findall(r"(?m)^test result: (.*)$", stdout) and len(re.findall(r"(?m)^test result: (.*)$", stdout)) == 1
    assert stdout.count(f"test result: {'FAILED' if old else 'ok'}. {5-len(failed)} passed; {len(failed)} failed; 0 ignored; 0 measured; 0 filtered out;") == 1
    for name in NATIVE:
        assert len(re.findall(r"(?m)^\s+"+name+r"$", stdout)) == int(name in failed)
    combined = stdout + "\n" + stderr
    assert len(re.findall(r"(?m)^thread .* panicked at ", combined)) == len(failed)
    assert not re.search(r"(?m)^error(?:\[[^\]]+\])?: (?!test failed)", stderr)
    for route in ("decode", "model"):
        assert combined.count("R111_TGA32_OPAQUE_REQUIRED " + route) == int(old)
        assert stdout.count(f"R111_TGA_TERMINAL route={route} missing={8 if old else 0} total=8") == 1
    out, literal = native_records(stdout)
    keyed = {(r["route"], r["case"]): r for r in out}
    hashes = {}
    for c in rows:
        previous = old and c["group"] == "target"
        rgba = c["old_rgba"] if previous else c["new_rgba"]
        common = dict(case=c["case"], group=c["group"], old=str(previous).lower(), wire=c["wire"], rgba=rgba)
        expect = dict(route="decode", **common, direct="-" if c["group"] != "deny" else c["direct"].encode().hex(), detected="-" if c["group"] != "deny" else c["detected"].encode().hex())
        assert keyed.pop(("decode", c["case"])) == expect
        if c["group"] != "deny":
            got = keyed.pop(("model", c["case"]))
            glb = exact_hex(got.pop("glb"))
            assert glb_pixels(glb) == rgba
            assert got == dict(route="model", **common, owned="true", glb_exact="true", roundtrip_exact="true")
            hashes[c["case"]] = sha(glb)
    assert not keyed
    return {"tests": 5, "passed": 3 if old else 5, "failed": len(failed), "markers": 48, "divergences": 16 if old else 0, "markerSha256": sha("\n".join(literal).encode()), "glbSha256": hashes}


def web(rows, stdout, stderr, rc, old):
    assert rc == (1 if old else 0) and stderr == ""
    statuses = re.findall(r"(?m)^(ok|not ok) (\d+) - (.+)$", stdout)
    assert statuses == [("not ok" if old and i == 3 else "ok", str(i), title) for i, title in enumerate(WEB, 1)]
    assert re.findall(r"(?m)^1\.\.(\d+)$", stdout) == ["4"]
    for k, v in dict(tests=4, suites=0, **{"pass": 3 if old else 4, "fail": int(old), "cancelled": 0, "skipped": 0, "todo": 0}).items():
        assert re.findall(rf"(?m)^# {k} (\d+)$", stdout) == [str(v)]
    assert stdout.count("R111_TGA32_OPAQUE_WEB_REQUIRED") == int(old)
    if old:
        assert re.findall(r"(?m)^  expected: (.+)$", stdout) == ["0"]
        assert re.findall(r"(?m)^  actual: (.+)$", stdout) == ["8"]
    literal = []
    for line in stdout.splitlines():
        if "R111_TGA_WEB " in line:
            assert line.startswith("# R111_TGA_WEB ")
            literal.append(line[len("# R111_TGA_WEB "):])
    out = [unique_json(line) for line in literal]
    keyed = {d["case"]: d for d in out}
    assert len(out) == len(keyed) == 26
    base = next(r for r in rows if r["case"] == "rgb24-rle-ul")
    assert keyed.pop("base") == dict(case="base", group="base", old=False, modelFree=True, owned=True, rgba=base["new_rgba"])
    digest = lambda s: isinstance(s, str) and re.fullmatch(r"[0-9a-f]{64}", s) is not None
    for c in rows:
        if c["web"] != "1":
            continue
        got = keyed.pop(c["case"])
        previous = old and c["group"] == "target"
        common = dict(case=c["case"], group=c["group"], old=previous, wire=c["wire"], owned=True)
        if c["group"] == "deny":
            before, after = got.pop("before"), got.pop("after")
            assert before == after and digest(before)
            assert got == dict(**common, error="asset: decoding failed: " + c["detected"][2:], recovered=True, atomic=True)
        else:
            assert digest(got.pop("frameSha256")) and digest(got.pop("glbSha256"))
            n = got.pop("glbBytes")
            assert type(n) is int and n > 20
            assert got == dict(**common, rgba=c["old_rgba"] if previous else c["new_rgba"], referenceExact=True)
    assert not keyed
    return {"tests": 4, "passed": 3 if old else 4, "failed": int(old), "markers": 26, "divergences": 8 if old else 0, "markerSha256": sha("\n".join(literal).encode())}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--repo", type=Path, required=True)
    p.add_argument("--route", choices=("native", "web"), required=True)
    p.add_argument("--expect", choices=("old", "new"), required=True)
    p.add_argument("--stdout", type=Path, required=True)
    p.add_argument("--stderr", type=Path, required=True)
    p.add_argument("--exit", type=Path, required=True)
    p.add_argument("--receipt", type=Path, required=True)
    p.add_argument("--installed", type=Path)
    args = p.parse_args()
    rows = fixtures(args.repo)
    if args.route == "web":
        source = (args.repo / FIXTURE).read_bytes()
        transformed = transform(source)
        if args.installed:
            assert args.installed.read_bytes() == transformed
    a, b, rc = args.stdout.read_bytes(), args.stderr.read_bytes(), args.exit.read_bytes()
    assert re.fullmatch(rb"\d+\n", rc)
    result = (native if args.route == "native" else web)(rows, a.decode(), b.decode(), int(rc), args.expect == "old")
    result.update(expect=args.expect, route=args.route, exit=int(rc), stdoutBytes=len(a), stdoutSha256=sha(a), stderrBytes=len(b), stderrSha256=sha(b), corpusSha256=H)
    if args.route == "web":
        result.update(sourceFixtureSha256=W, installedFixtureSha256=sha(transformed) if args.installed else None)
    args.receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
