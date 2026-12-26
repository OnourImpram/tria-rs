#!/usr/bin/env bash
# R62 scoped corrected OBJ writer evidence. Run only from the exact integrated,
# normalized test source. The caller binds the checkout independently.
set -euo pipefail
E=${1:?output-directory}
guard=${2:?frozen-guard.py}
old=${3:?immutable-old-receipt-directory}
mkdir -p "$E"
E=$(cd "$E" && pwd -P)
guard=$(realpath "$guard")
old=$(cd "$old" && pwd -P)
# Every old receipt comes from the sole original artifact, not from a
# reconstructed or regenerated baseline.
printf '%s  %s\n' \
  '1ac65654bbc11ca305a122b596a6a58fcb74e80eb12cff27b340130b28255070' "$guard" \
  'fa374e493a1ae6820578ba78bcdadadb108cd8d045663abc0ceac3ad9239774a' "$old/geometry-debug-receipt.json" \
  '526f83284d577f2a64218313b1663e63f887abdb399830668b78592ab26800de' "$old/geometry-release-receipt.json" \
  '5cbe86371d561b8620cbaf4b32f2fcd9047d62e87b14315eec6ee3df90d921a1' "$old/facade-debug-receipt.json" \
  '61698ff24174cb698447e24c06ba559fa7c36ef06e00eb1c94b3f194ec5bfefb' "$old/facade-release-receipt.json" \
  | sha256sum -c - > "$E/old-inputs.log"
cat "$E/old-inputs.log"

capture() {
    local p=$1 rc
    shift
    if "$@" > "$E/$p.log" 2>&1; then rc=0; else rc=$?; fi
    printf '%s\n' "$rc" > "$E/$p.exit"
    tail -5 "$E/$p.log"
}
# Capture all actual exits (including failure) for independent investigation.
capture preflight python3 -B scripts/crate_bundle.py --preflight
capture packaging env PYTHONPATH=scripts python3 -B -m unittest discover -s scripts -p test_release_quality.py -v
for profile in debug release; do
    flags=()
    if [[ "$profile" == release ]]; then flags=(--release); fi
    for lane in geometry facade; do
        if [[ "$lane" == geometry ]]; then pkg=tria-geometry; else pkg=tria; fi
        p="$lane-$profile"
        capture "$p" cargo test --locked -p "$pkg" "${flags[@]}" --all-features --test r62_obj_raw_export -- --nocapture --test-threads=1
        rc=$(cat "$E/$p.exit")
        if python3 -B "$guard" "$lane" "$E/$p.log" "$rc" --baseline "$old/$p-receipt.json" > "$E/$p-receipt.json" 2> "$E/$p-guard.stderr"; then
            grc=0
        else
            grc=$?
        fi
        printf '%s\n' "$grc" > "$E/$p-guard.exit"
    done
done

# Recheck the actual receipts, raw byte identities, full marker digests and
# debug/release equality. The frozen guard is never relaxed or changed.
python3 -B - "$E" "$old" <<'PY'
import hashlib
import json
from pathlib import Path
import re
import sys

E, old = map(Path, sys.argv[1:])
sha = lambda data: hashlib.sha256(data).hexdigest()
def read(path):
    return json.loads(path.read_bytes())
assert (E / "preflight.exit").read_bytes() == b"0\n"
assert (E / "packaging.exit").read_bytes() == b"0\n"
preflight = read(E / "preflight.log")
assert (preflight["local_literal_includes"],
        preflight["external_literal_includes"],
        len(preflight["shared_destinations"])) == (76, 33, 17)
assert preflight["bound_source_files"] == 625
assert preflight["shared_destinations"]["crates/tria-wgpu/tests/r64_ssao_absent_depth_support/mod.rs"] == "crates/tria-render/tests/r64_ssao_absent_depth_support/mod.rs"
assert isinstance(preflight["bound_source_files"], int) and preflight["bound_source_files"] > 0
for name in ("MeshPrimitiveModes.gltf", "buffer.bin", "colored.obj"):
    assert preflight["shared_destinations"]["crates/tria/fixtures/r61-obj-points/" + name] == (
        "crates/tria-assets/fixtures/r61-obj-points/" + name)
