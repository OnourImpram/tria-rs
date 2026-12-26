#!/usr/bin/env bash
# Permanent required Linux software-Vulkan capture regression. The two exact
# ignored tests are moved out of broad adapter-tests by the strict caller.
set -euo pipefail
test "$#" = 1
E=$(realpath -m "$1")
H=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
ROOT=$(cd -- "$H/../.." && pwd -P)
cd "$ROOT"
test ! -e "$E"
mkdir -p "$E"
finish() {
    local rc=$?
    trap - EXIT
    printf '%s\n' "$rc" > "$E/wrapper.exit"
    if ! (
        cd "$E"
        find . -type f ! -path ./SHA256SUMS -print0 | sort -z |
            xargs -0 -r sha256sum > SHA256SUMS
    ); then
        rc=1
        printf '%s\n' "$rc" > "$E/wrapper.exit"
    fi
    exit "$rc"
}
trap finish EXIT
# Source identity is current (including a GitHub synthetic merge checkout),
# not the historical R74 helper commit. Frozen fixture/oracle/old receipt
# remain exact until a deliberate reviewed fixture revision.
python3 -B "$H/verify-quality-inputs.py" --self-test > "$E/source-pure.log"
python3 -B "$H/verify-quality-inputs.py" --root "$ROOT" --out "$E/source-before.json"
git rev-parse HEAD HEAD^{tree} > "$E/checkout.txt"
(cd "$H" && sha256sum -c helper-pins.sha256) > "$E/helper-pins.log"
sha256sum -c "$H/fixture-pins.sha256" > "$E/fixture-pins.log"
{ rustc -Vv; cargo -Vv; uname -a; } > "$E/toolchain.log"
mapfile -t icds < <(find /usr/share/vulkan/icd.d -maxdepth 1 -type f -name 'lvp_icd*.json' -print)
test "${#icds[@]}" = 1
# Child-only override; do not alter the broader native/browser adapter lanes.
export WGPU_BACKEND=vulkan VK_ICD_FILENAMES="${icds[0]}" VK_DRIVER_FILES="${icds[0]}"
export XDG_RUNTIME_DIR="$E/xdg"
mkdir -m 700 "$XDG_RUNTIME_DIR"
{
    printf 'WGPU_BACKEND=%s\nVK_ICD_FILENAMES=%s\nVK_DRIVER_FILES=%s\n' \
        "$WGPU_BACKEND" "$VK_ICD_FILENAMES" "$VK_DRIVER_FILES"
    sha256sum "$VK_ICD_FILENAMES"
    dpkg-query -W mesa-vulkan-drivers libvulkan1
} > "$E/adapter.log"
python3 -B "$H/verify-r74-display-capture.py" --self-test > "$E/pure.log"
# Strict caller already runs locked all-feature native tests, populating the
# cache. Retain that feature selection, with no further network resolution.
export CARGO_NET_OFFLINE=true
common=(--locked --offline --manifest-path crates/tria-wgpu/Cargo.toml --all-features)
for profile in debug release; do
    R="$E/$profile"
    mkdir -p "$R"
    flags=()
    if [[ "$profile" == release ]]; then flags=(--release); fi
    L="$R/legacy"
    mkdir -p "$L/raw"
    code=0
    TRIA_R74_CAPTURE_RAW_DIR="$L/raw" cargo test "${common[@]}" "${flags[@]}" \
        --test r74_display_capture_legacy r74_display_capture_legacy_host_copy \
        -- --ignored --exact --nocapture --test-threads=1 > "$L/run.log" 2>&1 || code=$?
    printf '%s\n' "$code" > "$L/run.exit"
    code=0
    cargo check "${common[@]}" "${flags[@]}" --test r74_display_capture_api \
        --message-format=json > "$R/api.jsonl" 2> "$R/api.stderr" || code=$?
    printf '%s\n' "$code" > "$R/api.exit"
    D="$R/desired"
    mkdir -p "$D/raw"
    code=0
    TRIA_R74_CAPTURE_RAW_DIR="$D/raw" cargo test "${common[@]}" "${flags[@]}" \
        --test r74_display_capture_desired r74_display_capture_direct_monitor_and_atomic_rejections \
        -- --ignored --exact --nocapture --test-threads=1 > "$D/run.log" 2>&1 || code=$?
    printf '%s\n' "$code" > "$D/run.exit"
done
rc=0
python3 -B "$H/verify-r74-display-capture.py" --mode corrected --root "$E" \
    --old-receipt "$H/old-actual-joined.json" --out "$E/joined.json" > "$E/guard.log" 2>&1 || rc=$?
printf '%s\n' "$rc" > "$E/guard.exit"
cat "$E/guard.log"
test "$rc" = 0
python3 -B "$H/verify-quality-inputs.py" --root "$ROOT" --out "$E/source-after.json"
cmp "$E/source-before.json" "$E/source-after.json"
