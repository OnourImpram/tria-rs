#!/usr/bin/env bash
# R85 native corrected current-host proof, no test/source/runtime overlay.
set -euo pipefail
export RUSTUP_TOOLCHAIN=1.101.0 WGPU_BACKEND=vulkan LIBGL_ALWAYS_SOFTWARE=1
p=scripts/r85-gpu-ibl-yaw-corrected
out="${GITHUB_WORKSPACE:?}/dist/r85-gpu-ibl-yaw-corrected"
prior="${RUNNER_TEMP:?}/r85-gpu-ibl-yaw-immutable-old"
test ! -e "$out"
mkdir -p "$out"/{legacy,desired,r83,r84}
trap 'code=$?; trap - EXIT; printf "%s\n" "$code" > "$out/runner.status"; (cd "$out" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS); exit "$code"' EXIT
run() {
  local name="$1"; shift
  local code=0
  "$@" > "$out/$name.log" 2>&1 || code=$?
  printf '%s\n' "$code" > "$out/$name.status"
  cat "$out/$name.log"
}
# Complete source closure proof before any compilation; current helper
# checkout is immutable and the root guard already checks every helper byte.
python3 "$p/verify-source.py" "$p/source.sha256" > "$out/source-check.json"
base64 -d "$p/prior-pins.json.gz.b64" | gzip -dc > "$out/prior-pins.json"
run prior python3 "$p/verify-prior.py" "$prior" "$out" "$out/prior-pins.json"
test "$(cat "$out/prior.status")" = 0
run prior-replay python3 "$p/verify.py" --lane old-red --raw "$prior/raw" --log "$prior/runtime.log" --compile "$prior/compile.log" --out "$out/prior-replay.json"
test "$(cat "$out/prior-replay.status")" = 0
# Exactly one genuine regular Mesa-owned lavapipe ICD, never a hardware claim.
find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print | LC_ALL=C sort > "$out/icd-candidates.txt"
mapfile -t icds < "$out/icd-candidates.txt"
test "${#icds[@]}" -eq 1
icd="${icds[0]}"
test -f "$icd"; test ! -L "$icd"
dpkg-query -S "$icd" > "$out/icd-owner.txt"
owner="$(cat "$out/icd-owner.txt")"
case "$owner" in
  "mesa-vulkan-drivers:amd64: $icd"|"mesa-vulkan-drivers: $icd") ;;
  *) printf 'Unexpected lavapipe package ownership\n' >&2; exit 1 ;;
esac
sha256sum "$icd" > "$out/icd.sha256"
export VK_ICD_FILENAMES="$icd" VK_DRIVER_FILES="$icd"
export XDG_RUNTIME_DIR="$RUNNER_TEMP/r85-ibl-yaw-corrected-xdg"
mkdir -p "$XDG_RUNTIME_DIR"; chmod 700 "$XDG_RUNTIME_DIR"
{
  printf 'ICD=%s\nVK_DRIVER_FILES=%s\n' "$VK_ICD_FILENAMES" "$VK_DRIVER_FILES"
  sha256sum "$icd"
  rustc -Vv
  cargo -V
  uname -a
  dpkg-query -W mesa-vulkan-drivers libvulkan1 vulkan-tools
  vulkaninfo --summary
} > "$out/environment.log" 2>&1
printf '0\n' > "$out/preflight.status"
cargo_gpu=(cargo test --locked --manifest-path crates/tria-wgpu/Cargo.toml)
# One target and separately launched actual test cases, deliberately not the
# whole GPU suite (ordinary final CI retains its own full native gates).
run private "${cargo_gpu[@]}" --lib ibl::r85_strict_ibl_trust_requires_originating_completed_write -- --exact --nocapture --test-threads=1
run legacy env -u TRIA_R85_EXPECT_OLD_RED TRIA_R85_GPU_IBL_EVIDENCE="$out/legacy" "${cargo_gpu[@]}" --lib gpu::r85_ibl_yaw_legacy::r85_actual_ibl_yaw_legacy -- --ignored --exact --nocapture --test-threads=1
run desired env -u TRIA_R85_EXPECT_OLD_RED TRIA_R85_GPU_IBL_EVIDENCE="$out/desired" "${cargo_gpu[@]}" --lib gpu::r85_ibl_yaw_desired::r85_actual_ibl_yaw_desired -- --ignored --exact --nocapture --test-threads=1
run r83 env TRIA_R83_GPU_YAW_EVIDENCE="$out/r83" "${cargo_gpu[@]}" --lib gpu::r83_background_yaw_tests::r83_actual_environment_background_yaw -- --ignored --exact --nocapture --test-threads=1
run r84 env -u TRIA_R84_GPU_ADDITIVE_EXPECT_OLD_RED TRIA_R84_GPU_ADDITIVE_EVIDENCE="$out/r84" "${cargo_gpu[@]}" --test r84_gpu_additive_blend_desired -- --ignored --exact r84_gpu_additive_blend_desired --nocapture --test-threads=1
for name in private legacy desired r83 r84; do test "$(cat "$out/$name.status")" = 0; done
run legacy-guard python3 "$p/verify.py" --lane legacy --raw "$out/legacy" --log "$out/legacy.log" --prior "$prior/raw" --out "$out/legacy-verified.json"
run desired-guard python3 "$p/verify.py" --lane desired --raw "$out/desired" --log "$out/desired.log" --prior "$out/legacy" --out "$out/desired-verified.json"
for name in legacy-guard desired-guard; do test "$(cat "$out/$name.status")" = 0; done
run adjacent-guard python3 "$p/verify-adjacent.py" "$out" "$out/prior-pins.json"
test "$(cat "$out/adjacent-guard.status")" = 0
python3 "$p/verify-source.py" "$p/source.sha256" > "$out/restored-source-check.json"
cmp "$out/source-check.json" "$out/restored-source-check.json"
# Aggregate before artifact upload, then final workflow join independently
# requires every status, output/raw digest, exact manifest and both step outcomes.
python3 "$p/join.py" "$out" --before-upload > "$out/verified.json"
echo 'R85_GPU_IBL_YAW_CORRECTED_PASS primary=424 changed=60 retained=364 legacy=424 typed=73 adjacent=459 private=1'
