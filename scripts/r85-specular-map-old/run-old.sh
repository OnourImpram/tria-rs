#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_TOOLCHAIN=1.101.0 CARGO_TERM_COLOR=never RUST_BACKTRACE=0
p=scripts/r85-specular-map-old
proof="$(pwd)/dist/r85-specular-map-old"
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
test "$(git show -s --format=%P HEAD)" = "d4a97a71d3aaa5f911c4e623ef005029332725a1"
test "$(git rev-parse d4a97a71d3aaa5f911c4e623ef005029332725a1^{tree})" = "3bc3f66da7b0ac0abd646fcc685ae059e9917091"
test "$(git show -s --format=%P d4a97a71d3aaa5f911c4e623ef005029332725a1)" = "457442ffcc8a72b912d4af3f8e7e06dae65bce15"
test "$(git rev-parse 457442ffcc8a72b912d4af3f8e7e06dae65bce15^{tree})" = "1655d5948d62fb8326de259f311009637efb0588"
printf '%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "d4a97a71d3aaa5f911c4e623ef005029332725a1" "3bc3f66da7b0ac0abd646fcc685ae059e9917091" "457442ffcc8a72b912d4af3f8e7e06dae65bce15" "1655d5948d62fb8326de259f311009637efb0588" > "$proof/source.txt"
sha256sum -c "$p/helper-pins.sha256" | tee "$proof/helper-check.txt"
sha256sum -c "$p/source.sha256" | tee "$proof/source-check.txt"
cp "$p/binding.json" "$p/source-paths.txt" "$p/source.sha256" "$p/helper-pins.sha256" "$proof/"
python3 -B "$p/verify-r85-specular-map.py" --self-test > "$proof/pure-math.json"
cmp "$p/pure-math.json" "$proof/pure-math.json"
: "${R85_OFFICIAL_TAR:?}"
python3 -B "$p/verify-official-r188.py" "$R85_OFFICIAL_TAR" "$p/official-r188-source.json" > "$proof/official-r188-source-replay.txt"
cmp "$p/official-r188-source-replay.txt" "$proof/official-r188-source-replay.txt"
cp "$p/official-r188-source.json" "$proof/"

rustc -Vv | tee "$proof/rustc.txt"
cargo -Vv | tee "$proof/cargo.txt"
test "$(rustc --version | cut -d ' ' -f 2)" = 1.101.0
rc=0
cargo fetch --locked > "$proof/fetch.stdout" 2> "$proof/fetch.stderr" || rc=$?
printf '%s\n' "$rc" > "$proof/fetch.exit"
cat "$proof/fetch.stdout"; cat "$proof/fetch.stderr" >&2
test "$rc" = 0
rc=0
bash "$p/run-r85-specular-map.sh" old "$proof/observed" "$p" || rc=$?
printf '%s\n' "$rc" > "$proof/observed.exit"
test "$rc" = 0
(cd "$proof/observed" && sha256sum -c SHA256SUMS > "$proof/observed-manifest-check.txt")
python3 -B - "$proof/observed/verified.json" <<'PYCHECK'
import sys, json
s=json.load(open(sys.argv[1],encoding="utf-8"))
assert s["phase"]=="old" and s["actualRaw"]==2688 and s["ownRaw"]==504 and s["retainedR84R83Raw"]==2184
assert s["bytes"]==2688*16384 and s["allRgbaExact"] is True and s["allDepthAnalytic"] is True and s["oldSoleMissingAPI"] is True
assert s["actualCorrectedOldJoin"] is False and s["desiredDenials"]==0 and len(s["rawSha256"])==2688
print("R85_SPECULAR_OLD_PASS own=504 retained=2184 raw=2688 profiles=2 workers=2 sole_api=E0599")
PYCHECK
