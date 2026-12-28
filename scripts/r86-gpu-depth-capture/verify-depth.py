#!/usr/bin/env python3
"""Strict independent R86 depth chart/full-buffer evidence gate. No GPU execution."""
import argparse
import hashlib
import json
from pathlib import Path
import struct

CHARTS = (
    ("clear-empty", 64, 64, 0, 0),
    ("near-red", 64, 64, 1, 1),
    ("far-then-near", 64, 64, 2, 2),
    ("near-then-far", 64, 64, 2, 2),
    ("equal-red-first", 64, 64, 2, 1),
    ("equal-green-first", 64, 64, 2, 1),
    ("at-near", 64, 64, 1, 1),
    ("at-far", 64, 64, 1, 1),
    ("hidden-near", 64, 64, 1, 1),
    ("reflected", 64, 64, 1, 1),
    ("perspective", 64, 64, 1, 1),
    ("odd-wide", 65, 33, 1, 1),
    ("odd-small", 17, 9, 1, 1),
)
DENIALS = (
    ("nonopaque-clear", "UnsupportedFrame"), ("bloom", "UnsupportedFrame"),
    ("jitter", "UnsupportedFrame"), ("hidden-selected", "UnsupportedFrame"),
    ("caster", "UnsupportedFrame"), ("blend", "UnsupportedFrame"),
    ("mask", "UnsupportedFrame"), ("transmission", "UnsupportedFrame"),
    ("lit", "UnsupportedFrame"), ("texture", "UnsupportedFrame"),
    ("authored-custom", "UnsupportedFrame"), ("skin", "UnsupportedFrame"),
    ("morph", "UnsupportedFrame"), ("line", "UnsupportedFrame"),
    ("point", "UnsupportedFrame"), ("invalid-clear", "Frame"),
    ("wrong-format", "InvalidTarget"), ("missing-render-usage", "InvalidTarget"),
    ("consumed-backend", "Backend"),
)
DENIAL_ROWS = [("full1", *r) for r in DENIALS] + [
    ("full4", "full4", "UnsupportedSamples"),
    ("tier1", "tier1", "UnsupportedTier"),
]
BLACK = bytes((0, 0, 0, 255))
RED = bytes((255, 0, 0, 255))
GREEN = bytes((0, 255, 0, 255))
BLUE = bytes((0, 0, 255, 255))
SENTINEL = bytes((17, 83, 149, 211)) * (64 * 64)


def reference(name, w, h):
    # Independent palette and half-open screen masks. Depth is normalized
    # clip-depth, not an eye coordinate or linearized distance.
    # Tuple order means later literal overlays win. Equal-depth cases have
    # the first actual submitted instance's color, not an overlay.
    overlays = {
        "clear-empty": [],
        "near-red": [(8, 8, 56, 56, RED, 0.125)],
        "far-then-near": [(4, 4, 60, 60, GREEN, 0.75), (16, 16, 48, 48, RED, 0.25)],
        "near-then-far": [(4, 4, 60, 60, GREEN, 0.75), (16, 16, 48, 48, RED, 0.25)],
        "equal-red-first": [(16, 16, 48, 48, RED, 0.5)],
        "equal-green-first": [(16, 16, 48, 48, GREEN, 0.5)],
        "at-near": [(16, 16, 48, 48, BLUE, 0.0)],
        "at-far": [],
        "hidden-near": [(4, 4, 60, 60, GREEN, 0.75)],
        "reflected": [(16, 16, 48, 48, BLUE, 0.25)],
        "perspective": [(16, 16, 48, 48, BLUE, 0.75)],
        "odd-wide": [(16, 8, 49, 25, GREEN, 0.5)],
        "odd-small": [(4, 2, 13, 7, BLUE, 0.125)],
    }[name]
    rgba = bytearray(BLACK * (w * h))
    depth = bytearray(struct.pack("<f", 1.0) * (w * h))
    for left, top, right, bottom, color, d in overlays:
        assert 0 <= left < right <= w and 0 <= top < bottom <= h
        for y in range(top, bottom):
            at = (y * w + left) * 4
            end = (y * w + right) * 4
            rgba[at:end] = color * (right - left)
            depth[at:end] = struct.pack("<f", d) * (right - left)
    return bytes(rgba), bytes(depth)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def rows(log, prefix):
    return [line[line.index(prefix):].strip() for line in log.splitlines() if prefix in line]


