#!/usr/bin/env python3
"""Strict independent CPU display LUT runtime and missing-API guards (R66)."""
import argparse
import collections
import hashlib
import json
import math
import re
import struct
from pathlib import Path

PALETTE = (
    (0, 0, 0), (255, 255, 255), (255, 0, 0), (0, 255, 0), (0, 0, 255),
    (255, 128, 64), (128, 64, 192), (32, 137, 225), (225, 188, 137),
    (188, 225, 32), (137, 32, 188), (96, 160, 224), (224, 96, 160),
    (160, 224, 96),
)
CASES = (
    ("identity", "identity", 1.0, False, 0),
    ("permutation", "permute", 1.0, False, 768),
    ("products-full", "multiply", 1.0, False, 768),
    ("products-half", "multiply", 0.5, False, 768),
    ("curves-full", "curves", 1.0, False, 4096),
    ("curves-half", "curves", 0.5, False, 4096),
    ("zero", "multiply", 0.0, False, 0),
    ("after-exposure-permutation", "permute", 1.0, True, 768),
    ("identity-max-size", "identity", 1.0, False, 0),
)
CONSTRUCTOR = {
    **dict.fromkeys(("size-zero", "size-one", "size-high", "size-overflow"), "InvalidSize"),
    **dict.fromkeys(("length-short", "length-long"), "InvalidLength"),
    **dict.fromkeys(("texel-nan", "texel-infinite", "texel-negative-infinite",
                     "texel-negative", "texel-high"), "InvalidTexel"),
}
INTENSITIES = ("intensity-nan", "intensity-infinite", "intensity-negative-infinite",
               "intensity-negative", "intensity-high")
TESTS = {
    "legacy": ("r66_legacy_display_lut_profile",),
    "desired": ("r66_desired_display_lut_identity_codes",
                "r66_desired_display_lut_invalid_atomic",
                "r66_desired_display_lut_profile"),
}


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def decode(byte):
    v = byte / 255
    return v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4


def scaled(linear):
    return 255 * (linear * 12.92 if linear <= .0031308
                  else 1.055 * linear ** (1 / 2.4) - .055)


def encode(linear):
    return math.floor(min(255., max(0., scaled(linear))) + .5)


