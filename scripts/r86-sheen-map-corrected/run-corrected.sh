#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_TOOLCHAIN=1.101.0 CARGO_TERM_COLOR=never RUST_BACKTRACE=0
p=scripts/r86-sheen-map-corrected
proof="$(pwd)/dist/r86-sheen-map-corrected"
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
normalized=bc802e78a9ed8dee4db80cac616c31d847eb4355
normalized_tree=abecdbf5c032a81491cd16e432d6b3d6de65e1ce
preformat=cd582de0d97fb8ed2efcf78179603b5876836671
preformat_tree=be21b23230b4f159e2d31ef2e67f74517d1a2f8d
canonical=d8573f7b834a13e6554901a1245949b29e8a1321
canonical_tree=becb30780ec7e5c486c7fef65b3529b1d1ad405d
accepted=3f928c115d7b200ce60cceada805025ab216a18b
accepted_tree=e3b972e1166dc280f12ffde8afb1cb370a3fd9de
test "$(git show -s --format=%P HEAD)" = "$normalized"
test "$(git rev-parse "$normalized^{tree}")" = "$normalized_tree"
test "$(git show -s --format=%P "$normalized")" = "$preformat"
test "$(git rev-parse "$preformat^{tree}")" = "$preformat_tree"
test "$(git show -s --format=%P "$preformat")" = "$canonical"
test "$(git rev-parse "$canonical^{tree}")" = "$canonical_tree"
test "$(git show -s --format=%P "$canonical")" = "$accepted"
test "$(git rev-parse "$accepted^{tree}")" = "$accepted_tree"
printf '%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$normalized" "$normalized_tree" "$preformat" "$preformat_tree" "$canonical" "$canonical_tree" "$accepted" "$accepted_tree" > "$proof/source.txt"
sha256sum -c "$p/helper-pins.sha256" | tee "$proof/helper-check.txt"
sha256sum -c "$p/source.sha256" | tee "$proof/source-check.txt"
cp "$p/binding.json" "$p/source-paths.txt" "$p/source.sha256" "$p/helper-pins.sha256" "$p/old-admission.json" "$p/admitted-old-raw.json" "$proof/"
printf '%s  %s\n' '152de045c069d4eacd6f9b890470ba89b9225b8890a55c2a0114cccaf836ceef' "$p/admitted-old-raw.json" | sha256sum -c -
test "$(wc -c < "$p/admitted-old-raw.json")" = 484590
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
bash "$p/run-r86-sheen-map.sh" corrected "$proof/observed" "$p" || rc=$?
printf '%s\n' "$rc" > "$proof/observed.exit"
test "$rc" = 0
(cd "$proof/observed" && sha256sum -c SHA256SUMS > "$proof/observed-manifest-check.txt")
python3 -B - "$proof/observed/verified.json" "$proof/admitted-old-raw.json" "$proof/old-admission.json" <<'PY'
import json,sys
s=json.load(open(sys.argv[1],encoding="utf-8"))
old=json.load(open(sys.argv[2],encoding="utf-8"))
a=json.load(open(sys.argv[3],encoding="utf-8"))
assert s["phase"]=="corrected" and s["actualRaw"]==5224 and s["ownRaw"]==1592 and s["retainedR85R84R83Raw"]==3632
assert s["bytes"]==5224*16384 and s["allRgbaExact"] is True and s["allDepthAnalytic"] is True and s["oldSoleMissingAPI"] is False
assert s["actualCorrectedOldJoin"] is True and s["desiredDenials"]==356 and len(s["rawSha256"])==5224
assert old["phase"]=="old" and old["oldSoleMissingAPI"] is True and len(old["rawSha256"])==4200
assert all(s["rawSha256"][k]==h for k,h in old["rawSha256"].items())
assert len(set(s["rawSha256"])-set(old["rawSha256"]))==1024
assert a["priorActual"]["run"]==52294348168 and a["priorActual"]["job"]==161725611294 and a["priorActual"]["artifact"]==18048374422
assert a["priorActual"]["conclusion"]=="success" and a["priorRawCount"]==4200 and a["priorSourceClosure"]["allDirectBytesEqualV2"] is True
print("R86_SHEEN_CORRECTED_PASS own=1592 retained=3632 raw=5224 old_exact=4200 new=1024 denials=356 profiles=2 workers=2")
PY
