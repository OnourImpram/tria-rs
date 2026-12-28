#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_TOOLCHAIN=1.101.0 CARGO_TERM_COLOR=never RUST_BACKTRACE=0
p=scripts/r84-clearcoat-map-old
proof="$(pwd)/dist/r84-clearcoat-map-old"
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
test "$(git show -s --format=%P HEAD)" = "57328d9d104373bf53cea3f48830eca9db2cde8d"
test "$(git rev-parse 57328d9d104373bf53cea3f48830eca9db2cde8d^{tree})" = "ae159b9e72c07061b1be49dc5975a87134db42ee"
test "$(git show -s --format=%P 57328d9d104373bf53cea3f48830eca9db2cde8d)" = "d47f6d9bacf63c297c522d0e72d538dd67d7a82f"
test "$(git rev-parse d47f6d9bacf63c297c522d0e72d538dd67d7a82f^{tree})" = "3275c691c041c48e3860846cf98175831ffd4ded"
printf '%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "57328d9d104373bf53cea3f48830eca9db2cde8d" "ae159b9e72c07061b1be49dc5975a87134db42ee" "d47f6d9bacf63c297c522d0e72d538dd67d7a82f" "3275c691c041c48e3860846cf98175831ffd4ded" > "$proof/source.txt"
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
bash "$p/run-r84-clearcoat-map.sh" old "$proof/observed" "$p" || rc=$?
printf '%s\n' "$rc" > "$proof/observed.exit"
test "$rc" = 0
(cd "$proof/observed" && sha256sum -c SHA256SUMS > "$proof/observed-manifest-check.txt")
python3 -B - "$proof/observed/verified.json" <<'PYCHECK'
import sys, json
s=json.load(open(sys.argv[1],encoding="utf-8"))
assert s["phase"]=="old" and s["actualRaw"]==1488 and s["ownRaw"]==392 and s["retainedR83Raw"]==1096
assert s["bytes"]==1488*16384 and s["allRgbaExact"] is True and s["allDepthAnalytic"] is True and s["oldSoleMissingAPI"] is True
assert s["actualCorrectedOldJoin"] is False and s["desiredDenials"]==0 and len(s["rawSha256"])==1488
print("R84_CLEARCOAT_OLD_PASS own=392 retained=1096 raw=1488 profiles=2 workers=2 sole_api=E0599")
PYCHECK
