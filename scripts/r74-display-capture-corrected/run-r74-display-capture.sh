#!/usr/bin/env bash
# Actual selected native Full1 old healthy host-copy and separate compile red.
# Corrected mode additionally executes the new native desired proof.
set -euo pipefail
test "$#" -ge 3 && test "$#" -le 4
mode=$1;E=$(realpath -m "$2");H=$(realpath "$3")
[[ "$mode" = old || "$mode" = corrected ]]
if [[ "$mode" = old ]];then test "$#" = 3;else test "$#" = 4;OLD=$(realpath "$4");fi
test ! -e "$E";mkdir -p "$E"
finish() { local rc=$?;trap - EXIT;if ! (cd "$E" && find . -type f ! -path ./SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS);then rc=1;fi;exit "$rc"; }
trap finish EXIT
: "${GITHUB_SHA:?exact helper source}" "${TRIA_R74_TEST_SOURCE_COMMIT:?exact source}" "${TRIA_R74_TEST_SOURCE_TREE:?exact source tree}"
test "$(git rev-list --parents -n1 HEAD)" = "$GITHUB_SHA $TRIA_R74_TEST_SOURCE_COMMIT"
test "$(git rev-parse 'HEAD~1^{tree}')" = "$TRIA_R74_TEST_SOURCE_TREE"
test -z "$(git status --porcelain --untracked-files=no)"
test "$(rustc +1.101.0 -V)" = "rustc 1.101.0 (4fe83d837 2026-12-22)"
if [[ "$mode" = old ]];then
 test "$(git rev-list --parents -n1 HEAD^)" = "$TRIA_R74_TEST_SOURCE_COMMIT 5e122ade9efb7abe5ef9bd2a938e724250654223"
 test "$(git rev-parse 'HEAD~2^{tree}')" = "8d645586dd5270f3a0ac2424be136fc445060fb7"
 sha256sum -c "$H/source-pins-old.sha256" > "$E/source-pins-old.log"
fi
git log -3 --format='%H %T %P' > "$E/checkout.txt"
{ rustc +1.101.0 -Vv;cargo +1.101.0 -V;uname -a; } > "$E/toolchain.log"
sha256sum -c "$H/fixture-pins.sha256" > "$E/fixture-pins.log"
(cd "$H" && sha256sum -c helper-pins.sha256) > "$E/helper-pins.log"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" = 1
export WGPU_BACKEND=vulkan VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$E/xdg";mkdir -m 700 "$XDG_RUNTIME_DIR"
{ printf 'WGPU_BACKEND=%s\nVK_ICD_FILENAMES=%s\n' "$WGPU_BACKEND" "$VK_ICD_FILENAMES";sha256sum "$VK_ICD_FILENAMES";dpkg-query -W mesa-vulkan-drivers libvulkan1; } > "$E/adapter.log"
python3 -B "$H/verify-r74-display-capture.py" --self-test > "$E/pure.log"
for profile in debug release;do
 R="$E/$profile";mkdir -p "$R";flags=();[[ "$profile" = release ]] && flags=(--release)
 L="$R/legacy";mkdir -p "$L/raw";code=0
 TRIA_R74_CAPTURE_RAW_DIR="$L/raw" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml "${flags[@]}" --test r74_display_capture_legacy r74_display_capture_legacy_host_copy -- --ignored --exact --nocapture --test-threads=1 > "$L/run.log" 2>&1 || code=$?
 printf '%s\n' "$code" > "$L/run.exit"
 code=0
 cargo +1.101.0 check --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml "${flags[@]}" --test r74_display_capture_api --message-format=json > "$R/api.jsonl" 2> "$R/api.stderr" || code=$?
 printf '%s\n' "$code" > "$R/api.exit"
 if [[ "$mode" = corrected ]];then
  D="$R/desired";mkdir -p "$D/raw";code=0
  TRIA_R74_CAPTURE_RAW_DIR="$D/raw" cargo +1.101.0 test --locked --offline --manifest-path crates/tria-wgpu/Cargo.toml "${flags[@]}" --test r74_display_capture_desired r74_display_capture_direct_monitor_and_atomic_rejections -- --ignored --exact --nocapture --test-threads=1 > "$D/run.log" 2>&1 || code=$?
  printf '%s\n' "$code" > "$D/run.exit"
 fi
done
args=();[[ "$mode" = corrected ]] && args=(--old-receipt "$OLD")
rc=0
python3 -B "$H/verify-r74-display-capture.py" --mode "$mode" --root "$E" "${args[@]}" --out "$E/joined.json" > "$E/guard.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/guard.exit"
test "$rc" = 0
