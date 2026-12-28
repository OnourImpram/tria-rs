#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_TOOLCHAIN=1.101.0 CARGO_TERM_COLOR=never RUST_BACKTRACE=0
p=scripts/r84-clearcoat-map-corrected
proof="$(pwd)/dist/r84-clearcoat-map-corrected"
test ! -e "$proof"
mkdir -p "$proof"
finish() {
    local rc=$?
    trap - EXIT
    printf '%s\n' "$rc" > "$proof/wrapper.exit"
    if ! (cd "$proof" && find . -type f ! -path './SHA256SUMS' -print0 | sort -z | xargs -0 sha256sum > SHA256SUMS); then rc=1; fi
    exit "$rc"
}
trap finish EXIT
test "$(git show -s --format=%P HEAD)" = "482d53d408cb14264d4c13002472ff3fbb190a06"
test "$(git rev-parse 482d53d408cb14264d4c13002472ff3fbb190a06^{tree})" = "e81ebc4cdd71357f87b2dcc2f0272f2741d2d6d3"
test "$(git show -s --format=%P 482d53d408cb14264d4c13002472ff3fbb190a06)" = "f4789ffef19ba399c284bdb5b9143784939ddf5e"
test "$(git rev-parse f4789ffef19ba399c284bdb5b9143784939ddf5e^{tree})" = "4d604e0eba06780f1c06c055c326da1ab82c2b73"
test "$(git show -s --format=%P f4789ffef19ba399c284bdb5b9143784939ddf5e)" = "57328d9d104373bf53cea3f48830eca9db2cde8d"
test "$(git rev-parse 57328d9d104373bf53cea3f48830eca9db2cde8d^{tree})" = "ae159b9e72c07061b1be49dc5975a87134db42ee"
test "$(git show -s --format=%P 57328d9d104373bf53cea3f48830eca9db2cde8d)" = "d47f6d9bacf63c297c522d0e72d538dd67d7a82f"
test "$(git rev-parse d47f6d9bacf63c297c522d0e72d538dd67d7a82f^{tree})" = "3275c691c041c48e3860846cf98175831ffd4ded"
printf '%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "482d53d408cb14264d4c13002472ff3fbb190a06" "e81ebc4cdd71357f87b2dcc2f0272f2741d2d6d3" "f4789ffef19ba399c284bdb5b9143784939ddf5e" "4d604e0eba06780f1c06c055c326da1ab82c2b73" "57328d9d104373bf53cea3f48830eca9db2cde8d" "ae159b9e72c07061b1be49dc5975a87134db42ee" "d47f6d9bacf63c297c522d0e72d538dd67d7a82f" "3275c691c041c48e3860846cf98175831ffd4ded" > "$proof/source.txt"
sha256sum -c "$p/helper-pins.sha256" | tee "$proof/helper-check.txt"
sha256sum -c "$p/source.sha256" | tee "$proof/source-check.txt"
cp "$p/binding.json" "$p/source-paths.txt" "$p/source.sha256" "$p/helper-pins.sha256" "$proof/"
python3 -B "$p/verify-r84-clearcoat-map.py" --self-test > "$proof/pure-math.json"
cmp "$p/pure-math.json" "$proof/pure-math.json"
rustc -Vv | tee "$proof/rustc.txt"
cargo -Vv | tee "$proof/cargo.txt"
test "$(rustc --version | cut -d ' ' -f 2)" = 1.101.0
rc=0
cargo fetch --locked > "$proof/fetch.stdout" 2> "$proof/fetch.stderr" || rc=$?
printf '%s\n' "$rc" > "$proof/fetch.exit"
cat "$proof/fetch.stdout"; cat "$proof/fetch.stderr" >&2
test "$rc" = 0
rc=0
bash "$p/run-r84-clearcoat-map.sh" corrected "$proof/observed" "$p" || rc=$?
printf '%s\n' "$rc" > "$proof/observed.exit"
test "$rc" = 0
(cd "$proof/observed" && sha256sum -c SHA256SUMS > "$proof/observed-manifest-check.txt")
python3 -B - "$proof/observed/verified.json" <<'PYCHECK'
import sys, json
s=json.load(open(sys.argv[1],encoding="utf-8"))
assert s["phase"]=="corrected" and s["actualRaw"]==2184 and s["ownRaw"]==1088 and s["retainedR83Raw"]==1096
assert s["bytes"]==2184*16384 and s["allRgbaExact"] is True and s["allDepthAnalytic"] is True and s["oldSoleMissingAPI"] is False
assert s["actualCorrectedOldJoin"] is True and s["desiredDenials"]==240 and len(s["rawSha256"])==2184
print("R84_CLEARCOAT_CORRECTED_PASS own=1088 retained=1096 raw=2184 old_exact=1488 denials=240 profiles=2 workers=2 api=0")
PYCHECK
