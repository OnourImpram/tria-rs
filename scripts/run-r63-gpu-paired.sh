#!/usr/bin/env bash
# Temporary paired native GPU proof. Only immutable literal source worktrees.
set -euo pipefail
ROOT=$(pwd -P)
E=$(realpath -m "${1:?fresh evidence directory}")
test ! -e "$E"
mkdir -p "$(dirname "$E")"; mkdir "$E"
OLD=36eebf264ba67904b12113efe74f791cca8d6d77
OLD_TREE=34d9507e38c164490ead9d058636d822997a3c43
NEW=c68ffdb348b72229adec4704c311289ce072938b
NEW_TREE=cf3a36becbc0ce3f5839aa2890982e8e289ef6a6
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$NEW"
test "$(git rev-parse "$NEW^{tree}")" = "$NEW_TREE"
test "$(git rev-parse "$OLD^{tree}")" = "$OLD_TREE"
test -z "$(git status --porcelain --untracked-files=no)"
# All helper additions and only CI branch exclusion; root sets those exact paths.
git diff --name-status "$NEW" HEAD > "$E/helper-diff.tsv"
python3 - "$E/helper-diff.tsv" <<'PY'
import sys
expected={"M\t.github/workflows/ci.yml","A\t.github/workflows/r63-gpu-paired.yml","A\tscripts/run-r63-gpu-paired.sh","A\tscripts/verify-r63-gpu-paired.py","A\tscripts/r63-gpu-paired-history.json","A\tscripts/verify-r61-hdr-offaxis-subview.py"}
rows=open(sys.argv[1]).read().splitlines()
assert len(rows)==len(expected) and set(rows)==expected
PY
printf 'helper=%s\nhelper_tree=%s\nold=%s\nold_tree=%s\nnew=%s\nnew_tree=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$OLD" "$OLD_TREE" "$NEW" "$NEW_TREE" > "$E/source-pins.txt"
git status --porcelain --untracked-files=no > "$E/helper-status-before.txt"
WO="${RUNNER_TEMP:?}/r63-paired-old-src"
WN="$RUNNER_TEMP/r63-paired-new-src"
TO="$RUNNER_TEMP/r63-paired-old-target"
TN="$RUNNER_TEMP/r63-paired-new-target"
for p in "$WO" "$WN" "$TO" "$TN"; do test ! -e "$p"; done
git worktree add --detach "$WO" "$OLD"
git worktree add --detach "$WN" "$NEW"
test "$(git -C "$WO" rev-parse HEAD^{tree})" = "$OLD_TREE"
test "$(git -C "$WN" rev-parse HEAD^{tree})" = "$NEW_TREE"
TAA=crates/tria-wgpu/tests/r63_taa_previous_clip.rs
for arm in old new; do
    W="$WO"; [[ "$arm" == old ]] || W="$WN"
    mkdir "$E/$arm"
    git -C "$W" status --porcelain --untracked-files=no > "$E/$arm/status-before.txt"
    test ! -s "$E/$arm/status-before.txt"
    for f in crates/tria-wgpu/Cargo.lock crates/tria-wgpu/shaders/advanced_v6.wgsl crates/tria-wgpu/tests/r61_hdr_offaxis_gpu.rs crates/tria-wgpu/tests/r62_orthographic_froxel.rs "$TAA" rustfmt.toml scripts/verify-r62-orthographic-froxel.py scripts/verify-r63-taa-previous-clip.py; do
        h=$(sha256sum "$W/$f"); printf '%s  %s/%s\n' "${h%% *}" "$arm" "$f"
    done
