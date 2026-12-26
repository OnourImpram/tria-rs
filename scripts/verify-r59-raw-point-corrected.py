#!/usr/bin/env python3
"""Independent R59 additive raw PointList CPU verification, including legacy coverage.
Usage: verify-r59-raw-point-corrected.py LOG EXIT RAW_DIR RECEIPT
Both the existing CPU raster/legacy queries and the new point-only API are exercised.
"""
import hashlib
import json
import math
import re
import struct
import sys
from pathlib import Path

W, H = 65, 49
BLACK = [0, 0, 0, 255]
RED, GREEN, BLUE = [255, 0, 0, 255], [0, 255, 0, 255], [0, 0, 255, 255]
CYAN, MAGENTA, YELLOW, WHITE = (
    [0, 255, 255, 255], [255, 0, 255, 255], [255, 255, 0, 255], [255] * 4
)


def row(pixel, draw, occurrence, vertex, world, uv, depth, rgba):
    return dict(pixel=pixel, draw=draw, occurrence=occurrence, vertex=vertex,
                world=world, uv=uv, depth=depth, rgba=rgba)


def index(reverse):
    owner = int(reverse)
    return [
        row([24, 18], 0, 1, 0, [-.25, .25, .375],
            [.75, .125] if reverse else [.125, .625], .375,
            MAGENTA if reverse else RED),
        row([40, 30], int(not reverse), 0, 1, [.25, -.25, .25],
            [.625, .25], .25, GREEN),
        row([0, 0], owner, 5, 4, [-1., 1., .25], [0., 1.], .25, WHITE),
        row([32, 24], owner, 8, 7, [0., 0., 0.], [.5, .5], 0., YELLOW),
    ]


def pose(morph, skin):
    return [
        row([24 if morph else 16, 18 if skin else 24], 0, 0, 0,
            [-.25 if morph else -.5, .25 if skin else 0., .25],
            [.375, .625], .25, CYAN)
    ]


def perspective():
    return [
        row([32, 24], 0, 1, 1, [0., 0., -2.], [.25, .625],
            (8. - 2. / 2.) / 7.75, RED),
        row([40, 18], 0, 2, 2, [1., 1., -4.], [.25, .625],
            (8. - 2. / 4.) / 7.75, GREEN),
    ]


EXPECTED = {
    "indexed": index(False),
    "indexed-reversed": index(True),
    "transformed": [
        row([24, 18], 0, 0, 0, [-.25, .25, .375], [.25, .75], .375, BLUE)
    ],
    "rest": pose(False, False),
    "morphed": pose(True, False),
    "skinned": pose(False, True),
    "posed": pose(True, True),
    "perspective": perspective(),
    "perspective-jitter": perspective(),
}


