#!/usr/bin/env bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 CARGO_TERM_COLOR=never
here=scripts/r99-local-light-list-old
out="${1:?artifact destination}"
official="${2:?one actual shared three source tar}"
rootreceipt="${3:?verified root source receipt}"
test ! -e "$out"
mkdir -p "$out/captures/debug" "$out/captures/release" "$out/raw/debug/current" "$out/raw/release/current" "$out/raw/debug/retained" "$out/raw/release/retained"
test -s "$rootreceipt"
cp "$rootreceipt" "$out/root-source.txt"
sha256sum -c "$here/helper-pins.sha256"
python -B "$here/verify-source.py" > "$out/source-before.json"
python -B "$here/raw_guard.py" --official "$official" > "$out/official.json"
python -B "$here/raw_guard.py" --oracle > "$out/oracle-actual.json"
cmp "$here/expected.json" "$out/oracle-actual.json"
cp "$here/source-pins.json" "$out/bound-source-pins.json"
for n in base-source.sha256 canonical-source.sha256 helper-pins.sha256 fixture-pins.json prior-r98-identity.json prior-r98-compact.json.gz expected.json; do
    cp "$here/$n" "$out/$n"
done
python -B - "$out/host.json" <<'PY'
import json,os,sys
fields=["GITHUB_JOB","GITHUB_RUN_ATTEMPT","GITHUB_RUN_ID","GITHUB_SHA","RUNNER_ARCH","RUNNER_OS","GITHUB_WORKSPACE","RUNNER_TEMP","CARGO_TARGET_DIR"]
with open(sys.argv[1],"w",encoding="utf-8")as f:json.dump({k:os.environ[k]for k in fields},f,sort_keys=True,indent=2);f.write("\n")
PY
: > "$out/commands.tsv"
capture() {
    local label="$1"; shift
    printf '%s\t%s\n' "$label" "$*" >> "$out/commands.tsv"
    local rc=0
    "$@" > "$out/captures/$label.stdout" 2> "$out/captures/$label.stderr" || rc=$?
    printf '%s\n' "$rc" > "$out/captures/$label.exit"
    printf 'R99_CAPTURE %s exit=%s\n' "$label" "$rc"
}
capture fetch cargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml
for profile in debug release; do
    flags=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-render/Cargo.toml)
    if [[ "$profile" == release ]]; then flags+=(--release); fi
    export TRIA_R99_LOCAL_LIGHT_LIST_RAW="$out/raw/$profile/current"
    export TRIA_R98_STATIC_FRUSTUM_RAW="$out/raw/$profile/retained"
    capture "$profile/api" "${flags[@]}" --test r99_local_light_list_api --no-run --message-format=json
    capture "$profile/legacy" "${flags[@]}" --test r99_local_light_list_legacy -- r99_local_light_list_legacy_observation --exact --show-output --test-threads=1
    capture "$profile/trace" "${flags[@]}" --lib -- raster::r99_local_light_list_tests::r99_local_light_list_old_trace --exact --show-output --test-threads=1
    capture "$profile/fan" "${flags[@]}" --lib -- raster::r99_local_light_list_tests::r99_local_light_list_clip_fan_actual --exact --show-output --test-threads=1
    capture "$profile/margin" "${flags[@]}" --lib -- raster::r99_local_light_list_tests::r99_local_light_list_represented_margin_actual --exact --show-output --test-threads=1
    capture "$profile/unusual" "${flags[@]}" --lib -- raster::r99_local_light_list_tests::r99_local_light_list_unusual_spot_observation --exact --show-output --test-threads=1
    capture "$profile/r98-legacy" "${flags[@]}" --test r98_static_frustum_legacy -- r98_static_frustum_legacy_observation --exact --show-output --test-threads=1
    capture "$profile/r98-desired" "${flags[@]}" --test r98_static_frustum_desired -- r98_static_frustum_desired_observation --exact --show-output --test-threads=1
    capture "$profile/r98-work" "${flags[@]}" --lib -- raster::r98_static_frustum_tests::r98_static_frustum_old_screenmesh_observation --exact --show-output --test-threads=1
    capture "$profile/r98-margin" "${flags[@]}" --lib -- raster::r98_static_frustum_tests::r98_static_frustum_corner_margin_observation --exact --show-output --test-threads=1
done
python -B "$here/verify-source.py" > "$out/source-after.json"
cmp "$out/source-before.json" "$out/source-after.json"
rc=0
python -B "$here/verify.py" "$out" > "$out/verified.json" || rc=$?
printf '%s\n' "$rc" > "$out/verify.exit"
(
 cd "$out"
 find . -type f ! -name SHA256SUMS -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS
)
cat "$out/verified.json"
exit "$rc"
