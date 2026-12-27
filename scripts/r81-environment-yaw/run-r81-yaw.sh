#!/usr/bin/env bash
# Owner-scoped actual old / corrected native evidence. Kept outside product source.
set -euo pipefail
PHASE="$1"; E="$(realpath -m "$2")"; H="$(realpath "$3")"
[[ "$PHASE" = old || "$PHASE" = corrected ]]
[[ ! -e "$E" || -z "$(ls -A "$E")" ]]
mkdir -p "$E"
finish() {
    local rc=$?
    trap - EXIT
    if ! (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi
    exit "$rc"
}
trap finish EXIT
export RUSTUP_TOOLCHAIN=1.101.0
rustc -Vv > "$E/rustc.log"
cargo -V > "$E/cargo.log"
grep -Fx 'release: 1.101.0' "$E/rustc.log"
python3 -B "$H/verify-r81-yaw.py" --self-test > "$E/oracle-self-test.json"
capture() {
    local folder="$1" kind="$2" rc=0
    shift 2
    "$@" > "$folder/$kind.log" 2>&1 || rc=$?
    printf '%s\n' "$rc" > "$folder/$kind.exit"
    cat "$folder/$kind.log"
}
for profile in debug release; do
    P="$E/$profile"
    mkdir -p "$P/raw" "$P/r56" "$P/r61"
    cmd=(cargo test --locked -p tria-render)
    if [[ "$profile" = release ]]; then cmd+=(--release); fi
    capture "$P" legacy env TRIA_R81_ENV_YAW_RAW="$P/raw" "${cmd[@]}" --test r81_environment_yaw_legacy -- --exact r81_legacy_independent_environment_authoring_controls --nocapture --test-threads=1
    capture "$P" r56 env TRIA_R56_CPU_EVIDENCE="$P/r56" "${cmd[@]}" --test r56_environment_background -- --exact r56_cpu_independent_hdr_background --nocapture --test-threads=1
    capture "$P" r61 env TRIA_R61_HDR_SUBVIEW_EVIDENCE="$P/r61" "${cmd[@]}" --test r61_hdr_offaxis_cpu -- --exact r61_cpu_hdr_offaxis_subviews --nocapture --test-threads=1
    capture "$P" api "${cmd[@]}" --test r81_environment_yaw_api --no-run
    if [[ "$PHASE" = corrected ]]; then
        capture "$P" desired env TRIA_R81_ENV_YAW_RAW="$P/raw" "${cmd[@]}" --test r81_environment_yaw_desired -- --exact r81_desired_independent_yaw_and_atomic_admission --nocapture --test-threads=1
    fi
done
args=(--phase "$PHASE" --evidence "$E")
if [[ "$PHASE" = corrected ]]; then
    args+=(--old-receipt "$H/admitted-old-joined.json" --old-sha "$R81_OLD_JOINED_SHA")
fi
python3 -B "$H/verify-r81-yaw.py" "${args[@]}" > "$E/joined.json"
cat "$E/joined.json"
