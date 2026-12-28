#!/usr/bin/env bash
# Unbound lane runner. Root/owner source and helper guard must pass first.
set -euo pipefail
export CARGO_TERM_COLOR=never RUST_BACKTRACE=0
if [[ $# != 4 ]]; then exit 2; fi
phase="$1"; raw="$2"; package="$3"; source="$4"
[[ "$phase" == old || "$phase" == corrected ]] || exit 2
here="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
mkdir -p "$raw"
raw="$(cd "$raw" && pwd)"
source="$(cd "$source" && pwd)"
cd "$source"
capture() {
  local log="$1"; shift
  local rc=0
  "$@" >"$raw/$log.log" 2>&1 || rc=$?
  printf '%s\n' "$rc" >"$raw/$log.exit"
}
tests=(
  r87_desired_lost_axis_positive
  r87_desired_lost_axis_negative
  r87_desired_lost_tilt
  r87_desired_lost_tilt_tiny
  r87_desired_lost_tilt_huge
  r87_prior_reordered_and_nonzero_retention
  r87_prior_true_zero_and_uncertain_secondary_retention
  r87_prior_dependent_stream_and_nontriangle_denials
  r87_prior_empty_and_constructor_denials
)
for profile in debug release; do
  flags=()
  if [[ "$profile" == release ]]; then flags+=(--release); fi
  for name in "${tests[@]}"; do
    capture "$profile-$name" cargo test --locked -p tria-geometry "${flags[@]}" --test r87_area_normal_residual "$name" -- --exact --nocapture --test-threads=1
  done
  for target in r60_base_normals r60_base_normals_legacy; do
    capture "$profile-$target" cargo test --locked -p tria-geometry "${flags[@]}" --test "$target" -- --nocapture --test-threads=1
  done
done
rc=0
node "$here/official.mjs" "$package" "$here/expected.json" >"$raw/official.json" 2>"$raw/official.stderr" || rc=$?
printf '%s\n' "$rc" >"$raw/official.exit"
rc=0
python3 -B "$here/verify-raw.py" "$raw" "$here/expected.json" "$phase" >"$raw/guard.log" 2>&1 || rc=$?
printf '%s\n' "$rc" >"$raw/guard.exit"
cat "$raw/guard.log"
python3 -B -c 'import hashlib,json,pathlib,sys;p=pathlib.Path(sys.argv[1]);d={x.name:{"bytes":len(b),"sha256":hashlib.sha256(b).hexdigest()} for x in p.iterdir() if x.is_file() and x.name!="manifest.json" for b in [x.read_bytes()]};(p/"manifest.json").write_text(json.dumps(d,sort_keys=True,indent=2)+"\n")' "$raw"
exit "$rc"