done > "$E/fixture-files.sha256"
# The old source is never overlaid or formatted in-place; only emit a preview.
rustfmt +1.101.0 --edition 2024 --config-path "$WO/rustfmt.toml" --emit stdout < "$WO/$TAA" > "$E/old-taa-normalized.rs"
cmp "$E/old-taa-normalized.rs" "$WN/$TAA"
cmp "$WO/crates/tria-wgpu/Cargo.lock" "$WN/crates/tria-wgpu/Cargo.lock"
cmp "$WO/crates/tria-wgpu/tests/r61_hdr_offaxis_gpu.rs" "$WN/crates/tria-wgpu/tests/r61_hdr_offaxis_gpu.rs"
cmp "$WO/crates/tria-wgpu/tests/r62_orthographic_froxel.rs" "$WN/crates/tria-wgpu/tests/r62_orthographic_froxel.rs"
cmp "$WO/scripts/verify-r62-orthographic-froxel.py" "$WN/scripts/verify-r62-orthographic-froxel.py"
cmp "$WO/scripts/verify-r63-taa-previous-clip.py" "$WN/scripts/verify-r63-taa-previous-clip.py"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r63-gpu-paired-xdg"
mkdir -m700 "$XDG_RUNTIME_DIR"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
cp "$VK_ICD_FILENAMES" "$E/vulkan-icd.json"
printf '%s\n' "$VK_ICD_FILENAMES" > "$E/vulkan-icd-path.txt"
rustc +1.101.0 -Vv > "$E/rustc.txt"
cargo +1.101.0 -V > "$E/cargo.txt"
dpkg-query -W mesa-vulkan-drivers libvulkan1 libgl1-mesa-dri > "$E/mesa-packages.txt"
capture() {
    local base=$1; shift; local rc
    set +e; "$@" > "$base.log" 2>&1;rc=$?;set -e
    printf '%s\n' "$rc" > "$base.exit"
    printf 'R63_PAIRED_COMMAND %s exit=%s\n' "${base#"$E/"}" "$rc"
    tail -4 "$base.log" || true
}
capture "$E/fetch" cargo +1.101.0 fetch --locked --manifest-path "$WO/crates/tria-wgpu/Cargo.toml" --target x86_64-unknown-linux-gnu
test "$(cat "$E/fetch.exit")" = 0
run_arm() {
    local arm=$1 W=$2 TARGET=$3 expectation=$4
    local D="$E/$arm"
    export CARGO_TARGET_DIR="$TARGET"
    cd "$W"
    test -z "$(git status --porcelain --untracked-files=no)"
    local -a P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml)
    mkdir -p "$D/hdr/raw" "$D/froxel/raw" "$D/taa/raw"
    capture "$D/hdr/actual" env TRIA_R61_HDR_SUBVIEW_EVIDENCE="$D/hdr/raw" "${P[@]}" --test r61_hdr_offaxis_gpu r61_gpu_hdr_offaxis_subviews -- --ignored --exact --nocapture --test-threads=1
    capture "$D/hdr/primary" python3 -B "$ROOT/scripts/verify-r61-hdr-offaxis-subview.py" --backend gpu --phase corrected --log "$D/hdr/actual.log" --exit "$D/hdr/actual.exit" --raw "$D/hdr/raw" --receipt "$D/hdr/primary.json"
    capture "$D/froxel/pure" "${P[@]}" --test r62_orthographic_froxel orthographic_froxel_parallel_geometry_and_optical_oracle -- --exact --nocapture --test-threads=1
    capture "$D/froxel/actual" env TRIA_R62_FROXEL_RAW="$D/froxel/raw" "${P[@]}" --test r62_orthographic_froxel actual_orthographic_froxel_parallel_directions_and_world_origins -- --ignored --exact --nocapture --test-threads=1
    capture "$D/froxel/primary" python3 -B "$ROOT/scripts/verify-r62-orthographic-froxel.py" --raw "$D/froxel/raw" --log "$D/froxel/actual.log" --exit-file "$D/froxel/actual.exit" --expect green --out "$D/froxel/primary.json"
    capture "$D/taa/pure" "${P[@]}" --test r63_taa_previous_clip taa_previous_clip_depth_and_projected_stripe_oracle -- --exact --nocapture --test-threads=1
    capture "$D/taa/actual" env TRIA_R63_TAA_RAW="$D/taa/raw" "${P[@]}" --test r63_taa_previous_clip actual_taa_rejects_static_points_outside_previous_depth_clip -- --ignored --exact --nocapture --test-threads=1
    capture "$D/taa/primary" python3 -B "$ROOT/scripts/verify-r63-taa-previous-clip.py" --raw "$D/taa/raw" --log "$D/taa/actual.log" --exit-file "$D/taa/actual.exit" --pure-log "$D/taa/pure.log" --pure-exit "$D/taa/pure.exit" --expect "$expectation" --out "$D/taa/primary.json"
    git status --porcelain --untracked-files=no > "$D/status-after.txt"
    test ! -s "$D/status-after.txt"
    cd "$ROOT"
}
run_arm old "$WO" "$TO" red
run_arm new "$WN" "$TN" green
capture "$E/pair" python3 -B "$ROOT/scripts/verify-r63-gpu-paired.py" --root "$E" --history "$ROOT/scripts/r63-gpu-paired-history.json" --out "$E/pair.json"
git status --porcelain --untracked-files=no > "$E/helper-status-after.txt"
test ! -s "$E/helper-status-after.txt"
test "$(cat "$E/pair.exit")" = 0
