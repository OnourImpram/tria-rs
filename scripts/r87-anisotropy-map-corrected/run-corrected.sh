#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_TOOLCHAIN=1.101.0 CARGO_TERM_COLOR=never RUST_BACKTRACE=0 GIT_NO_LAZY_FETCH=1
p=scripts/r87-anisotropy-map-corrected
proof="$(pwd)/dist/r87-anisotropy-map-corrected"
test ! -e "$proof"
mkdir -p "$proof"
finish() {
    local rc=$?
    trap - EXIT
    printf '%s\n' "$rc" > "$proof/wrapper.exit"
    if ! (cd "$proof" && find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 sha256sum > SHA256SUMS); then rc=1; fi
    exit "$rc"
}
trap finish EXIT
sha256sum -c "$p/helper-pins.sha256" | tee "$proof/helper-check.txt"
sha256sum -c "$p/source.sha256" | tee "$proof/source-check.txt"
python3 -B "$p/verify-source.py" | tee "$proof/source.txt"
cp "$p/binding.json" "$p/source-paths.txt" "$p/source.sha256" "$p/helper-pins.sha256" "$p/admitted-r86-origin.json" "$p/admitted-old-origin.json" "$proof/"
python3 -B "$p/verify.py" --self-test > "$proof/pure-guard.json"
cmp "$p/pure-guard.json" "$proof/pure-guard.json"
python3 -B "$p/analytic.py" > "$proof/pure-analytic.json"
cmp "$p/pure-analytic.json" "$proof/pure-analytic.json"
: "${R87_OFFICIAL_TAR:?}"
python3 -B "$p/verify-official.py" "$R87_OFFICIAL_TAR" "$p/official-r188-source.json" > "$proof/official-r188-source-replay.txt"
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
bash "$p/run.sh" corrected "$proof/observed" "$p" || rc=$?
printf '%s\n' "$rc" > "$proof/observed.exit"
test "$rc" = 0
(cd "$proof/observed" && sha256sum -c SHA256SUMS > "$proof/observed-manifest-check.txt")
python3 -B - "$proof/observed/verified.json" <<'PY'
import json,sys
s=json.load(open(sys.argv[1],encoding='utf-8'))
assert s['schema']=='tria-r87-anisotropy-map-actual-v1' and s['phase']=='corrected' and s['rawOwn']==1296 and s['rawRetained']==1592 and s['rawTotal']==2888
assert s['allRgbaExact'] is True and s['allDepthAnalytic'] is True and s['allWorkerProfilesExact'] is True and s['soleMissingApiBoth'] is False
assert s['oldExactJoin'] is True and s['typedDenials']==304 and len(s['oldRawSha256'])==440 and len(s['retainedR86Sha256'])==1592 and len(s['newRawSha256'])==856
assert len(s['allAnalyticCaseCounts'])==28 and sum(x['changedPixels']==0 for x in s['allAnalyticCaseCounts'])==3
print('R87_ANISOTROPY_CORRECTED_PASS old=440 desired=856 retained=1592 raw=2888 profiles=2 workers=2 typed=304')
PY