packaging = (E / "packaging.log").read_text()
assert re.search(r"(?m)^Ran 27 tests in [0-9.]+s$", packaging)
assert re.search(r"(?m)^OK$", packaging)
assert len(re.findall(r"(?m)^test_.* \.\.\. ok$", packaging)) == 27
for name in ("test_tracked_workspace_shared_include_preflight",
             "test_r61_point_fixture_relocation_is_explicit_and_byte_exact",
             "test_r62_obj_writer_standard_fixture_relocation_is_explicit_and_byte_exact"):
    assert re.search(r"(?m)^" + name + r" \(.*\) \.\.\. ok$", packaging)
old_digests = {
    "geometry": "4d859cac291a0038a21194fc4f2246fbe95415c71975cb9d7a8eed581eadbc45",
    "facade": "ffd8739c530d4a7e49057741ae6f169b727d05de4ea8feeaf4c62515e2dd25e3",
}
actual = {}
for lane, count in (("geometry", 10), ("facade", 22)):
    rows = {}
    for profile in ("debug", "release"):
        p = f"{lane}-{profile}"
        assert (E / (p + ".exit")).read_bytes() == (E / (p + "-guard.exit")).read_bytes() == b"0\n"
        assert (E / (p + "-guard.stderr")).read_bytes() == b""
        r = read(E / (p + "-receipt.json"))
        prior_raw = (old / (p + "-receipt.json")).read_bytes()
        prior = json.loads(prior_raw)
        assert (prior["classification"], prior["exit"], prior["passed"], prior["failed"],
                prior["markers"], prior["marker_sha_no_lf"]) == (
                    "confirmed_guarded_red", 101, 2, 3, 7 if lane == "geometry" else 13,
                    old_digests[lane])
        assert (r["classification"], r["exit"], r["passed"], r["failed"],
                r["tests"], r["markers"], r["lane"]) == (
                    "confirmed_no_gap", 0, 5, 0, 5, count, lane)
        assert r["baseline_prior_rows_exact"] is True
        assert r["baseline_receipt_sha256"] == sha(prior_raw)
        assert set(r["rows"]) == set(prior["rows"]) and len(r["rows"]) == 5
        assert all(row["status"] == "ok" for row in r["rows"].values())
        assert all(r["rows"][name] == row for name, row in prior["rows"].items()
                   if row["status"] == "ok")
        markers = [m for row in r["rows"].values() for m in row["markers"]]
        assert len(markers) == count
        assert r["marker_sha_no_lf"] == sha("\n".join(sorted(markers)).encode())
        raw = (E / (p + ".log")).read_bytes()
        assert r["raw_bytes"] == len(raw) and r["raw_sha256"] == sha(raw)
        actual[p] = {**r, "receipt_sha256": sha((E / (p + "-receipt.json")).read_bytes())}
        rows[profile] = r["rows"], r["marker_sha_no_lf"]
    assert rows["debug"] == rows["release"], f"{lane} debug/release witness mismatch"
summary = {
    "classification": "confirmed_no_gap",
    "old": {"artifact": 17887422985,
            "sha256": "ced82fd2ea33bf2b772af85eae93eca3507b7b87eb3061b28c246d735ed03ea7",
            "run": 51885027833, "job": 160413081785},
    "observed_scoped_tests": 20,
    "observed_named_cases": 10,
    "debug_release_exact_rows": True,
    "packaging": {"preflight": preflight, "release_quality_passed": 27},
    "witnesses": actual,
}
out = json.dumps(summary, indent=2, sort_keys=True) + "\n"
(E / "corrected-asset-summary.json").write_text(out, encoding="utf8")
print(out, end="")
PY
