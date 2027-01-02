#!/usr/bin/env bash
set -euo pipefail
test "$#" = 3
P=$(realpath "$1"); L=$(realpath -m "$2"); O=$(realpath -m "$3")
B=5c8f6df580a7ec0de5c11ef91f217d457dc209e2
T=f2e5ee4cc873334da9da34dee9bcfd7981c578d1
test ! -e "$L"; test ! -e "$O"; mkdir "$O"
finish() {
 local rc=$?; trap - EXIT
 printf '%s\n' "$rc" > "$O/proof.exit"
 if ! (cd "$O" || exit 1; find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1; test -s SHA256SUMS || exit 1; sha256sum --strict -c SHA256SUMS >/dev/null); then
   rc=1; printf '%s\n' "$rc" > "$O/proof.exit"
 fi
 exit "$rc"
}
trap finish EXIT
test "$GITHUB_EVENT_NAME" = push
test "$GITHUB_REF" = refs/heads/hezarfen/r113-old-asset-proof
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse "$B^{tree}")" = aedba1285cc0ff9d21ed8fe21987e50e21efc95f
test -z "$(git status --porcelain)"
(git rev-parse HEAD HEAD^{tree} HEAD^; printf '%s\n' "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "$GITHUB_JOB") > "$O/host.txt"
(cd "$P"; sha256sum --strict -c SHA256SUMS) > "$O/helper-pins.txt"
test "$(sha256sum "$P/lane.patch" | cut -d' ' -f1)" = a9961bed07bb72c80b66dcfeee17aa1eb160bc65c8233121bd0d87388d565d1f
git worktree add --detach "$L" "$B"
cd "$L"
git apply --check "$P/lane.patch"
git apply --index "$P/lane.patch"
git diff --cached --check
test "$(git write-tree)" = "$T"
export GIT_AUTHOR_NAME='Tria proof lane' GIT_AUTHOR_EMAIL='tria-ci@users.noreply.github.com'
export GIT_COMMITTER_NAME='Tria proof lane' GIT_COMMITTER_EMAIL='tria-ci@users.noreply.github.com'
export GIT_AUTHOR_DATE='2027-01-02T00:00:00Z' GIT_COMMITTER_DATE='2027-01-02T00:00:00Z'
git -c commit.gpgsign=false commit -m 'Exact R113 OLD assets V2 test-only lane'
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse HEAD^{tree})" = "$T"
test -z "$(git status --porcelain)"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/source-before.txt"
git diff --name-status "$B" HEAD > "$O/changed.txt"
git diff --name-only -z "$B" HEAD | xargs -0 -r sha256sum > "$O/source-pins.txt"
python3 -B - "$P/lane-pins.json" "$O/source-pins.txt" <<'PY'
import json,sys,pathlib
pins=json.loads(pathlib.Path(sys.argv[1]).read_bytes())
assert pins['patches']['native']['tree']=='f2e5ee4cc873334da9da34dee9bcfd7981c578d1'
expected={n:pins['files'][n] for n in pins['patches']['native']['paths']}
seen=dict((n,h) for h,n in (line.split('  ',1) for line in pathlib.Path(sys.argv[2]).read_text().splitlines()))
assert seen==expected
PY
export RUSTUP_TOOLCHAIN=1.101.0 CARGO_TERM_COLOR=never
rustc -Vv > "$O/rustc.txt"; cargo -Vv > "$O/cargo.txt"
test "$(rustc --version | cut -d' ' -f2)" = 1.101.0
test "$(cargo --version | cut -d' ' -f2)" = 1.101.0
rc=0; cargo fetch --locked --manifest-path Cargo.toml > "$O/fetch.stdout" 2> "$O/fetch.stderr" || rc=$?
printf '%s\n' "$rc" > "$O/fetch.exit"; test "$rc" = 0
result=0
for profile in debug release; do
 p="$O/$profile"; mkdir "$p"
 args=(cargo test --locked --offline)
 [[ "$profile" != release ]] || args+=(--release)
 args+=(-p tria --all-features --test r113_tangent_handedness -- --nocapture --test-threads=1)
 printf '%q ' "${args[@]}" > "$p/command"; printf '\n' >> "$p/command"
 rc=0; "${args[@]}" > "$p/stdout" 2> "$p/stderr" || rc=$?
 printf '%s\n' "$rc" > "$p/exit"
 guard=0; python3 -B scripts/verify-r113-tangent-handedness.py --root "$PWD" --route native --mode old --stdout "$p/stdout" --stderr "$p/stderr" --exit "$p/exit" > "$p/receipt.json" 2> "$p/guard.stderr" || guard=$?
 printf '%s\n' "$guard" > "$p/guard.exit"
 if [[ "$rc" != 101 || "$guard" != 0 || -s "$p/guard.stderr" ]]; then result=1; fi
done
if [[ "$result" = 0 ]]; then
 rc=0; python3 -B - "$P/lane-pins.json" "$O" > "$O/profile-pair.stdout" 2> "$O/profile-pair.stderr" <<'PY' || rc=$?
import json,pathlib,sys
pins=json.loads(pathlib.Path(sys.argv[1]).read_bytes());O=pathlib.Path(sys.argv[2])
a,b=(json.loads((O/profile/'receipt.json').read_bytes()) for profile in ('debug','release'))
assert a==b
assert a['tests']==3 and a['passed']==2 and a['failed']==1 and a['rows']==37 and a['divergences']==14 and a['retained']==23
assert a['markerSha256']==pins['expectedMarkerSHA256']['old-native']
print('R113 asset exact corrected-fixture OLD debug/release receipt parity; marker',a['markerSha256'])
PY
 printf '%s\n' "$rc" > "$O/profile-pair.exit"
 [[ "$rc" = 0 ]] || result=1
fi
test -z "$(git status --porcelain)"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/source-after.txt"
cmp "$O/source-before.txt" "$O/source-after.txt"
exit "$result"
