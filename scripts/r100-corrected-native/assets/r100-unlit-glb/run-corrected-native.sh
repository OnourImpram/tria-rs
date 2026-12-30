#!/usr/bin/env bash
# Isolated native corrected lane after applying product, V2 frozen tests and
# temporary corrected observer. No compilation of Web or any other lane.
set -euo pipefail
SRC=$(realpath "$1"); E=$(realpath -m "$2"); OLD=$(realpath "$3")
HELPER=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$E"
cd "$SRC"
test -z "$(git status --porcelain --untracked-files=no)"
test "$(sha256sum "$OLD" | cut -d ' ' -f1)" = b1623774cfbe6d6466473c2f38d017c7f23e988098f369a3f19bcd7410d834f6
test "$(sha256sum crates/tria/tests/r100_unlit_glb.rs | cut -d ' ' -f1)" = 7e108b19aff4d6ceb0e8333b161da1657a8f8a7dd183c3235ae47fd969991f11
test "$(sha256sum crates/tria/tests/r100_unlit_glb_corrected.rs | cut -d ' ' -f1)" = b8124e8113885f49c0c71a2d4182a76aa4ac55a9f7db3901c3f6d85fc0c33257
test "$(sha256sum crates/tria/src/export.rs | cut -d ' ' -f1)" = "${TRIA_R100_EXPECTED_EXPORTER_SHA:-0621920ea38078eeffd0260f45b39d1298ce194f0613f54a0856bb18f9c88446}"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$E/host.txt"
rustc --version --verbose > "$E/rustc.txt"
cargo --version --verbose > "$E/cargo.txt"
capture(){
    local label=$1
    shift
    test ! -e "$label.exit"
    printf '%q ' "$@" > "$label.command"; printf '\n' >> "$label.command"
    set +e
    "$@" > "$label.stdout" 2> "$label.stderr"
    local rc=$?
    set -e
    printf '%s\n' "$rc" > "$label.exit"
    test "$rc" = 0
}
for profile in debug release; do
    p="$E/$profile"
    mkdir -p "$p/raw"
    flags=()
    if [[ "$profile" = release ]]; then flags+=(--release); fi
    capture "$p/observer" env TRIA_R100_UNLIT_RAW="$p/raw" cargo test --locked "${flags[@]}" -p tria --no-default-features --test r100_unlit_glb_corrected -- --nocapture --test-threads=1
    capture "$p/desired-no-assets" cargo test --locked "${flags[@]}" -p tria --no-default-features --test r100_unlit_glb -- --nocapture --test-threads=1
    capture "$p/desired-assets" cargo test --locked "${flags[@]}" -p tria --test r100_unlit_glb -- --nocapture --test-threads=1
done
test -z "$(git status --porcelain --untracked-files=no)"
python3 "$HELPER/verify-native-corrected.py" --old-archive "$OLD" --corrected "$E" > "$E/corrected-native-verified.json"