def chart(exposure):
    # Independent integer ownership of the fourteen 8x8 dyadic rectangles.
    pixels, depth = [], []
    for y in range(64):
        for x in range(64):
            i = 4 * (y // 16) + x // 16
            inside = i < len(PALETTE) and 4 <= x % 16 < 12 and 4 <= y % 16 < 12
            if inside:
                rgb = PALETTE[i]
                if exposure:
                    rgb = tuple(encode(.5 * decode(c)) for c in rgb)
                pixels.append((*rgb, 255))
                depth.append(0x3e800000 if i % 2 == 0 else 0x3f000000)
            else:
                pixels.append((0, 0, 0, 96))
                depth.append(0x3f800000)
    require(collections.Counter(depth) == {
        0x3e800000: 448, 0x3f000000: 448, 0x3f800000: 3200,
    }, "independent chart depth coverage")
    return pixels, depth


def mapped(rgb, mode, intensity):
    r, g, b = map(decode, rgb)
    # Product polynomials and closed piecewise functions; no LUT buffer,
    # indexing, trilinear implementation or renderer-generated expected image.
    if mode == "identity":
        a = r, g, b
    elif mode == "permute":
        a = b, r, g
    elif mode == "multiply":
        a = r*g, g*b, r*g*b
    elif mode == "curves":
        a = (1.5*r if r <= .5 else .5*r + .5,
             1 - 1.5*g if g <= .5 else (1-g)/2,
             b/2 if b <= .5 else (3*b - 1)/2)
    else:
        raise ValueError(mode)
    return tuple((1-intensity)*c + intensity*m for c, m in zip((r,g,b), a))


def transformed(pixels, mode, intensity):
    return [(*map(encode, mapped(p[:3], mode, intensity)), p[3]) for p in pixels]


def image_bytes(pixels):
    return bytes(c for p in pixels for c in p)


def depth_bytes(depth):
    return struct.pack("<" + "I" * len(depth), *depth)


def model(phase):
    require(phase in TESTS, "runtime phase")
    actual, markers, targets = {}, [], set()

    def add(name, rgba, depth):
        require(name + ".rgba" not in actual, "duplicate modeled artifact")
        actual[name + ".rgba"] = image_bytes(rgba)
        actual[name + ".depth-f32le"] = depth_bytes(depth)

    for worker in (1, 4):
        for exposure in (False, True):
            label = "exposure" if exposure else "chart"
            src, depth = chart(exposure)
            add(f"source-{label}-w{worker}", src, depth)
            markers.append(
                f"R66_LUT_SOURCE phase={phase} case={label} worker={worker} "
                "covered=896 clear=3200 rgba=exact depth=exact"
            )
        for name, mode, strength, exposure, expected in CASES:
            src, depth = chart(exposure)
            graded = transformed(src, mode, strength)
            gap = sum(a != b for a, b in zip(src, graded))
            require(gap == expected, f"independent nonvacuous gap {name}: {gap}")
            require(all(a[3] == b[3] for a, b in zip(src, graded)), f"alpha {name}")
            label = f"case-{name}-w{worker}"
            if gap:
                targets.add(label + ".rgba")
            add(label, src if phase == "legacy" else graded, depth)
            value = 0 if phase == "legacy" else gap
            markers.append(
                f"R66_LUT_ROW phase={phase} case={name} worker={worker} "
                f"actual_diff={value} desired_diff={gap} depth=exact alpha=exact"
            )
    markers.append(
        f"R66_LUT_TERMINAL phase={phase} rows=18 target_rows=12 control_rows=6 exact=true"
    )
    if phase == "desired":
        src, depth = chart(False)
        for label in ("zero", "max"):
            add("worker-" + label, transformed(src, "permute", 1.), depth)
            markers.append(f"R66_LUT_WORKER case={label} rgba=exact depth=exact alpha=exact")
        sentinels = (0, 0x80000000, 1, 0x3ec00000, 0x3f800000, 0x7fc01234)
        ramp = [(c, 255-c, c ^ 0xa5, c) for c in range(256)]
        sentinel_depth = [sentinels[c % len(sentinels)] for c in range(256)]
        add("identity-all-codes", ramp, sentinel_depth)
        add("zero-all-codes", ramp, sentinel_depth)
        markers.append("R66_LUT_CODES rows=256 identity=exact zero=exact alpha=exact depth_bits=exact")
        for name, tag in CONSTRUCTOR.items():
            markers.append(f"R66_LUT_INVALID case={name} reason={tag} borrowed_exact=true")
        for name in INTENSITIES:
            add("invalid-" + name, src, depth)
            markers.append(f"R66_LUT_INVALID case={name} reason=InvalidIntensity atomic=exact")
    require(len(targets) == 12, "target color files count")
    require((len(actual), len(markers)) == ((44, 23) if phase == "legacy" else (62, 42)),
            "independent exact inventory")
    return actual, markers, targets


def runtime_log(phase, log, expected):
    names = TESTS[phase]
    require(re.findall(r"(?m)^running (\d+) tests?\s*$", log) == [str(len(names))],
            "exact focused test count")
    outcomes = re.findall(r"(?m)^test ([A-Za-z0-9_]+) \.\.\. ", log)
    require(collections.Counter(outcomes) == collections.Counter(names), "exact test inventory")
    summaries = re.findall(
        r"(?m)^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; "
        r"0 filtered out; finished in [0-9.]+s\s*$", log,
    )
    require(summaries == [str(len(names))], "successful full terminal")
    markers = re.findall(r"R66_LUT_[^\r\n]+", log)
    require(collections.Counter(markers) == collections.Counter(expected), "exact marker inventory")
    require(not re.search(r"(?m)^test result: FAILED|panicked at|^error:", log), "failed runtime")
    return sorted(markers)


def runtime(phase, exit_path, log_path, raw_dir, baseline):
    require(exit_path.read_text().strip() == "0", "actual runtime exit")
    data, marker_model, targets = model(phase)
    markers = runtime_log(phase, log_path.read_text(), marker_model)
    files = {p.name: p for p in raw_dir.iterdir()}
    require(set(files) == set(data) and all(p.is_file() and not p.is_symlink() for p in files.values()),
            "complete exact raw file set")
    hashes = {}
    for name, wanted in sorted(data.items()):
        observed = files[name].read_bytes()
        require(observed == wanted, f"full actual raw differs: {name}")
        hashes[name] = {"size": len(observed), "sha256": sha(observed)}
    receipt = {
        "phase": phase,
        "classification": "confirmed_legacy_capability_gap" if phase == "legacy"
                          else "confirmed_scoped_capability",
        "actual_exit": 0, "tests": list(TESTS[phase]), "markers": markers,
        "marker_sha256": sha("\n".join(markers).encode()),
        "target_color_files": sorted(targets),
        "raw": hashes, "buffer_count": len(hashes),
        "raw_bytes": sum(v["size"] for v in hashes.values()),
        "log_sha256": sha(log_path.read_bytes()),
    }
    if baseline:
        old = json.loads(baseline.read_bytes())
        require(old["phase"] == "legacy" and old["classification"] == "confirmed_legacy_capability_gap"
                and old["actual_exit"] == 0 and old["buffer_count"] == 44, "exact old receipt")
        old_model, old_markers, old_targets = model("legacy")
        require(old["raw"] == {name: {"sha256": sha(v), "size": len(v)}
                               for name, v in old_model.items()}, "old raw oracle receipts")
        require(old["markers"] == sorted(old_markers) and set(old["target_color_files"]) == old_targets,
                "old marker and target receipt")
        unchanged = sorted(name for name in old["raw"] if old["raw"][name] == hashes[name])
        changed = sorted(set(old["raw"]) - set(unchanged))
        require(set(changed) == (targets if phase == "desired" else set()), "exact historical scope")
        receipt["historical_baseline"] = {
            "receipt_sha256": sha(baseline.read_bytes()),
            "changed": changed, "unchanged": unchanged,
        }
    return receipt


def missing(exit_path, stdout_path, stderr_path, fixture):
    require(exit_path.read_text().strip() == "101", "expected real Cargo compilation exit 101")
    body = fixture.read_bytes()
    fixture_text = body.decode().splitlines()
    require(len(fixture_text) >= 12 and fixture_text[3] ==
            "use tria_render::{DisplayColorLut, DisplayColorLutError, SoftwareFramebuffer};"
            and fixture_text[11] == "    fb.apply_color_lut(lut, intensity, workers)",
            "exact frozen desired import and sole method call anchors")
    records = [json.loads(line) for line in stdout_path.read_text().splitlines() if line.strip()]
    require([r.get("success") for r in records if r.get("reason") == "build-finished"] == [False],
            "single Cargo failed build terminal")
    errors = []
    for r in records:
        if r.get("reason") != "compiler-message":
            continue
        m = r["message"]
        if m["level"] not in ("error", "failure-note", "warning"):
            continue
        require(r["target"]["name"] == "r66_cpu_display_lut_desired"
                and r["target"]["kind"] == ["test"], "only proposed target diagnostics")
        code = m["code"]
        if code is None:
            require(m["level"] != "warning" and m["message"] in (
                "aborting due to 2 previous errors",
                "Some errors have detailed explanations: E0432, E0599.",
                "For more information about an error, try `rustc --explain E0432`.",
            ), f"unexpected secondary diagnostic: {m}")
            continue
        require(m["level"] == "error", f"unexpected warning: {m}")
        primary = [s for s in m["spans"] if s["is_primary"]]
        require(primary and all(s["file_name"].replace("\\", "/").endswith(
            "crates/tria-render/tests/r66_cpu_display_lut_desired.rs"
        ) for s in primary), "exact missing API source path")
        if code["code"] == "E0432":
            require(m["message"] ==
                    "unresolved imports `tria_render::DisplayColorLut`, `tria_render::DisplayColorLutError`",
                    "exact missing exported types")
            require({s["line_start"] for s in primary} == {4}, "exact import line")
            require({s["text"][0]["text"][s["column_start"]-1:s["column_end"]-1]
                     for s in primary} == {"DisplayColorLut", "DisplayColorLutError"},
                    "exact missing type spans")
        elif code["code"] == "E0599":
            require(m["message"] ==
                    "no method named `apply_color_lut` found for mutable reference "
                    "`&mut SoftwareFramebuffer` in the current scope", "exact absent method diagnostic")
            require({s["line_start"] for s in primary} == {12}, "exact method call line")
            require({s["text"][0]["text"][s["column_start"]-1:s["column_end"]-1]
                     for s in primary} == {"apply_color_lut"}, "exact missing method span")
        else:
            raise AssertionError(f"unexpected compiler diagnostic: {m}")
        errors.append({"code": code["code"], "message": m["message"], "line": primary[0]["line_start"]})
    require(collections.Counter(x["code"] for x in errors) == {"E0432": 1, "E0599": 1},
            "exact two missing API errors, no other causes")
    stderr = stderr_path.read_text()
    terminal = re.findall(r"(?m)^error: could not compile .+$", stderr)
    require(len(terminal) == 1 and re.fullmatch(
        r'error: could not compile \x60tria-render\x60 \(test (?P<q>["\x60])r66_cpu_display_lut_desired(?P=q)\) due to 2 previous errors',
        terminal[0]), "exact Cargo terminal reason")
    require(not re.search(r"(?m)^error(?:\[[^\]]+\])?:(?! could not compile )", stderr),
            "unexpected stderr failure")
    return {
        "classification": "confirmed_missing_opt_in_api", "actual_exit": 101,
        "errors": sorted(errors, key=lambda x: x["code"]), "desired_fixture_sha256": sha(body),
        "actual_json_sha256": sha(stdout_path.read_bytes()), "actual_stderr_sha256": sha(stderr_path.read_bytes()),
    }


def self_test():
    a, am, targets = model("legacy")
    b, bm, targets_b = model("desired")
    require(targets == targets_b and {name for name in a if a[name] != b[name]} == targets,
            "pure model legacy→desired exact target split")
    require(len(set(a) & set(b)) == 44 and len(set(b) - set(a)) == 18, "pure raw inventory")
    margin = min(abs(scaled(.5 * decode(c)) % 1 - .5) for p in PALETTE for c in p)
    require(margin > .015, "exposure half-code margin")
    margin = min(abs(scaled(x) % 1 - .5) for name, mode, t, exposure, _ in CASES
                 if not exposure for p in PALETTE for x in mapped(p, mode, t))
    require(margin > .015, "analytic LUT half-code margin")
    for phase, expected in (("legacy", am), ("desired", bm)):
        tests = TESTS[phase]
        log = f"running {len(tests)} tests\n"
        log += "".join(f"test {n} ... ok\n" for n in tests)
        log += "\n".join(expected) + "\n"
        log += f"test result: ok. {len(tests)} passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.01s\n"
        runtime_log(phase, log, expected)
        for mutant in (log.replace(expected[0], "", 1), log + expected[-1] + "\n",
                       log.replace("0 failed", "1 failed"), log.replace(tests[0], "other_test")):
            try:
                runtime_log(phase, mutant, expected)
            except AssertionError:
                continue
            raise AssertionError("synthetic malformed runtime log accepted")
    return {"classification": "parser_and_analytic_model_only_no_runtime",
            "legacy": {"markers": len(am), "buffers": len(a)},
            "desired": {"markers": len(bm), "buffers": len(b)}, "targets": len(targets),
            "runtime_reject_controls": 8, "minimum_lut_half_code_margin": margin}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--phase", choices=("legacy", "desired", "missing", "self-test"), required=True)
    p.add_argument("--log", type=Path)
    p.add_argument("--exit", dest="exit_path", type=Path)
    p.add_argument("--raw", type=Path)
    p.add_argument("--baseline", type=Path)
    p.add_argument("--stderr", type=Path)
    p.add_argument("--fixture", type=Path)
    p.add_argument("--receipt", type=Path)
    a = p.parse_args()
    if a.phase == "self-test":
        result = self_test()
    elif a.phase == "missing":
        require(all((a.log, a.exit_path, a.stderr, a.fixture)), "missing compile input")
        result = missing(a.exit_path, a.log, a.stderr, a.fixture)
    else:
        require(all((a.log, a.exit_path, a.raw)), "missing runtime input")
        result = runtime(a.phase, a.exit_path, a.log, a.raw, a.baseline)
    out = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if a.receipt:
        a.receipt.write_text(out)
    print(out, end="")


if __name__ == "__main__":
    main()
