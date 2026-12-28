#!/usr/bin/env python3
"""R86 adjacent retained R55 graph and R74 capture ownership checks."""
import hashlib
import json
from pathlib import Path
import re
import sys

A = ((255, 0, 0, 255), (0, 255, 0, 255), (0, 0, 255, 255), (137, 99, 207, 255))
B = ((207, 137, 99, 255), (0, 255, 255, 255), (255, 255, 0, 255), (255, 0, 255, 255))
WHITE = (255, 255, 255, 255)
SENTINEL = bytes((255, 0, 255, 255))


def monitor(left, right):
    out = bytearray()
    for y in range(16):
        for x in range(48):
            palette = left if x < 16 else right if x >= 32 else None
            out.extend(WHITE if palette is None else palette[int(x % 16 >= 8) + 2 * int(y >= 8)])
    return bytes(out)


def expected_images():
    # Existing R74 desired test's actual sequence, not its old host-copy path.
    ab = monitor(A, B)
    rows = [
        ("direct-cold", 48, 16, ab), ("direct-warm", 48, 16, ab),
        ("direct-swapped", 48, 16, monitor(B, A)), ("direct-after-clear", 48, 16, ab),
        ("ordinary-resize", 24, 24, SENTINEL * 576),
        ("direct-after-resize", 48, 16, ab), ("direct-empty", 48, 16, monitor(None, None)),
    ]
    rows += [(name, 48, 16, SENTINEL * 768) for name in (
        "sentinel-before", "reject-duplicate", "reject-index", "reject-hidden",
        "reject-authored-map", "reject-selected", "reject-frame", "reject-owner",
    )]
    rows += [("direct-after-rejections", 48, 16, ab)]
    rows += [(f"mode-{m}-ordinary", 8, 8, SENTINEL * 64) for m in ("full4", "tier1", "plain-unorm")]
    assert len(rows) == 19 and sum(len(r[3]) for r in rows) == 49152
    return rows


def find(log, prefix):
    return [line[line.index(prefix):].strip() for line in log.splitlines() if prefix in line]


def info(line):
    at = line.index("AdapterInfo {")
    v = line[at:]
    assert "llvmpipe" in v.lower() and "device_type: Cpu" in v and "backend: Vulkan" in v, line
    return v


def one(log, prefix):
    rows = find(log, prefix)
    assert len(rows) == 1, (prefix, rows)
    return rows[0]


