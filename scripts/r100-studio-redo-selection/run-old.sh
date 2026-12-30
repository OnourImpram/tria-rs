#!/usr/bin/env bash
# Existing provider-host checkout holds frozen tests. T is a sole-parent
# unpublished accepted-main test-only commit; B is untouched accepted main.
set -euo pipefail
if [[ $# != 5 ]]; then echo "usage: $0 HOST_ROOT TEST_ROOT ACCEPTED_ROOT ORIGINAL_TARGETED_DIAG_ZIP OUTPUT_DIR" >&2; exit 2; fi
H="$(realpath "$1")"; T="$(realpath "$2")"; B="$(realpath "$3")"; Z="$(realpath "$4")"; O="$(realpath -m "$5")"
[[ ! -e "$O" ]]; mkdir -p "$O/native-raw"
S="$H/scripts/r100-studio-redo-selection"
python3 -B "$S/prepare-old.py" --accepted-root "$B" --host-root "$H" --test-root "$T" --archive "$Z" --output "$O/old-build" >"$O/prepare.stdout" 2>"$O/prepare.stderr"
# Shared target compiles the native test executable once. Re-use the same
# exact manifest, features, profile and CARGO_TARGET_DIR for all three calls.
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$RUNNER_TEMP/r100-studio-native-target}"
manifest="$T/apps/studio/Cargo.toml"
method_prefix=r100_redo_selection_tests
cd "$T"
unset TRIA_R100_STUDIO_NATIVE_EVIDENCE
ref="${method_prefix}::r100_native_existing_redo_selection_reference_and_raw_observation"
ret="${method_prefix}::r100_native_retained_sibling_and_authored_visibility_controls"
red="${method_prefix}::r100_native_desired_redo_reconciles_selected_root_and_descendant"
TRIA_R100_STUDIO_NATIVE_EVIDENCE="$O/native-raw" cargo test --locked --manifest-path "$manifest" --lib "$ref" -- --exact --nocapture --test-threads=1 >"$O/native-reference.log" 2>&1
cargo test --locked --manifest-path "$manifest" --lib "$ret" -- --exact --nocapture --test-threads=1 >"$O/native-retained.log" 2>&1
set +e
cargo test --locked --manifest-path "$manifest" --lib "$red" -- --exact --nocapture --test-threads=1 >"$O/native-desired.log" 2>&1
x=$?
set -e; printf '%s\n' "$x" >"$O/native-desired.exit"; [[ "$x" = 101 ]]
grep -Fq 'R100_REDO_STALE_SELECTION:' "$O/native-desired.log"
# Use original accepted HTML and WASM, never a test-source build.
cd "$H"
set +e
TRIA_R100_PROOF_HOST="$H" node "$S/browser.cjs" "$T" "$B" "$O/old-build/pages" "$O/old-build/studio.build.json" "$O/old-build/origin.json" "$O/browser-raw" >"$O/browser.json" 2>"$O/browser.stderr"
x=$?
set -e; printf '%s\n' "$x" >"$O/browser.exit"; [[ "$x" = 1 ]]
[[ ! -s "$O/browser.stderr" ]]
origin_sha="$(sha256sum "$O/old-build/origin.json" | cut -d' ' -f1)"
python3 -B "$S/verify.py" --expect old --raw "$O/browser.json" --runner-exit "$O/browser.exit" --test-source "$T" --build-source "$B" --host-source "$H" --pages "$O/old-build/pages" --binding "$O/old-build/studio.build.json" --origin "$O/old-build/origin.json" --expected-origin-sha "$origin_sha" --expected-host "$O/old-build/expected-host.json" --evidence "$O/browser-raw" --native-evidence "$O/native-raw" --native-reference-log "$O/native-reference.log" --native-retained-log "$O/native-retained.log" --native-desired-log "$O/native-desired.log" --native-desired-exit "$O/native-desired.exit" >"$O/receipt.json" 2>"$O/verify.stderr"
[[ ! -s "$O/verify.stderr" ]]; echo 'R100 Studio exact unchanged-main old-red + retained positives independently accepted.'
