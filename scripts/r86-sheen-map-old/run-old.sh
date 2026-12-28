#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_TOOLCHAIN=1.101.0 CARGO_TERM_COLOR=never RUST_BACKTRACE=0
p=scripts/r86-sheen-map-old
proof="$(pwd)/dist/r86-sheen-map-old"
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
canonical=fcd97a0697c7ab134dd668456ab0715a26687915
canonical_tree=32c810e002afdd05c056697ace9c76b45eb68275
accepted=3f928c115d7b200ce60cceada805025ab216a18b
accepted_tree=e3b972e1166dc280f12ffde8afb1cb370a3fd9de
test "$(git show -s --format=%P HEAD)" = "$canonical"
test "$(git rev-parse "$canonical^{tree}")" = "$canonical_tree"
test "$(git show -s --format=%P "$canonical")" = "$accepted"
test "$(git rev-parse "$accepted^{tree}")" = "$accepted_tree"
printf '%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$canonical" "$canonical_tree" "$accepted" "$accepted_tree" > "$proof/source.txt"
sha256sum -c "$p/helper-pins.sha256" | tee "$proof/helper-check.txt"
sha256sum -c "$p/source.sha256" | tee "$proof/source-check.txt"
cp "$p/binding.json" "$p/source-paths.txt" "$p/source.sha256" "$p/helper-pins.sha256" "$proof/"
python3 -B "$p/verify-r86-sheen-map.py" --self-test > "$proof/pure-math.json"
cmp "$p/pure-math.json" "$proof/pure-math.json"
: "${R86_OFFICIAL_TAR:?}"
python3 -B "$p/verify-official-r188.py" "$R86_OFFICIAL_TAR" "$p/official-r188-source.json" > "$proof/official-r188-source-replay.txt"
base64 --decode "$p/official-r188-source-replay.b64" | cmp - "$proof/official-r188-source-replay.txt"
cp "$p/official-r188-source.json" "$proof/"
rustc -Vv | tee "$proof/rustc.txt"
cargo -Vv | tee "$proof/cargo.txt"
test "$(rustc --version | cut -d ' ' -f 2)" = 1.101.0
rc=0
cargo fetch --locked > "$proof/fetch.stdout" 2> "$proof/fetch.stderr" || rc=$?
printf '%s\n' "$rc" > "$proof/fetch.exit"
cat "$proof/fetch.stdout";cat "$proof/fetch.stderr" >&2
test "$rc" = 0
rc=0
bash "$p/run-r86-sheen-map.sh" old "$proof/observed" "$p" || rc=$?
printf '%s\n' "$rc" > "$proof/observed.exit"
test "$rc" = 0
(cd "$proof/observed" && sha256sum -c SHA256SUMS > "$proof/observed-manifest-check.txt")
python3 -B - "$proof/observed/verified.json" <<'PY'
import json,sys
s=json.load(open(sys.argv[1],encoding="utf-8"))
assert s["phase"]=="old" and s["actualRaw"]==4200 and s["ownRaw"]==568 and s["retainedR85R84R83Raw"]==3632
assert s["bytes"]==4200*16384 and s["allRgbaExact"] is True and s["allDepthAnalytic"] is True and s["oldSoleMissingAPI"] is True
assert s["actualCorrectedOldJoin"] is False and s["desiredDenials"]==0 and len(s["rawSha256"])==4200
print("R86_SHEEN_OLD_PASS own=568 retained=3632 raw=4200 profiles=2 workers=2 sole_api=E0599")
PY
