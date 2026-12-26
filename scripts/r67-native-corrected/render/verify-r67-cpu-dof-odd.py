#!/usr/bin/env python3
"""Read-only classifier for actual CPU odd-size depth-of-field runtime outputs."""
import argparse
import hashlib
import json
import pathlib
import re
import struct

CASES = {
    "odd-column": (65, 128, "column", True),
    "odd-row": (128, 65, "row", True),
    "both-odd-pixel": (65, 65, "pixel", True),
    "even-column": (64, 128, "column", False),
    "even-row": (128, 64, "row", False),
}
PANIC = "assertion `left == right` failed: R67_DOF odd footprint lost visible geometry"
SCHEMA = "r67_cpu_dof_odd_actual_v1"


def need(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def case_mask(shape, x, y, values):
    if shape == "column":
        return x in values
    if shape == "row":
        return y in values
    need(shape == "pixel", "unknown shape")
    return x in values and y in values


def tags(odd, desired):
    result = ["target-sharp", "target-zero"]
    if odd:
        result.extend(["reference-sharp", "reference-blur"])
    if desired or not odd:
        result.append("target-blur")
    return result


def load_previous(path, phase, desired):
    previous = json.loads(path.read_text())
    need(previous["schema"] == SCHEMA and previous["phase"] == phase and previous["desired"] == desired, "previous receipt scope")
    expected = {
        f"{case}-{tag}-w{workers}.{ext}"
        for case, (_, _, _, odd) in CASES.items()
        for tag in tags(odd, desired)
        for workers in (1, 4)
        for ext in ("rgba", "depth.bin")
    }
    need(set(previous["raw"]) == expected, "previous receipt inventory")
    need(all(re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) and row["bytes"] > 0 for row in previous["raw"].values()), "previous receipt digests")
    return previous


