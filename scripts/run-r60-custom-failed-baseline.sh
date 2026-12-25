#!/usr/bin/env bash
# R60 test-only genuine native software Vulkan baseline. No product writes.
set -euo pipefail
E=${1:?fresh evidence directory}
mkdir -p "$E"; E=$(realpath "$E")
test ! -e "$E/raw"
export WGPU_BACKEND=vulkan MESA_SHADER_CACHE_DISABLE=true
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" -eq 1
export VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="${RUNNER_TEMP:?}/tria-r60-gpu-xdg"
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
export CARGO_TARGET_DIR="${RUNNER_TEMP:?}/tria-r60-gpu-baseline-target"
export CARGO_INCREMENTAL=0 CARGO_BUILD_JOBS=2 CARGO_PROFILE_DEV_DEBUG=0 CARGO_PROFILE_TEST_DEBUG=0
printf '%s\n' "$VK_ICD_FILENAMES" > "$E/vulkan-icd-path.txt"
sha256sum "$VK_ICD_FILENAMES" > "$E/vulkan-icd.sha256"
cat "$VK_ICD_FILENAMES" > "$E/vulkan-icd.json"
rustc +1.101.0 -Vv > "$E/rustc.txt"
cargo +1.101.0 -V > "$E/cargo.txt"
uname -a > "$E/kernel.txt"
printf '%s  %s\n' 'a96624461afcd82318ee918f043e80cdaa3155692bce403e0dcf2a501d0a52a7' scripts/verify-r60-custom-failed-retention.py | sha256sum -c -
G=crates/tria-wgpu/Cargo.toml
set +e
cargo +1.101.0 fetch --locked --manifest-path "$G" --target x86_64-unknown-linux-gnu > "$E/fetch.log" 2>&1
rc=$?
set -e
printf '%s\n' "$rc" > "$E/fetch.exit"
test "$rc" -eq 0
set +e
TRIA_R60_CUSTOM_RAW="$E/raw" cargo +1.101.0 test --locked --offline --manifest-path "$G" --lib gpu::r59_custom_pipeline_retention_tests::r60_actual_failed_custom_programs_do_not_accumulate -- --ignored --exact --nocapture --test-threads=1 > "$E/actual.log" 2>&1
rc=$?
set -e
printf '%s\n' "$rc" > "$E/actual.exit"
tail -20 "$E/actual.log" || true
case "$rc" in
    101) expect=red;;
    0) expect=green;;
    *) printf 'R60_BASELINE_INCONCLUSIVE actual_exit=%s\n' "$rc" > "$E/terminal.txt"; exit 1;;
esac
# A Cargo 101 alone is never red: exact actual errors, ordered complete
# render controls, raw files and sole terminal assertion must independently pass.
set +e
python3 -B scripts/verify-r60-custom-failed-retention.py --raw "$E/raw" --log "$E/actual.log" --exit-file "$E/actual.exit" --expect "$expect" --out "$E/verified.json" > "$E/guard.log" 2>&1
guard_rc=$?
set -e
printf '%s\n' "$guard_rc" > "$E/guard.exit"
cat "$E/guard.log"
printf 'R60_BASELINE expected=%s actual_exit=%s guard_exit=%s\n' "$expect" "$rc" "$guard_rc" > "$E/terminal.txt"
test "$guard_rc" -eq 0