def fnv(raw):
    h = 0xCBF29CE484222325
    for x in raw:
        h = ((h ^ x) * 0x100000001B3) & ((1 << 64) - 1)
    return f"{h:016x}"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify(log, rc, folder):
    assert rc == 0, ("actual native tests must pass the additive and legacy contracts", rc)
    assert len(re.findall(r"test result: ok\. 4 passed; 0 failed; 0 ignored;", log)) == 1
    assert log.count("R59_POINT_LEGACY styled=1 triangle=1 outside=2 invalid_size=6") == 1
    target_rx = re.compile(
        r"R59_POINT_TARGET ([\w-]+) (\d+) (\d+) expected_draw=(\d+) expected_occurrence=(\d+) expected_vertex=(\d+)"
        r" expected_world=Vec3 \{ x: ([^,]+), y: ([^,]+), z: ([^}]+) \}"
        r" expected_uv=(\[[^\]]+\]) actual_depth=([0-9a-f]{8}) actual_rgba=(\[[^\]]+\])"
    )
    summary_rx = re.compile(
        r"R59_POINT_BASELINE ([\w-]+) covered=(\d+) direct_none=(\d+) prepared_none=(\d+) "
        r"workers_equal=true rgba=([0-9a-f]{16}) depth=([0-9a-f]{16})"
    )
    target = {}
    summaries = {}
    for match in target_rx.finditer(log):
        name, x, y, draw, occ, vertex, wx, wy, wz, uv, depth, rgba = match.groups()
        key = (name, int(x), int(y))
        assert key not in target
        target[key] = (int(draw), int(occ), int(vertex), [float(wx), float(wy), float(wz)],
                       json.loads(uv), depth, json.loads(rgba))
    for match in summary_rx.finditer(log):
        name, covered, direct, prepared, rgba, depth = match.groups()
        assert name not in summaries
        summaries[name] = (int(covered), int(direct), int(prepared), rgba, depth)
    assert log.count("R59_POINT_TARGET ") == len(target) == sum(map(len, EXPECTED.values())) == 17
    assert log.count("R59_POINT_BASELINE ") == len(summaries) == len(EXPECTED) == 9
    assert set(summaries) == set(EXPECTED)
    assert {p.name for p in folder.iterdir()} == {
        name + suffix for name in EXPECTED for suffix in (".rgba", ".depth-f32le")
    }, "missing or extraneous raw artifact"
    rows = {}
    for name, wanted in EXPECTED.items():
        rgba = (folder / (name + ".rgba")).read_bytes()
        depths = (folder / (name + ".depth-f32le")).read_bytes()
        assert len(rgba) == len(depths) == W * H * 4
        assert summaries[name] == (len(wanted), W*H, W*H, fnv(rgba), fnv(depths))
        lookup = {tuple(e["pixel"]): e for e in wanted}
        depths_f32 = struct.unpack("<" + "f"*(W*H), depths)
        actual_rows = []
        for y in range(H):
            for x in range(W):
                off = y * W + x
                e = lookup.get((x,y))
                actual_rgba = list(rgba[off*4:off*4+4])
                actual_depth = depths_f32[off]
                if e is None:
                    assert actual_rgba == BLACK and actual_depth == 1.0, (name,x,y)
                    continue
                assert actual_rgba == e["rgba"]
                assert math.isfinite(actual_depth) and abs(actual_depth-e["depth"]) <= 2.0e-7
                if not name.startswith("perspective"):
                    assert depths[off*4:off*4+4] == struct.pack("<f", e["depth"])
                logged = target.pop((name,x,y))
                assert logged == (
                    e["draw"], e["occurrence"], e["vertex"], e["world"], e["uv"],
                    f"{struct.unpack_from('<I', depths, off*4)[0]:08x}", e["rgba"]
                ), (name, x, y, logged, e)
                actual_rows.append(dict(expected_pick_metadata=e, actual_rgba=actual_rgba,
                                        actual_depth=actual_depth))
        rows[name] = dict(covered=len(wanted), direct_none=W*H, prepared_none=W*H,
                          rgba_sha256=sha(rgba), depth_f32le_sha256=sha(depths),
                          actual_rows=actual_rows)
    assert not target
    query_rx = re.compile(
        r"R59_POINT_QUERY ([\w-]+) (\d+) (\d+) draw=(\d+) occurrence=(\d+) vertex=(\d+)"
        r" world=Vec3 \{ x: ([^,]+), y: ([^,]+), z: ([^}]+) \}"
        r" uv=(\[[^\]]+\]) depth=([0-9a-f]{8})"
    )
    actual_queries = {}
    for match in query_rx.finditer(log):
        name, x, y, draw, occ, vertex, wx, wy, wz, uv, depth = match.groups()
        key = (name, int(x), int(y))
        assert key not in actual_queries, ("duplicate actual query", key)
        actual_queries[key] = (int(draw), int(occ), int(vertex),
                               [float(wx), float(wy), float(wz)], json.loads(uv), depth)
    assert log.count("R59_POINT_QUERY ") == len(actual_queries) == 17
    additive_rx = re.compile(
        r"R59_POINT_ADDITIVE ([\w-]+) exact_hits=(\d+) exact_misses=(\d+) outside=(\d+) invalid_size=(\d+)"
    )
    additives = {}
    for name, hits, misses, outside, invalid in additive_rx.findall(log):
        assert name not in additives
        additives[name] = tuple(map(int, (hits, misses, outside, invalid)))
    assert log.count("R59_POINT_ADDITIVE ") == len(additives) == len(EXPECTED)
    assert set(additives) == set(EXPECTED)
    assert log.count("R59_POINT_SCOPE occluded_geometry=1 styled_excluded=1 line_excluded=1 transparent_geometry=1 original_uv=1 invalid_camera=1") == 1
    for name, wanted in EXPECTED.items():
        assert additives[name] == (len(wanted), W*H-len(wanted), 2, 3)
        depths = (folder/(name+".depth-f32le")).read_bytes()
        actual = []
        for e in wanted:
            x,y = e["pixel"]
            query = actual_queries.pop((name,x,y))
            expected_query = (e["draw"],e["occurrence"],e["vertex"],e["world"],e["uv"],
                              f"{struct.unpack_from('<I',depths,4*(y*W+x))[0]:08x}")
            assert query == expected_query, (name,x,y,query,expected_query)
            draw, occurrence, vertex, world, uv, depth_bits = query
            actual.append(dict(pixel=[x,y],draw=draw,occurrence=occurrence,vertex=vertex,
                               world=world,uv=uv,depth_bits=depth_bits))
        rows[name]["actual_new_point_queries"] = actual
        rows[name]["new_misses"] = W*H-len(wanted)
    assert not actual_queries
    for suffix in (".rgba", ".depth-f32le"):
        assert (folder/("perspective"+suffix)).read_bytes() == (
            folder/("perspective-jitter"+suffix)
        ).read_bytes()
    return dict(
        classification="confirmed_additive_raw_point_pixel_picking",
        native_cpu_only=True, actual_exit=rc, tests_passed=4,
        cases=len(rows), visible_raw_points=17, checked_pixels=9*W*H,
        old_direct_none=9*W*H, old_prepared_none=9*W*H, worker_parity=True,
        perspective_jitter_equal=True, rows=rows,
        new_hits=17,new_misses=9*W*H-17,new_outside=18,new_invalid_size=27,
        scope_controls=6,
        metadata_scope="Legacy labels are authored expectations; separate R59_POINT_QUERY rows contain actual new returned metadata.",
    )


def main():
    assert len(sys.argv) == 5
    log, exit_path, raw, receipt = map(Path, sys.argv[1:])
    result = verify(log.read_text(), int(exit_path.read_text().strip()), raw)
    result["log_sha256"] = sha(log.read_bytes())
    receipt.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(json.dumps({k: v for k, v in result.items() if k != "rows"}, sort_keys=True))


if __name__ == "__main__":
    main()