def check_compile(path):
    # Cargo old compile must fail solely on the two missing public imports
    # and missing method, never on a support/fixture defect.
    messages = []
    finished = []
    for line in path.read_text(encoding="utf-8").splitlines():
        row = json.loads(line)
        if row.get("reason") == "compiler-message" and row["message"]["level"] == "error":
            msg = row["message"]
            code = msg.get("code")
            assert code and code["code"] in ("E0432", "E0599"), msg
            assert row["target"]["name"] == "r86_gpu_depth_capture_desired", row["target"]
            primary = [s for s in msg["spans"] if s["is_primary"]]
            assert primary and all(
                s["file_name"].endswith("/tests/r86_gpu_depth_capture_desired.rs")
                or s["file_name"] == "tests/r86_gpu_depth_capture_desired.rs"
                for s in primary
            ), primary
            message = msg["message"]
            if code["code"] == "E0432":
                assert "GpuDepthCapture" in message and "GpuDepthCaptureError" in message, message
            else:
                assert "render_with_depth_capture" in message and "no method named" in message, message
            messages.append({"code": code["code"], "message": message, "primary": primary})
        if row.get("reason") == "build-finished":
            finished.append(row["success"])
    assert [m["code"] for m in messages] == ["E0432", "E0599"], messages
    assert finished == [False], finished
    return messages


