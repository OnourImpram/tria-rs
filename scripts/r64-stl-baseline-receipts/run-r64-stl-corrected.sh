#!/usr/bin/env bash
# R64 focused corrected native raw STL verification; old actual receipts immutable.
set -euo pipefail
out=${1:?output directory}
inputs=${2:?directory with guard and exact old receipts}
mkdir -p "$out"
out=$(realpath "$out")
inputs=$(realpath "$inputs")
(cd "$inputs" && sha256sum -c OLD_SHA256SUMS)
for profile in debug release; do
  flags=()
  [[ "$profile" != release ]] || flags=(--release)
  for lane in geometry facade; do
    pkg=tria
    tests=2
    markers=4
    if [[ "$lane" == geometry ]]; then pkg=tria-geometry; tests=6; markers=13; fi
    name="$lane-$profile"
    set +e
    cargo test --locked -p "$pkg" "${flags[@]}" --all-features --test r64_stl_facet_colors -- --nocapture --test-threads=1 >"$out/$name.log" 2>&1
    rc=$?
    set -e
    printf '%s\n' "$rc" >"$out/$name.exit"
    cat "$out/$name.log"
    test "$rc" = 0
    python3 -B "$inputs/verify-r64-stl-facet-colors.py" "$lane" "$out/$name.log" "$rc" --baseline "$inputs/$name-receipt.json" >"$out/$name-receipt.json"
    python3 - "$out/$name-receipt.json" "$tests" "$markers" <<'PY'
import json,sys
r=json.load(open(sys.argv[1]))
assert (r["classification"],r["baseline_prior_rows_exact"],r["tests"],r["passed"],r["failed"],r["markers"],r["exit"]) == (
 "confirmed_no_gap",True,int(sys.argv[2]),int(sys.argv[2]),0,int(sys.argv[3]),0)
if r["lane"]=="geometry": assert r["marker_sha_no_lf"]=="35daebea1f7605084f7097d7e5ee2722e9d0a9641be7b907f9d3279c89092971"
PY
  done
done
python3 - "$out" <<'PY'
from pathlib import Path
import json,sys
d=Path(sys.argv[1])
for lane in ("geometry","facade"):
 a,b=(json.loads((d/f"{lane}-{p}-receipt.json").read_text()) for p in ("debug","release"))
 assert a["rows"]==b["rows"] and a["marker_sha_no_lf"]==b["marker_sha_no_lf"]
PY
