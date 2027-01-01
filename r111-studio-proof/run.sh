#!/usr/bin/env bash
set -euo pipefail
test "$#" = 3
P=$(realpath "$1"); L=$(realpath -m "$2"); O=$(realpath -m "$3")
B=6d7f1c722cfc0820a4e9d3ae88d59a197d1b08ec
BT=f2a2d82a23136298f314217fc44ac2c57216ee90
T=4f1adddf644511919ebce2c5acabc1f20567b255
test ! -e "$L";test ! -e "$O";mkdir -p "$O/commands"
finish(){
 local rc=$?;trap - EXIT
 printf '%s\n' "$rc" > "$O/lane.exit"
 if ! bash "$P/seal.sh" "$O"; then rc=1;printf '%s\n' "$rc" > "$O/lane.exit";bash "$P/seal.sh" "$O" || true;fi
 exit "$rc"
}
trap finish EXIT
capture(){
 local tag=$1 rc=0;shift
 printf '%q ' "$@" > "$O/commands/$tag.command";printf '\n' >> "$O/commands/$tag.command"
 "$@" > "$O/commands/$tag.stdout" 2> "$O/commands/$tag.stderr" || rc=$?
 printf '%s\n' "$rc" > "$O/commands/$tag.exit"
 cat "$O/commands/$tag.stdout";cat "$O/commands/$tag.stderr" >&2
 return "$rc"
}
H=$(git -C "$P" rev-parse --show-toplevel)
test "$GITHUB_EVENT_NAME" = push;test "$GITHUB_REF" = refs/heads/hezarfen/r111-studio-new-proof
test "$(git -C "$H" rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git -C "$H" show -s --format=%P HEAD)" = "$B"
test "$(git -C "$H" rev-parse "$B^{tree}")" = "$BT"
test -z "$(git -C "$H" status --porcelain)"
(git -C "$H" rev-parse HEAD HEAD^{tree} HEAD^;printf '%s\n' "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "$GITHUB_JOB") > "$O/host.txt"
(cd "$H";sha256sum --strict -c r111-studio-proof/SHA256SUMS) > "$O/helper-checks.txt"
capture worktree git -C "$H" worktree add --detach "$L" "$B"
cd "$L"
git apply --check "$P/lane.patch";git apply --index "$P/lane.patch"
git apply --check "$P/browser-observer-v2-add-only.patch";git apply --index "$P/browser-observer-v2-add-only.patch"
git apply --check "$P/product.patch";git apply --index "$P/product.patch"
git diff --cached --check;test "$(git write-tree)" = "$T"
export GIT_AUTHOR_NAME='Tria R111 isolated Studio proof' GIT_AUTHOR_EMAIL='r111-proof@invalid'
export GIT_COMMITTER_NAME="$GIT_AUTHOR_NAME" GIT_COMMITTER_EMAIL="$GIT_AUTHOR_EMAIL"
export GIT_AUTHOR_DATE='2027-01-01T00:00:00+00:00' GIT_COMMITTER_DATE='2027-01-01T00:00:00+00:00'
commit=$(printf 'R111 isolated NEW Studio product plus frozen tests\n' | git commit-tree "$T" -p "$B")
git reset --hard "$commit"
test "$(git rev-parse HEAD^)" = "$B";test "$(git rev-parse HEAD^{tree})" = "$T";test -z "$(git status --porcelain)"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/source-origin.txt"
git cat-file commit HEAD > "$O/source-commit-object.txt"
git diff-tree --no-commit-id --name-status -r HEAD > "$O/source-paths.txt"
git status --porcelain > "$O/source-status.txt"
test "$(sha256sum apps/studio/index.html | cut -d' ' -f1)" = 079229b3542a9a4ee5e6cd0d53ef9da58b1d11350220673ed355684f5a544c47
S="$L/scripts/r111-studio-scene-pointer-ownership"; F="$L/scripts/r111-studio-scene-pointer-ownership.test.cjs"
test "$(sha256sum "$F" | cut -d' ' -f1)" = b7e9ace01fec0c9e690fa2c734dc6053e67169115cbcc2fddfb29bcc849df8bb
capture node-version node --version
grep -Eq '^v24\.[0-9]+\.[0-9]+$' "$O/commands/node-version.stdout"
# Controlled source NEW must pass the unchanged two targets and eight healthy controls.
rc=0
printf '%q ' env "TRIA_R111_STUDIO_SOURCE=$L/apps/studio/index.html" node --test --test-reporter=tap "$F" > "$O/source.command";printf '\n' >> "$O/source.command"
TRIA_R111_STUDIO_SOURCE="$L/apps/studio/index.html" node --test --test-reporter=tap "$F" > "$O/source.tap" 2> "$O/source.stderr" || rc=$?
printf '%s\n' "$rc" > "$O/source.exit"
cat "$O/source.tap";cat "$O/source.stderr" >&2
test "$rc" = 0
capture source-guard python3 -B "$S/verify-source.py" new "$L/apps/studio/index.html" "$O/source.tap" "$O/source.stderr" "$O/source.exit"
test ! -s "$O/commands/source-guard.stderr"
capture toolchain rustup toolchain install 1.101.0 --profile minimal --target wasm32-unknown-unknown
capture rust-version rustc -Vv
capture cargo-version cargo -V
test "$(rustc --version | cut -d' ' -f2)" = 1.101.0
test "$(cargo --version | cut -d' ' -f2)" = 1.101.0
capture install-bindgen cargo install wasm-bindgen-cli --version 0.2.105 --locked
capture bindgen-version wasm-bindgen --version
test "$(wasm-bindgen --version)" = 'wasm-bindgen 0.2.105'
# Exactly one fresh standalone build; no ordinary Pages build or SDK repack.
capture studio-build python3 -B scripts/studio.py --output "$O/Tria-Studio.html" --report "$O/Tria-Studio.html.build.json"
capture build-guard python3 -B "$P/verify-build.py" "$L" "$O/Tria-Studio.html" "$O/Tria-Studio.html.build.json"
test ! -s "$O/commands/build-guard.stderr"
capture playwright-package npm install --no-save --no-package-lock playwright@1.62.1
capture playwright-chromium npx playwright install --with-deps chromium
node --check "$S/browser-v2.cjs"
capture browser node "$S/browser-v2.cjs" "$L" "$O/Tria-Studio.html" "$O/raw-browser" new
test ! -s "$O/commands/browser.stderr"
capture browser-guard python3 -B "$S/verify-browser-v2.py" "$L" "$O/Tria-Studio.html" "$O/Tria-Studio.html.build.json" "$O/raw-browser" new
test ! -s "$O/commands/browser-guard.stderr"
git rev-parse HEAD HEAD^{tree} HEAD^ > "$O/end-source-origin.txt"
git status --porcelain --untracked-files=no > "$O/end-source-status.txt"
cmp "$O/source-origin.txt" "$O/end-source-origin.txt";test ! -s "$O/end-source-status.txt"
test "$(find "$O/raw-browser" -type f | wc -l)" = 13
echo 'R111_STUDIO_NEW_HARD_PASS controlled_fixed=2 controlled_healthy=8 browser_fixed=2 browser_healthy=2 raw_browser=13 fresh_studio_build=1'
