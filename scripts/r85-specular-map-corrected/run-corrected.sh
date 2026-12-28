#!/usr/bin/env bash
set -euo pipefail
export RUSTUP_TOOLCHAIN=1.101.0 CARGO_TERM_COLOR=never RUST_BACKTRACE=0
p=scripts/r85-specular-map-corrected
proof="$(pwd)/dist/r85-specular-map-corrected"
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
normalized=80863cc3e589a73a95315fab0b5e708a4095ed23
normalized_tree=a7bc42b0de77e129a7faee25ae201b96f87d50ab
preformat=e9b6f91d554ab22b00fb6ad5c50f388f8f7a118c
preformat_tree=e707d4afac9db2af8e5086febde669b8e310994c
canonical=e00dd0023de51a1d83e3312cd6192a28834837be
canonical_tree=417aad37655f39eddec0a234da9860e6936208c7
accepted=457442ffcc8a72b912d4af3f8e7e06dae65bce15
accepted_tree=1655d5948d62fb8326de259f311009637efb0588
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
cp "$p/binding.json" "$p/source-paths.txt" "$p/source.sha256" "$p/helper-pins.sha256" "$p/admitted-old-raw.json" "$proof/"
python3 -B "$p/verify-r85-specular-map.py" --self-test > "$proof/pure-math.json"
cmp "$p/pure-math.json" "$proof/pure-math.json"
: "${R85_OFFICIAL_TAR:?}"
python3 -B "$p/verify-official-r188.py" "$R85_OFFICIAL_TAR" "$p/official-r188-source.json" > "$proof/official-r188-source-replay.txt"
base64 --decode "$p/official-r188-source-replay.b64" | cmp - "$proof/official-r188-source-replay.txt"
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
bash "$p/run-r85-specular-map.sh" corrected "$proof/observed" "$p" || rc=$?
printf '%s\n' "$rc" > "$proof/observed.exit"
test "$rc" = 0
(cd "$proof/observed" && sha256sum -c SHA256SUMS > "$proof/observed-manifest-check.txt")
python3 -B - "$proof/observed/verified.json" "$proof/admitted-old-raw.json" <<'PYCHECK'
import sys, json, hashlib
s=json.load(open(sys.argv[1],encoding="utf-8"))
old_bytes=open(sys.argv[2],"rb").read()
assert len(old_bytes)==310279 and hashlib.sha256(old_bytes).hexdigest()=="4b09469e5f224d2d71c54941a8c90a6d4876603602b296773e5ee384e8df4407"
old=json.loads(old_bytes)
assert old["phase"]=="old" and old["actualRaw"]==2688 and old["oldSoleMissingAPI"] is True and len(old["rawSha256"])==2688
assert s["phase"]=="corrected" and s["actualRaw"]==3632 and s["ownRaw"]==1448 and s["retainedR84R83Raw"]==2184
assert s["bytes"]==3632*16384 and s["allRgbaExact"] is True and s["allDepthAnalytic"] is True and s["oldSoleMissingAPI"] is False
assert s["actualCorrectedOldJoin"] is True and s["desiredDenials"]==336 and len(s["rawSha256"])==3632
assert all(s["rawSha256"][k]==v for k,v in old["rawSha256"].items())
assert len(set(s["rawSha256"])-set(old["rawSha256"]))==944
print("R85_SPECULAR_CORRECTED_PASS own=1448 retained=2184 raw=3632 new=944 old=2688 typed=336 profiles=2 workers=2")
PYCHECK
