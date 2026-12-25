"""Strict R42 correction and full native regression guard (offline only)."""
import collections
import hashlib
import io
import json
import re
import runpy
import sys
import zipfile
from pathlib import Path

BASE_GUARD_SHA = "8867894a04fad537378196142a157b9f008dd69bff62c38740ce5a5d1a3cf629"
CONTROL_SHA = "c3a53ba6ba68a13a021da7fd2919cc0769eff2b6f50e3f38668c47dc7aa08ddf"
STABLE_SHA = "fdbadacba4c7c1d8d42127801688e926e826886e71de7d32bab963b8a92b7232"
PRIOR_ZIPS = {
    "debug": "5f5b191a4e62e6ded0c318596742e83d4d328c0b021f58dee601f49714afb727",
    "release": "7078e903bd8c2decbd038241174e5a1b133b6ec7710c2d5fe61a1b10e52122e4",
}
OLD_MARKERS = {
    r"R(?:3[1-9])(?:_| )[^\n]+": (747, "cf023cd3223a17611f93580653dfb6c5a3962784d9849aa6c6c244931c66dcca"),
    r"R40_LEGACY_[^\n]+": (34, "a212b28580dd0c6282c896187655115ed29fa005fd46e0b25688b43ae2d9cf7a"),
    r"R40_FILTER_[^\n]+": (272, "398ecfd037cb1c92536bd29d6c216aa136c4dbd12df80c26733e779536c99e99"),
    r"R41_BOX_PLANE_(?:ROW |SUMMARY )[^\n]+": (241, "e5c66300379020000c95aa5beb31816edece64dbdfd36a58100160b9edf413d0"),
}
NEW_NAMES = {
    "flat_octagon_contact_support_remains_centered",
    "collision::tests::flat_face_support_subset_maximizes_area_and_keeps_cyclic_ties",
    "collision::tests::flat_face_support_subset_preserves_unequal_depth_small_and_untrusted_geometry",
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
         "exact prior R41 archive")
    need(target_exit == full_exit == 0, "actual native exits must both be zero")
    receipt = g["classify"](target, target_exit)
    need(receipt.get("verdict") == "confirmed_no_gap", "exact guarded no-gap result")
    need(receipt["row_count"] == 96 and receipt["controls"] == 84
         and receipt["candidates"] == 12 and not receipt["faults"],
         "exact guarded row roles and zero faults")
    need(receipt["control_rows_sha256"] == CONTROL_SHA,
         "changed original measured positive-control rows (including all 24 tilted controls)")
    need(receipt["stable_inputs_sha256"] == STABLE_SHA,
         "changed original represented geometry/penetration/role rows")
    need(receipt["candidate_hull_margin_range"][0] > .15
         and max(map(abs, receipt["candidate_vertical_range"])) < g["RESPONSE_TOL"]
         and receipt["candidate_omega_range"][1] < g["RESPONSE_TOL"],
         "center support and finite response invariants")
    with zipfile.ZipFile(io.BytesIO(prior)) as archive:
        need(archive.testzip() is None, "prior archive CRC")
        old = archive.read("all-physics.log").decode("utf-8")
    results = re.findall(r"test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored;", full)
    need(results and all(row[0] == "ok" for row in results)
         and tuple(map(sum, zip(*(map(int, row[1:]) for row in results)))) == (253, 0, 5),
         "exact complete native regression totals")
    need("panicked at" not in full and "NOT RUN" not in full, "unexpected runtime failure")
    marker_summary = []
    for pattern, (count, digest) in OLD_MARKERS.items():
        prior_rows = re.findall(pattern, old)
        current_rows = re.findall(pattern, full)
        need(len(prior_rows) == count and prior_rows == current_rows
             and row_sha(prior_rows) == digest, "changed prior marker set: " + pattern)
        marker_summary.append({"pattern": pattern, "rows": count, "sha256": digest})
    pattern = r"R42_BOX_FACE_(?:ROW |SUMMARY )[^\n]+"
    standalone_rows = re.findall(pattern, target)
    full_rows = re.findall(pattern, full)
    need(len(standalone_rows) == 97 and standalone_rows == full_rows,
         "full runtime did not replay exact standalone R42 markers")
    names = lambda log: collections.Counter(re.findall(r"(?m)^test ([^\n]+?) \.\.\.(?:[^\n]*)", log))
    a, b = names(old), names(full)
    need(sum(a.values()) == 255 and sum(b.values()) == 258 and not (a - b)
         and b - a == collections.Counter(NEW_NAMES), "exact old and new named test inventory")
    return {
        "verdict": "corrected_guard_and_full_regression_green",
        "profile": profile,
        "actual_exits": {"target": target_exit, "all-physics": full_exit},
        "guard": {k: v for k, v in receipt.items() if k not in ("rows", "faults")},
        "full_counts": [253, 0, 5],
        "prior_markers": marker_summary,
        "current_marker_count": len(full_rows),
        "current_marker_sha256": row_sha(full_rows),
        "previous_named": 255,
        "current_named": 258,
        "new_named": sorted(NEW_NAMES),
        "prior_zip_sha256": sha(prior),
    }


def main(argv):
    if len(argv) != 8:
        raise SystemExit("usage: guard-corrected.py PROFILE TARGET_LOG TARGET_EXIT FULL_LOG FULL_EXIT PRIOR_R41_ZIP RECEIPT")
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
