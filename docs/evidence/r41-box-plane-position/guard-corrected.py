"""Strict R41 corrected native guard; no solver execution in this script.

Preserve the exact measured baseline controls and all R40 native regression
rows. A green scoped test alone cannot establish a complete regression pass.
"""
import collections
import hashlib
import io
import json
import re
import runpy
import sys
import zipfile
from pathlib import Path

BASE_GUARD_SHA = "12f706c46c92222dd483490515bfacf065bd4a34c5d31ee25046c1abb899aff0"
CONTROL_SHA = "55f4ec0809b54e34eb94d74cd76c204e0f04d6fc6fe757587a85661a2144494c"
STABLE_SHA = "a754e44436aacd5bba66c56660bfc1bf47744fd9b3e4657d73efff0d2923048a"
PRIOR_ZIPS = {
    "debug": "9536a5b5a427fc0bf0a5c6008a6bbdb5eb571e5fd72af4f8cb75d9eac8af5384",
    "release": "46b2790b6c3153f996195e9f11e8ac114d141e8f2ea2ad23cc584695179dec1f",
}
OLD_MARKERS = {
    r"R(?:3[1-9])(?:_| )[^\n]+": (747, "cf023cd3223a17611f93580653dfb6c5a3962784d9849aa6c6c244931c66dcca"),
    r"R40_LEGACY_[^\n]+": (34, "a212b28580dd0c6282c896187655115ed29fa005fd46e0b25688b43ae2d9cf7a"),
    r"R40_FILTER_[^\n]+": (272, "398ecfd037cb1c92536bd29d6c216aa136c4dbd12df80c26733e779536c99e99"),
}
NEW_NAMES = {
    "box_plane_position_correction_does_not_eject_finite_box",
    "contact_impulse::tests::fixed_box_plane_cap_preserves_represented_ordinary_rows_and_caps_oblique_progress",
    "contact_impulse::tests::fixed_box_plane_cap_counts_only_current_pair_after_other_manifold_translation",
    "contact_impulse::tests::fixed_box_plane_cap_rejects_rounding_past_budget_without_partial_commit",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def row_sha(rows):
    return sha((json.dumps(rows, indent=2) + "\n").encode())


def need(ok, message):
    if not ok:
        raise ValueError(message)


def verify(profile, target, target_exit, full, full_exit, prior, g):
    need(profile in PRIOR_ZIPS and sha(prior) == PRIOR_ZIPS[profile],
         "exact prior R40 archive")
    need(target_exit == full_exit == 0, "actual native exits must both be zero")
    target_receipt = g["classify"](target, target_exit)
    need(target_receipt.get("verdict") == "confirmed_no_gap", "exact guarded no-gap result")
    need(target_receipt["row_count"] == 240 and target_receipt["controls"] == 168
         and target_receipt["candidates"] == 72 and not target_receipt["faults"],
         "exact guarded row roles and zero faults")
    need(target_receipt["control_rows_sha256"] == CONTROL_SHA,
         "changed original measured positive-control rows")
    need(target_receipt["stable_inputs_sha256"] == STABLE_SHA,
         "changed original measured geometry/role rows")
    need(target_receipt["actual_max_candidate_gap"] <= g["TOL"] + 1e-9,
         "new residual separation exceeds allowed tolerance")
    with zipfile.ZipFile(io.BytesIO(prior)) as archive:
        need(archive.testzip() is None, "prior archive CRC")
        old = archive.read("all-physics.log").decode("utf-8")

    results = re.findall(r"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored;", full)
    need(results and all(row[0] == "ok" for row in results)
         and tuple(map(sum, zip(*(map(int, row[1:]) for row in results)))) == (250, 0, 5),
         "exact complete native regression totals")
    need("panicked at" not in full and "NOT RUN" not in full, "unexpected runtime failure")

    marker_summary = []
    for pattern, (count, digest) in OLD_MARKERS.items():
        prior_rows = re.findall(pattern, old)
        current_rows = re.findall(pattern, full)
        need(len(prior_rows) == count and prior_rows == current_rows
             and row_sha(prior_rows) == digest, "changed prior marker set: " + pattern)
        marker_summary.append({"pattern": pattern, "rows": count, "sha256": digest})

    pattern = r"R41_BOX_PLANE_(?:ROW |SUMMARY )[^\n]+"
    standalone_rows = re.findall(pattern, target)
    full_rows = re.findall(pattern, full)
    need(len(standalone_rows) == 241 and standalone_rows == full_rows,
         "full runtime did not replay exact standalone R41 markers")
    names = lambda log: collections.Counter(re.findall(r"(?m)^test ([^\n]+?) \.\.\.(?:[^\n]*)", log))
    a, b = names(old), names(full)
    need(sum(a.values()) == 251 and sum(b.values()) == 255 and not (a - b)
         and b - a == collections.Counter(NEW_NAMES), "exact old and new named test inventory")
    return {
        "verdict": "corrected_guard_and_full_regression_green",
        "profile": profile,
        "actual_exits": {"target": target_exit, "all-physics": full_exit},
        "guard": {k: v for k, v in target_receipt.items() if k not in ("rows", "faults")},
        "full_counts": [250, 0, 5],
        "prior_markers": marker_summary,
        "current_marker_count": len(full_rows),
        "current_marker_sha256": row_sha(full_rows),
        "previous_named": 251,
        "current_named": 255,
        "new_named": sorted(NEW_NAMES),
        "prior_zip_sha256": sha(prior),
    }


def main(argv):
    if len(argv) != 8:
        raise SystemExit("usage: guard-corrected.py PROFILE TARGET_LOG TARGET_EXIT FULL_LOG FULL_EXIT PRIOR_R40_ZIP RECEIPT")
    _, profile, target, target_rc, full, full_rc, prior, output = argv
    base = Path(__file__).with_name("guard.py")
    need(sha(base.read_bytes()) == BASE_GUARD_SHA, "exact immutable owner guard")
    g = runpy.run_path(str(base))
    try:
        result = verify(profile, Path(target).read_bytes().decode("utf-8"), int(target_rc),
                        Path(full).read_bytes().decode("utf-8"), int(full_rc),
                        Path(prior).read_bytes(), g)
    except (ValueError, TypeError, KeyError, OSError, zipfile.BadZipFile) as error:
        result = {"verdict": "inconclusive", "reason": str(error)}
    Path(output).write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return 0 if result["verdict"] == "corrected_guard_and_full_regression_green" else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