def verify(args):
    desired = args.lane == "desired"
    want_flag = str(desired).lower()
    runtime = args.runtime_log.read_text(encoding="utf-8")
    graph = args.graph_log.read_text(encoding="utf-8")
    assert args.runtime_exit == (0 if desired else 101)
    assert args.graph_exit == 0
    if desired:
        assert args.compile_log is None and args.compile_exit is None
        assert "test result: ok. 1 passed; 0 failed;" in runtime
        diagnostics = []
    else:
        assert args.compile_log is not None and args.compile_exit == 101
        diagnostics = check_compile(args.compile_log)
        marker = "R86 actual old has no public sampled opaque depth capture route; ordinary controls completed"
        assert runtime.count(marker) == 1
        assert "test result: FAILED. 0 passed; 1 failed;" in runtime
    assert "test result: ok. 1 passed; 0 failed;" in graph

    chart_rows = [
        f"R86_CHART name={name} w={w} h={h} instances={instances} draws={draws} ordinary_exact=true actual_sampled={want_flag}"
        for name, w, h, instances, draws in CHARTS
    ]
    assert rows(runtime, "R86_CHART ") == chart_rows
    denial_rows = [
        f"R86_DENIAL mode={mode} name={name} expected={error} observed={error if desired else 'not-called'} unchanged=true"
        for mode, name, error in DENIAL_ROWS
    ]
    assert rows(runtime, "R86_DENIAL ") == denial_rows
    assert rows(runtime, "R86_BACKEND ") == ["R86_BACKEND real_callback=true consumed_once=true"]
    assert rows(runtime, "R86_ORDINARY_CONTROL ") == [
        "R86_ORDINARY_CONTROL mode=full4 exact=true",
        "R86_ORDINARY_CONTROL mode=tier1 exact=true",
    ]
    terminal = f"R86_TERMINAL desired={want_flag} charts=13 actual_capture_charts={13 if desired else 0} typed_denials={21 if desired else 0} ordinary_controls=2 reference_only_old={str(not desired).lower()}"
    assert rows(runtime, "R86_TERMINAL ") == [terminal]
    if desired:
        assert rows(runtime, "R86_RECOVERY ") == ["R86_RECOVERY captured=true exact=true"]
        assert rows(runtime, "R86_OWNERSHIP ") == [
            "R86_OWNERSHIP retained_handle=true cloned_view_after_owner_drop=true after_clear_resize=true samples=4"
        ]
    else:
        assert not rows(runtime, "R86_RECOVERY ") and not rows(runtime, "R86_OWNERSHIP ")
    adapters = rows(runtime, "R86_ADAPTER ")
    assert len(adapters) == 3
    infos = []
    for line, (mode, samples) in zip(adapters, [("full1", 1), ("full4", 4), ("tier1", 1)], strict=True):
        prefix = f"R86_ADAPTER mode={mode} samples={samples} info="
        assert line.startswith(prefix), line
        info = line[len(prefix):]
        assert "llvmpipe" in info.lower() and "device_type: Cpu" in info and "backend: Vulkan" in info
        infos.append(info)
    assert infos[0] == infos[1] == infos[2]
    graph_prefix = "R86_ORDINARY_GRAPH actual_format=Depth32Float actual_usage_bits=16 actual_samples=1 consumers=false source_selects_discard=true adapter="
    graph_rows = rows(graph, "R86_ORDINARY_GRAPH ")
    assert graph_rows == [graph_prefix + infos[0]], graph_rows
    # Explicit chronology, including genuine fault and recovery before next
    # backend mode, not merely presence of an unordered set.
    markers = [line[line.index("R86_"):].strip() for line in runtime.splitlines()
               if any(f"R86_{x} " in line for x in (
                   "ADAPTER", "CHART", "DENIAL", "BACKEND", "RECOVERY", "OWNERSHIP",
                   "ORDINARY_CONTROL", "TERMINAL"))]
    sequence = [adapters[0], *chart_rows, *denial_rows[:18],
                "R86_BACKEND real_callback=true consumed_once=true", denial_rows[18]]
    if desired:
        sequence += rows(runtime, "R86_RECOVERY ") + rows(runtime, "R86_OWNERSHIP ")
    sequence += [
        adapters[1], "R86_ORDINARY_CONTROL mode=full4 exact=true", denial_rows[19],
        adapters[2], "R86_ORDINARY_CONTROL mode=tier1 exact=true", denial_rows[20], terminal,
    ]
    assert markers == sequence, markers

    expected = {}
    new_keys = set()
    def file(mode, name, role, ext, data, new=False):
        key = f"{mode}/{name}-{role}.{ext}"
        assert key not in expected
        expected[key] = data
        if new:
            new_keys.add(key)
    by_name = {}
    for name, w, h, _, _ in CHARTS:
        rgba, depth = reference(name, w, h)
        by_name[name] = (rgba, depth)
        for role in ("ordinary", "reference-color"):
            file("full1", name, role, "rgba", rgba)
        file("full1", name, "reference-depth", "f32le", depth)
        if desired:
            for role in ("capture-color", "repeat-color"):
                file("full1", name, role, "rgba", rgba, new=True)
            for role in ("capture-depth", "repeat-depth"):
                file("full1", name, role, "f32le", depth, new=True)
    for mode in ("full4", "tier1"):
        for role in ("ordinary", "repeat", "reference-color"):
            file(mode, "ordinary-control", role, "rgba", by_name["near-red"][0])
    for mode, name, _ in DENIAL_ROWS:
        for role in ("deny-before", "deny-after"):
            file(mode, name, role, "rgba", SENTINEL)
    if desired:
        for name in ("ownership-a-after-b", "ownership-a-after-ordinary", "ownership-a-after-clear-resize"):
            file("full1", name, "depth", "f32le", by_name["near-red"][1], new=True)
        file("full1", "ownership-b-after-clear-resize", "depth", "f32le", by_name["odd-wide"][1], new=True)
        file("full1", "backend-recovery", "color", "rgba", by_name["near-red"][0], new=True)
        file("full1", "backend-recovery", "depth", "f32le", by_name["near-red"][1], new=True)
    # Nonvacuous independent targets, including actual raw nonempty geometry.
    assert by_name["clear-empty"] == by_name["at-far"]
    assert by_name["far-then-near"] == by_name["near-then-far"]
    assert by_name["equal-red-first"][0] != by_name["equal-green-first"][0]
    assert by_name["equal-red-first"][1] == by_name["equal-green-first"][1]
    assert by_name["perspective"][1] != by_name["equal-red-first"][1]
    assert by_name["near-red"][1] != by_name["clear-empty"][1]
    assert len(expected) == (145 if desired else 87)
    assert sum(map(len, expected.values())) == (2202844 if desired else 1354680)
    entries = {}
    for p in args.raw.rglob("*"):
        assert not p.is_symlink(), p
        if p.is_file():
            key = p.relative_to(args.raw).as_posix()
            assert key in expected, key
            actual = p.read_bytes()
            assert actual == expected[key], f"full raw mismatch {key}"
            assert key not in entries
            entries[key] = {"bytes": len(actual), "sha256": digest(actual)}
        else:
            assert p.is_dir(), p
    assert entries.keys() == expected.keys(), sorted(expected.keys() - entries.keys())
    prior = None
    if desired:
        assert args.old_raw is not None
        old = {p.relative_to(args.old_raw).as_posix(): p for p in args.old_raw.rglob("*") if p.is_file()}
        assert len(new_keys) == 58
        assert len(old) == 87 and old.keys() == expected.keys() - new_keys
        for key, p in old.items():
            assert not p.is_symlink() and p.read_bytes() == expected[key] == (args.raw / key).read_bytes(), key
        assert sum(entries[key]["bytes"] for key in old) == 1354680
        prior = {"literal_old_members": 87, "new_actual_members": 58,
                 "old_sha256": {key: entries[key]["sha256"] for key in sorted(old)}}
    else:
        assert args.old_raw is None
    receipt = {
        "schema": 1, "lane": args.lane, "actual_adapter": infos[0],
        "runtime_exit": args.runtime_exit, "graph_exit": args.graph_exit,
        "compile_exit": args.compile_exit, "compile_diagnostics": diagnostics,
        "actual_sampled_capture_charts": 13 if desired else 0,
        "reference_only_depth_charts": 0 if desired else 13,
        "typed_denials": 21 if desired else 0,
        "old_no_call_sentinels": 0 if desired else 21,
        "genuine_consumed_backend": 1, "actual_ordinary_controls": 2,
        "full_raw_members": len(entries), "full_raw_bytes": sum(x["bytes"] for x in entries.values()),
        "members": entries, "prior": prior,
        "source_predicted_ordinary_store": "Discard; never read on old path",
        "runtime_log_sha256": digest(args.runtime_log.read_bytes()),
        "graph_log_sha256": digest(args.graph_log.read_bytes()),
        "compile_log_sha256": None if desired else digest(args.compile_log.read_bytes()),
    }
    args.receipt.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"R86_FULL_RAW_PASS lane={args.lane} members={len(entries)} bytes={receipt['full_raw_bytes']} typed={receipt['typed_denials']}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--lane", choices=["old", "desired"], required=True)
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--old-raw", type=Path)
    p.add_argument("--runtime-log", type=Path, required=True)
    p.add_argument("--runtime-exit", type=int, required=True)
    p.add_argument("--graph-log", type=Path, required=True)
    p.add_argument("--graph-exit", type=int, required=True)
    p.add_argument("--compile-log", type=Path)
    p.add_argument("--compile-exit", type=int)
    p.add_argument("--receipt", type=Path, required=True)
    verify(p.parse_args())
