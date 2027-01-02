#!/usr/bin/env bash
set -euo pipefail
B=216041ab156f258a369b1abb935aad893f6b170b
BT=74d0b1ee4c965c1f42ec7ac8c30ef1fec443cee1
T=52d233f1e37c6486bab08b38e74e0489b1734ea0
S=a9833d4e48fb903188ca649fb4c84b0db4d52f7b9845faa0a6b447acd7703246
N=69e6dba521fe67ee496794d31a9802f1884ec473dac087cb315aa3cfaa71adf9
P="$(realpath "$1")"; L="$2"; O="$(realpath "$3")"
[[ -d "$O" && ! -e "$L" ]]; mkdir -p "$O/commands"
manifest() {
  (cd "$O" || exit 1; find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1
   test -s SHA256SUMS && sha256sum --strict -c SHA256SUMS >/dev/null)
}
finish() {
  local rc=$?; trap - EXIT
  printf '%s\n' "$rc" > "$O/host.exit"
  if ! manifest; then rc=1; printf '%s\n' "$rc" > "$O/host.exit"; manifest || true; fi
  exit "$rc"
}
trap finish EXIT
capture() {
  local tag=$1 expected=$2 rc=0; shift 2
  printf '%q ' "$@" > "$O/commands/$tag.command"; printf '\n' >> "$O/commands/$tag.command"
  "$@" > "$O/$tag.stdout" 2> "$O/$tag.stderr" || rc=$?
  printf '%s\n' "$rc" > "$O/$tag.exit"
  cat "$O/$tag.stdout"; cat "$O/$tag.stderr" >&2
  [[ "$rc" == "$expected" ]]
}
test "$GITHUB_EVENT_NAME" = push
test "$GITHUB_REF" = refs/heads/hezarfen/r114-old-proof
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse "$B^{tree}")" = "$BT"
printf '%s\n' "$GITHUB_SHA" "$(git rev-parse HEAD^{tree})" "$B" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "$GITHUB_JOB" > "$O/host.txt"
(cd "$P" || exit 1; sha256sum --strict -c SHA256SUMS) > "$O/helper-pins.txt"
git worktree add --detach "$L" "$B"
git -C "$L" apply --index "$P/test-only.patch"
test "$(git -C "$L" write-tree)" = "$T"
export GIT_AUTHOR_NAME='R114 proof lane' GIT_AUTHOR_EMAIL='r114-proof@example.invalid' GIT_COMMITTER_NAME='R114 proof lane' GIT_COMMITTER_EMAIL='r114-proof@example.invalid'
export GIT_AUTHOR_DATE='2027-01-02T00:00:00Z' GIT_COMMITTER_DATE='2027-01-02T00:00:00Z'
lane="$(printf 'R114 frozen Studio old test-only lane\n' | git -C "$L" commit-tree "$T" -p "$B")"
git -C "$L" reset --hard "$lane"
test "$(git -C "$L" rev-parse HEAD^)" = "$B"; test "$(git -C "$L" rev-parse HEAD^{tree})" = "$T"
test -z "$(git -C "$L" status --porcelain --untracked-files=no)"
printf '%s\n' "$lane" "$T" "$B" > "$O/source.txt"
cd "$L"
test "$(sha256sum apps/studio/index.html | cut -d' ' -f1)" = "$S"
test "$(sha256sum apps/studio/node_editor.js | cut -d' ' -f1)" = "$N"
sha256sum apps/studio/index.html apps/studio/node_editor.js > "$O/product-pins.txt"
sha256sum scripts/r114-studio-shader-graph-pointer.test.cjs scripts/r114-studio-shader-graph-pointer/browser.cjs scripts/r114-studio-shader-graph-pointer/verify.py > "$O/source-pins.txt"
[[ "$(wc -l < "$O/source-pins.txt")" = 3 ]]
node --version > "$O/node.txt"
[[ "$(cat "$O/node.txt")" =~ ^v24\.[0-9]+\.[0-9]+$ ]]
capture source 1 env TRIA_R114_STUDIO_NODE_EDITOR="$L/apps/studio/node_editor.js" node --test --test-reporter=tap scripts/r114-studio-shader-graph-pointer.test.cjs
test ! -s "$O/source.stderr"
capture closure 0 python3 -B -c 'import json,pathlib,subprocess,sys;sys.path.insert(0,"scripts");from artifact_inputs import input_snapshot; names=set(subprocess.check_output(["git","ls-files"]).decode().splitlines());v=input_snapshot(pathlib.Path.cwd(),names,"studio");assert len(v["files"])==365 and v["sha256"]=="591fc2bbba484fb4de4e41bd88a42f92f5091e57ab62adda782a988aab4dcef0";print(json.dumps(v,sort_keys=True))'
capture toolchain 0 timeout 2m rustup target add wasm32-unknown-unknown
capture bindgen 0 timeout 10m cargo install wasm-bindgen-cli --version 0.2.105 --locked
capture build 0 timeout 6m python3 -B scripts/build_pages.py --output "$RUNNER_TEMP/r114-studio-pages" --report "$O/studio-pages.build.json"
cp "$RUNNER_TEMP/r114-studio-pages/studio/index.html" "$O/studio.html"
capture playwright-install 0 timeout 2m npm install --no-save --no-package-lock playwright@1.62.1
capture browser-install 0 timeout 3m npx playwright install --with-deps chromium
capture browser 1 timeout 8m node scripts/r114-studio-shader-graph-pointer/browser.cjs old "$L" "$O/studio.html" "$O/studio-pages.build.json" "$O/raw"
test ! -s "$O/browser.stderr"
capture verify 0 python3 -B scripts/r114-studio-shader-graph-pointer/verify.py old "$L" "$O/studio.html" "$O/studio-pages.build.json" "$O/raw" "$O/source.stdout" "$O/source.stderr" "$O/source.exit" "$O/browser.stdout" "$O/browser.stderr" "$O/browser.exit" --expected-editor-sha256 "$N" --expected-compiler-count 365 --chromium-version 151.0.7922.34
test "$(find "$O/raw" -type f | wc -l)" = 31
test -z "$(git status --porcelain --untracked-files=no)"
printf 'R114_STUDIO_OLD_HARD_PASS source_red=4 source_healthy=2 browser_red=1 browser_healthy=1 raw=31 fresh_build=1 physical=0\n'