def verify(phase, log_path, exit_path, raw_dir, old_receipt=None, legacy_receipt=None):
    desired = phase.endswith("-desired")
    is_old = phase.startswith("old-")
    expected_gaps = 6 if desired and is_old else 0
    expected_exit = 101 if expected_gaps else 0
    need(exit_path.read_text().strip() == str(expected_exit), "actual exit")
    test = "cpu_dof_odd_desired_coverage" if desired else "cpu_dof_odd_legacy_controls"
    target = "r67_cpu_dof_odd_desired" if desired else "r67_cpu_dof_odd_legacy"
    log_bytes = log_path.read_bytes()
    log = log_bytes.decode("utf-8")
    need(len(re.findall(r"^\s*Running tests/" + target + r"\.rs \([^\n]+\)\s*$", log, re.M)) == 1, "actual integration target")
    need(len(re.findall(r"^running 1 test\s*$", log, re.M)) == 1, "one actual test")
    expected_summary = ("FAILED. 0 passed; 1 failed" if expected_gaps else "ok. 1 passed; 0 failed") + "; 0 ignored; 0 measured; 0 filtered out;"
    summaries = re.findall(r"^test result: (.+)$", log, re.M)
    need(len(summaries) == 1 and summaries[0].startswith(expected_summary), "actual terminal libtest summary")
    need(len(re.findall(r"^test " + test + r" \.\.\. ", log, re.M)) == 1, "exact actual test identity")
    panics = [line for line in log.splitlines() if "panicked at" in line]
    need(len(panics) == bool(expected_gaps), "unexpected panic inventory")
    if expected_gaps:
        need(log.count(PANIC) == 1 and re.search(r"^  left: 6\s*\n right: 0$", log, re.M), "sole intended target panic")
    else:
        need(PANIC not in log, "unexpected target panic")
    marker_pattern = rf"^(?:test {test} \.\.\. )?(R67_DOF (?:capture |pair |terminal ).*)$"
    markers = re.findall(marker_pattern, log, re.M)
    unexpected = [line for line in log.splitlines() if "R67_DOF " in line and not re.fullmatch(marker_pattern, line) and line != PANIC]
    need(not unexpected, "foreign or malformed marker: " + repr(unexpected))
    expected_markers = []
    expected_files = {}
    rows = {}
    pairs = {}
    images = {}

    for case, (width, height, shape, odd) in CASES.items():
        n = width * height
        masks = {
            "target": bytes(case_mask(shape, i % width, i // width, {32}) for i in range(n)),
            "reference": bytes(case_mask(shape, i % width, i // width, {31, 33}) for i in range(n)),
            "outside": bytes(not case_mask(shape, i % width, i // width, {31, 32, 33}) for i in range(n)),
        }
        for workers in (1, 4):
            for tag in tags(odd, desired):
                name = f"{case}-{tag}-w{workers}"
                rgba_file, depth_file = name + ".rgba", name + ".depth.bin"
                rgba, depth = (raw_dir / rgba_file).read_bytes(), (raw_dir / depth_file).read_bytes()
                need(len(rgba) == len(depth) == 4 * n, name + " raw size")
                for filename, data in ((rgba_file, rgba), (depth_file, depth)):
                    expected_files[filename] = {"bytes": len(data), "sha256": sha(data)}
                mask = masks[tag.split("-")[0]]
                depth_expected = b"".join(struct.pack("<f", 0.125 if k else 0.75) for k in mask)
                need(depth == depth_expected, name + " independent depth mask")
                red = rgba[::4]
                need(rgba[1::4] == rgba[2::4] == bytes(n) and rgba[3::4] == bytes([255]) * n, name + " independent G/B/alpha")
                if tag.endswith(("-sharp", "-zero")):
                    need(red == bytes(255 * k for k in mask), name + " independent sharp coverage")
                metrics = {
                    "red": sum(bool(v) for v in red),
                    "sum": sum(red),
                    "near": sum(mask),
                    "outside": sum(bool(v) for v, outside in zip(red, masks["outside"]) if outside),
                }
                rows[name] = metrics
                images[(case, tag, workers)] = (rgba, depth)
                expected_markers.append(f"R67_DOF capture {name} {width}x{height} " + " ".join(f"{k}={v}" for k, v in metrics.items()))
            get = lambda tag: images[(case, tag, workers)]
            need(get("target-sharp") == get("target-zero"), case + " exact zero aperture")
            if odd:
                ref = get("reference-blur")
                ref_name = f"{case}-reference-blur-w{workers}"
                outside_red = rows[ref_name]["outside"]
                need(ref != get("reference-sharp") and outside_red > 0, case + " actual reference foreground halo")
                if desired:
                    target_img = get("target-blur")
                    ref_red, target_red = ref[0][::4], target_img[0][::4]
                    outside_diff = sum(a != b for a, b, outside in zip(ref_red, target_red, masks["outside"]) if outside)
                    target_near_red = sum(bool(v) for v, covered in zip(target_red, masks["target"]) if covered)
                    gap = int(outside_diff != 0 or target_near_red == 0)
                    if is_old:
                        need(not any(target_red) and outside_diff == outside_red and target_near_red == 0 and gap == 1, case + " old lost object signature")
                    else:
                        need(outside_diff == 0 and target_near_red > 0 and gap == 0, case + " corrected desired foreground")
                    key = f"{case}-w{workers}"
                    pair = {"outside_diff": outside_diff, "reference_outside_red": outside_red, "target_near_red": target_near_red, "gap": gap}
                    pairs[key] = pair
                    expected_markers.append("R67_DOF pair " + key + " " + " ".join(f"{k}={v}" for k, v in pair.items()))
            else:
                blur = get("target-blur")
                need(blur != get("target-sharp") and any(v for v, covered in zip(blur[0][::4], masks["target"]) if not covered), case + " actual even foreground halo")
        for tag in tags(odd, desired):
            need(images[(case, tag, 1)] == images[(case, tag, 4)], f"{case}-{tag} exact worker parity")
    need(raw_dir.is_dir() and all(p.is_file() and not p.is_symlink() for p in raw_dir.iterdir()), "raw nonfile/symlink")
    need({p.name for p in raw_dir.iterdir()} == set(expected_files), "exact raw inventory")
    expected_markers.append(f"R67_DOF terminal phase={'desired' if desired else 'legacy'} captures={len(rows)} pairs={len(pairs)} gaps={expected_gaps}")
    need(markers == expected_markers, "actual marker order/content")
    need(len(rows) == (42 if desired else 36) and len(pairs) == (6 if desired else 0) and len(markers) == (49 if desired else 37), "exact marker inventory")
    need(sum(row["gap"] for row in pairs.values()) == expected_gaps, "exact target count")

    historical_exact = None
    if not is_old:
        need(old_receipt is not None, "corrected proof needs immutable old receipt")
        old = load_previous(old_receipt, "old-desired" if desired else "old-legacy", desired)
        changed = {name for name in expected_files if expected_files[name] != old["raw"][name]}
        allowed = {f"{case}-target-blur-w{workers}.rgba" for case, (_, _, _, odd) in CASES.items() if odd for workers in (1, 4)} if desired else set()
        need(changed == allowed, "exact historical raw change scope: " + repr(sorted(changed ^ allowed)))
        historical_exact = {"unchanged": len(expected_files) - len(changed), "changed": sorted(changed), "old_receipt_sha256": sha(old_receipt.read_bytes())}
    else:
        need(old_receipt is None, "old run cannot compare an old receipt")
    same_phase_legacy = None
    if desired:
        need(legacy_receipt is not None, "desired proof needs current legacy receipt")
        legacy = load_previous(legacy_receipt, "old-legacy" if is_old else "corrected-legacy", False)
        need(all(expected_files[name] == digest for name, digest in legacy["raw"].items()), "exact same-phase legacy raw equality")
        same_phase_legacy = {"unchanged": len(legacy["raw"]), "receipt_sha256": sha(legacy_receipt.read_bytes())}
    else:
        need(legacy_receipt is None, "legacy proof cannot take current legacy receipt")
    return {
        "schema": SCHEMA,
        "phase": phase,
        "desired": desired,
        "classification": "confirmed_old_odd_footprint_gap" if expected_gaps else "confirmed_controls" if is_old else "confirmed_corrected",
        "log_sha256": sha(log_bytes),
        "exit": expected_exit,
        "test": test,
        "captures": len(rows),
        "markers": len(markers),
        "marker_sha256_sorted_no_terminal_lf": sha("\n".join(sorted(markers)).encode()),
        "raw": expected_files,
        "rows": rows,
        "pairs": pairs,
        "historical_exact": historical_exact,
        "same_phase_legacy": same_phase_legacy,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", choices=("old-legacy", "old-desired", "corrected-legacy", "corrected-desired"), required=True)
    for arg in ("log", "exit", "raw", "receipt"):
        parser.add_argument("--" + arg, required=True, type=pathlib.Path)
    parser.add_argument("--old-receipt", type=pathlib.Path)
    parser.add_argument("--legacy-receipt", type=pathlib.Path)
    args = parser.parse_args()
    result = verify(args.phase, args.log, args.exit, args.raw, args.old_receipt, args.legacy_receipt)
    args.receipt.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(f'{result["classification"]}: {result["captures"]} captures, {len(result["raw"])} full buffers, {result["markers"]} markers')


if __name__ == "__main__":
    main()
