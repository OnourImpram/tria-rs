#!/usr/bin/env bash
set -euo pipefail
test "$#" -ge 3 && test "$#" -le 4
M=$1; E=$(realpath -m "$2"); H=$(realpath "$3")
[[ "$M" == old || "$M" == corrected ]]
if [[ "$M" == old ]]; then test "$#" = 3; else test "$#" = 4; OLD=$(realpath "$4"); fi
: "${RUSTUP_TOOLCHAIN:?pinned compiler}"
test ! -e "$E"; mkdir -p "$E"
finish(){ local rc=$?; trap - EXIT; if ! (cd "$E" && find . -type f ! -path ./SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi; exit "$rc"; }
trap finish EXIT
{ rustc -Vv; cargo -Vv; uname -a; } > "$E/toolchain.log"
sha256sum -c "$H/fixture-pins.sha256" > "$E/fixture-pins.log"
(cd "$H" && sha256sum -c helper-pins.sha256) > "$E/helper-pins.log"
python3 -B "$H/verify-r80-depth-offset.py" --self-test > "$E/pure.log"
export CARGO_NET_OFFLINE=true
for profile in debug release; do
  R="$E/$profile"; mkdir -p "$R"; flags=()
  if [[ "$profile" == release ]]; then flags=(--release); fi
  L="$R/legacy"; mkdir -p "$L/raw"; rc=0
  TRIA_R80_DEPTH_OFFSET_RAW="$L/raw" cargo test --locked --offline -p tria-render "${flags[@]}" --test r80_depth_offset_legacy r80_legacy_ordinary_coplanar_depth_and_geometry -- --exact --nocapture --test-threads=1 > "$L/run.log" 2>&1 || rc=$?
  printf '%s\n' "$rc" > "$L/run.exit"
  rc=0
  cargo test --locked --offline -p tria-render "${flags[@]}" --lib raster::r50_cpu_unlit_tests::r50_cpu_unlit_same_path_controls -- --exact --nocapture --test-threads=1 > "$R/alternate.log" 2>&1 || rc=$?
  printf '%s\n' "$rc" > "$R/alternate.exit"
  rc=0
  cargo check --locked --offline -p tria-render "${flags[@]}" --test r80_depth_offset_api --message-format=json > "$R/api.jsonl" 2> "$R/api.stderr" || rc=$?
  printf '%s\n' "$rc" > "$R/api.exit"
  if [[ "$M" == corrected ]]; then
    D="$R/desired"; mkdir -p "$D/raw"; rc=0
    TRIA_R80_DEPTH_OFFSET_RAW="$D/raw" cargo test --locked --offline -p tria-render "${flags[@]}" --test r80_depth_offset_desired r80_desired_polygon_depth_offsets_and_atomic_admission -- --exact --nocapture --test-threads=1 > "$D/run.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$D/run.exit"
  fi
done
args=()
if [[ "$M" == corrected ]]; then args=(--prior "$OLD"); fi
rc=0
python3 -B "$H/verify-r80-depth-offset.py" --mode "$M" --root "$E" "${args[@]}" --out "$E/joined.json" > "$E/guard.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/guard.exit"; cat "$E/guard.log"; test "$rc" = 0
