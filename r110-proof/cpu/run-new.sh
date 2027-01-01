#!/usr/bin/env bash
set -euo pipefail
# Arguments: exact isolated test-only lane checkout, fresh output path.
lane="$(realpath "$1")"
out="$(realpath -m "$2")"
here="$(cd "$(dirname "$0")" && pwd)"
test ! -e "$out"
test "$(sha256sum "$lane/crates/tria-render/src/raster.rs" | cut -d' ' -f1)" = 628e6837ee72c6c941b19c9cd386c18f49b93889703a09eedb8dbb2d43941be1
test "$(sha256sum "$lane/crates/tria-render/src/r110_raw_point_rest_stream_tests.rs" | cut -d' ' -f1)" = 2fd89649ef4d9408c928774f0d6e138b14e818aeb6daa011358a6c33b9acf932
mkdir -p "$out"
cd "$lane"
test "$(git rev-parse HEAD^)" = 268f35794147bcc4b288dacc5303aee5c48ebc65
test "$(git rev-parse HEAD^{tree})" = 3faa7ac5ea2e659a2f2d79de7930a6342dd045e7
git rev-parse HEAD HEAD^{tree} HEAD^ > "$out/source.txt"
git status --porcelain > "$out/source-status.txt"
test ! -s "$out/source-status.txt"
for profile in debug release; do
    d="$out/$profile"
    mkdir -p "$d/raw"
    mode=()
    if [[ "$profile" = release ]]; then mode=(--release); fi
    for kind in healthy target; do
        if [[ "$kind" = healthy ]]; then
            test_name=healthy_dormant_and_posed_raw_points_retain_legacy_path
        else
            test_name=dense_raw_points_do_not_allocate_deformation_tuples
        fi
        set +e
        TRIA_R110_RAW_POINT_REST_RAW="$d/raw" cargo test --locked -p tria-render --lib "${mode[@]}" "raster::r110_raw_point_rest_stream_tests::$test_name" -- --exact --nocapture --test-threads=1 > "$d/$kind.log" 2>&1
        rc=$?
        set -e
        printf '%s\n' "$rc" > "$d/$kind.exit"
    done
done
python3 -B "$here/verify-old.py" --phase new --evidence "$out" > "$out/receipt.json"
find "$out" -type f -print0 | sort -z | xargs -0 sha256sum
