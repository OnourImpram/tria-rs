#!/usr/bin/env python3
"""R60 old raw-line/point world-radius capability baseline, actual CPU only."""
import hashlib
import json
import re
import struct
import sys
from pathlib import Path

assert len(sys.argv) == 5, "LOG EXIT RAW_DIR RECEIPT"
log_path, exit_path, raw_dir, out_path = map(Path, sys.argv[1:])
log_raw = log_path.read_bytes()
log = log_raw.decode()
assert int(exit_path.read_text().strip()) == 0
assert len(re.findall(r"test result: ok\. 2 passed; 0 failed; 0 ignored;", log)) == 1
assert log.count("R60_RAW_RAY_TRIANGLE draw=2 distance=0.625 old_direct=1 old_prepared=1") == 1
assert log.count("R60_RAW_RAY_LEGACY ") == 1
marker = re.search(
    r"R60_RAW_RAY_LEGACY line_pixels=33 point_pixels=1 direct_none=3 prepared_none=3 "
    r"old_pixel_none=4 raw_point_pixel_hit=1 raw_point_pixel_line_none=1 workers_equal=true "
    r"rgba=([0-9a-f]{16}) depth=([0-9a-f]{16})",
    log,
)
assert marker
assert {p.name for p in raw_dir.iterdir()} == {
    "raw-radius-gap.rgba", "raw-radius-gap.depth-f32le"
}
rgba = (raw_dir / "raw-radius-gap.rgba").read_bytes()
depth = (raw_dir / "raw-radius-gap.depth-f32le").read_bytes()
assert len(rgba) == len(depth) == 64*64*4
black, red, green = bytes([0,0,0,255]), bytes([255,0,0,255]), bytes([0,255,0,255])
expected_rgba, expected_depth = bytearray(), bytearray()
for y in range(64):
    for x in range(64):
        if y == 28 and 16 <= x <= 48:
            c,z=red,0.375
        elif (x,y)==(36,32):
            c,z=green,0.25
        else:
            c,z=black,1.0
        expected_rgba.extend(c)
        expected_depth.extend(struct.pack("<f",z))
assert rgba==expected_rgba and depth==expected_depth

def fnv(raw):
    h=0xcbf29ce484222325
    for b in raw:
        h=((h^b)*0x100000001b3)&((1<<64)-1)
    return f"{h:016x}"

assert marker.groups()==(fnv(rgba),fnv(depth))
sha=lambda p:hashlib.sha256(p).hexdigest()
result=dict(
    classification="confirmed_documented_native_world_raw_topology_selection_gap",
    actual_exit=0, actual_tests=2, cpu_only=True, checked_pixels=4096,
    visible_raw_line_pixels=33, visible_raw_point_pixels=1, old_world_direct_none=3,
    old_world_prepared_none=3, old_triangle_direct_prepared=1,
    r59_raw_point_pixel_hit=1, r59_raw_point_pixel_line_none=1, workers_equal=True,
    rgba_sha256=sha(rgba),depth_f32le_sha256=sha(depth),actual_log_sha256=sha(log_raw),
)
out_path.write_text(json.dumps(result,sort_keys=True,indent=2)+"\n")
print(json.dumps(result,sort_keys=True))
