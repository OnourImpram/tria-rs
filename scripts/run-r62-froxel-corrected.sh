#!/usr/bin/env bash
# Exact R62 corrected focused lane, no product changes. Root launch only.
set -euo pipefail
E=$(realpath -m "${1:?fresh evidence directory}")
test ! -e "$E"
mkdir -p "$E/raw"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="${RUNNER_TEMP:?}/r62-froxel-corrected-xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
# The common hosted GPU job must already have fetched the exact locked registry.
: "${CARGO_TARGET_DIR:?common isolated job target dir}"
P=(cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --test r62_orthographic_froxel)
capture() {
    local name=$1; shift
    local rc
    set +e
    "$@" > "$E/$name.log" 2>&1
    rc=$?
    set -e
    printf '%s\n' "$rc" > "$E/$name.exit"
    printf 'R62_FROXEL_COMMAND %s exit=%s\n' "$name" "$rc"
    tail -5 "$E/$name.log"
}
capture pure "${P[@]}" orthographic_froxel_parallel_geometry_and_optical_oracle -- --exact --nocapture --test-threads=1
test "$(cat "$E/pure.exit")" = 0
capture actual env TRIA_R62_FROXEL_RAW="$E/raw" "${P[@]}" actual_orthographic_froxel_parallel_directions_and_world_origins -- --ignored --exact --nocapture --test-threads=1
capture guard python3 -B scripts/verify-r62-orthographic-froxel.py --raw "$E/raw" --log "$E/actual.log" --exit-file "$E/actual.exit" --expect green --out "$E/verified.json"
test "$(cat "$E/actual.exit")" = 0
test "$(cat "$E/guard.exit")" = 0
python3 - "$E/verified.json" <<'PY'
import json,sys
r=json.load(open(sys.argv[1]))
assert r["verified"] is True and r["classification"]=="green" and r["actualExit"]==0 and r["redTargets"]==0 and r["rawFiles"]==85
assert [r["modes"][str(m)]["rows"] for m in (0,1,2)]==[27,27,31]
assert [r["modes"][str(m)]["classification"] for m in (0,1,2)]==["guarded_green","guarded_green","healthy_downlevel"]
assert r["modes"]["2"]["fallbackDifferingPixels"]>0
print("R62_FROXEL_PRIMARY_CORRECTED_GUARDED_GREEN")
PY
# Exact complete accepted corrected whole-map reference and guard are immutable helper inputs.
capture parity python3 -B "${TRIA_R62_FROXEL_PARITY_GUARD:?exact helper guard}" --anchors "${TRIA_R62_FROXEL_ACCEPTED_MAP:?exact accepted corrected whole maps}" --current "$E/verified.json" --raw "$E/raw" --out "$E/parity.json"
test "$(cat "$E/parity.exit")" = 0
printf 'R62_FROXEL_RETAINED_ALL_PASS\n'