def main():
    assert len(sys.argv) == 6
    runtime, r55, r74, prior, output = [Path(s) for s in sys.argv[1:]]
    new_log = (runtime / "runtime.log").read_text()
    actual_info = info(one(new_log, "R86_ADAPTER mode=full1 "))
    r55_log = r55.read_text()
    assert "test result: ok. 3 passed; 0 failed;" in r55_log
    r55_adapters = find(r55_log, "R54_ADAPTER mode=0 WebGpuFull samples=1 ")
    assert len(r55_adapters) == 2 and all(info(row) == actual_info for row in r55_adapters)
    lifecycle = one(r55_log, "R55_LIFECYCLE ")
    m = re.fullmatch(
        r"R55_LIFECYCLE depth_bytes=(\d+) nonclear=(\d+) changed_pixels=(\d+) old_bundle=(\d+) new_bundle=(\d+) "
        r"copies=2 glass_draws=1 ordinary_exact=true resize_exact=true fault_recreated=true clear_recreated=true extreme_ray_exact=true",
        lifecycle,
    )
    assert m, lifecycle
    size, nonclear, changed, old_bundle, new_bundle = map(int, m.groups())
    assert size == 192 * 160 * 4 and 1000 < nonclear <= 192 * 160
    assert 100 < changed <= 192 * 160 and 0 < old_bundle < new_bundle
    shadow = one(r55_log, "R55_SHADOW ")
    m = re.fullmatch(
        r"R55_SHADOW unshadowed=(\[[^\]]+\]) shadowed=(\[[^\]]+\]) actual=(\[[^\]]+\]) shadow_draws=(\d+) full_rgba_exact=true",
        shadow,
    )
    assert m, shadow
    unshadowed, shadowed, actual = [json.loads(s) for s in m.groups()[:3]]
    assert all(len(row) == 4 and all(0 <= x <= 255 for x in row) for row in (unshadowed, shadowed, actual))
    assert actual == shadowed and unshadowed[0] > shadowed[0] and int(m[4]) > 0
    zero = find(r55_log, "R55_ZERO_ALLOC ")
    assert zero == [
        "R55_ZERO_ALLOC tier=WebGpuFull samples=4 status=LegacyFallback(UnsupportedSamples) copies=0 glass=0 snapshot_resources=0 legacy_exact=true",
        "R55_ZERO_ALLOC tier=WebGl2Downlevel samples=1 status=LegacyFallback(UnsupportedTier) copies=0 glass=0 snapshot_resources=0 legacy_exact=true",
    ]
    # No separate R55 raw image files are claimed. Source-bound prior tests
    # map their actual attachment and compare entire images/depth internally.

    r74_log = r74.read_text()
    assert "test result: ok. 1 passed; 0 failed;" in r74_log
    images = expected_images()
    assert find(r74_log, "R74_CAPTURE_IMAGE ") == [
        f"R74_CAPTURE_IMAGE case={name} width={w} height={h} bytes={len(raw)} exact=true"
        for name, w, h, raw in images
    ]
    adapter_rows = find(r74_log, "R74_CAPTURE_ADAPTER ")
    scopes = [
        ("desired-full1", "WebGpuFull", 1, "Rgba8UnormSrgb"),
        ("foreign-full1", "WebGpuFull", 1, "Rgba8UnormSrgb"),
        ("full4", "WebGpuFull", 4, "Rgba8UnormSrgb"),
        ("tier1", "WebGl2Downlevel", 1, "Rgba8UnormSrgb"),
        ("plain-unorm", "WebGpuFull", 1, "Rgba8Unorm"),
    ]
    assert len(adapter_rows) == len(scopes)
    for row, (scope, tier, samples, fmt) in zip(adapter_rows, scopes, strict=True):
        assert row == f"R74_CAPTURE_ADAPTER scope={scope} tier={tier} samples={samples} format={fmt} {actual_info}"
    assert one(r74_log, "R74_CAPTURE_SOURCE_REJECTIONS ") == "R74_CAPTURE_SOURCE_REJECTIONS zero=true excessive=true effects=true"
    assert find(r74_log, "R74_CAPTURE_DENIED_MODE ") == [
        f"R74_CAPTURE_DENIED_MODE scope={mode} typed=true" for mode in ("full4", "tier1", "plain-unorm")
    ]
    assert one(r74_log, "R74_CAPTURE_DESIRED ") == (
        "R74_CAPTURE_DESIRED direct_texture_uploads=0 retained=true atomic=7 invalid_sources=3 unsupported_modes=3 complete=19"
    )
    pins = json.loads(prior.read_text())
    assert pins["archive"] == {
        "bytes": 31584450,
        "sha256": "6070a9b5b1f3fb60fde0ca30aa6df9feeee8c40dce6313befc9dacada43e99a7",
        "prefixes": ["r74-display-capture/debug/desired/raw/", "r74-display-capture/release/desired/raw/"],
        "both_literal_equal": True,
    }
    assert pins["candidate"] == "c2d42d4e6e871c82bc74562dc7c72578aa0501f8"
    assert pins["synthetic"] == "7bb7f0535e18b1023f9f2ed49dee47d66310aed5"
    assert pins["tree"] == "e3b972e1166dc280f12ffde8afb1cb370a3fd9de"
    raw_dir = runtime / "retained-r74"
    records = {}
    expected_names = {name + ".rgba" for name, _, _, _ in images}
    assert {p.name for p in raw_dir.iterdir()} == expected_names == pins["members"].keys()
    for name, _, _, expected in images:
        p = raw_dir / (name + ".rgba")
        assert p.is_file() and not p.is_symlink()
        actual = p.read_bytes()
        assert actual == expected
        result = {"bytes": len(actual), "sha256": hashlib.sha256(actual).hexdigest()}
        assert result == pins["members"][p.name], p
        records[p.name] = result
    receipt = {
        "schema": 1, "adapter": actual_info,
        "r55": {"actual_passed_tests": 3, "depth_bytes_compared_in_frozen_test": size,
                "nonclear": nonclear, "changed": changed, "old_bundle": old_bundle, "new_bundle": new_bundle,
                "lifecycle_line": lifecycle, "shadow_line": shadow, "zero_alloc_lines": zero},
        "r74": {"actual_passed_tests": 1, "complete_raw": len(records), "raw_bytes": 49152,
                "literal_r85_debug_release_sha_join": True, "members": records, "prior": pins},
    }
    output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n")
    print("R86_RETAINED_PASS r55_actual_tests=3 internal_depth_exact=true r74_actual_tests=1 raw=19 bytes=49152 exact_prior=true")


if __name__ == "__main__":
    main()
