#!/usr/bin/env bash
set -euo pipefail
B=216041ab156f258a369b1abb935aad893f6b170b
BT=74d0b1ee4c965c1f42ec7ac8c30ef1fec443cee1
S=a9833d4e48fb903188ca649fb4c84b0db4d52f7b9845faa0a6b447acd7703246
N=b3ed79fb759c3e3f68b08a3ec5627934453548e0fcff38bdf119e3f76e5f185e
P="$(realpath "$1")"; L="$2"; O="$(realpath "$3")"; SHARED="$(realpath "$P/../r114-shared-proof")"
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
  local tag=$1 rc=0; shift
  printf '%q ' "$@" > "$O/commands/$tag.command"; printf '\n' >> "$O/commands/$tag.command"
  "$@" > "$O/$tag.stdout" 2> "$O/$tag.stderr" || rc=$?
  printf '%s\n' "$rc" > "$O/$tag.exit"
  cat "$O/$tag.stdout"; cat "$O/$tag.stderr" >&2
  [[ "$rc" == 0 ]]
}
test "$GITHUB_EVENT_NAME" = push
test "$GITHUB_REF" = refs/heads/hezarfen/r114-new-proof
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse "$B^{tree}")" = "$BT"
printf '%s\n' "$GITHUB_SHA" "$(git rev-parse HEAD^{tree})" "$B" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "$GITHUB_JOB" > "$O/host.txt"
(cd "$P" || exit 1; sha256sum --strict -c SHA256SUMS) > "$O/helper-pins.txt"
(cd "$SHARED" || exit 1; sha256sum --strict -c SHA256SUMS) > "$O/shared-pins.txt"
cp "$SHARED/aggregate-pins.json" "$O/aggregate-pins.json"
cp "$P/old-pair-pin.json" "$O/old-pair-pin.json"
T="$(python3 -B - "$SHARED" "$B" "$BT" <<'PY'
import json,hashlib,pathlib,sys
p=pathlib.Path(sys.argv[1]);v=json.loads((p/'aggregate-pins.json').read_bytes());assert v['base']==sys.argv[2] and v['baseTree']==sys.argv[3]
assert hashlib.sha256((p/'aggregate.patch').read_bytes()).hexdigest()==v['aggregatePatchSha256']=="db0ee5897ec1e79c0d736306a831543c46840bfad6c8e87c6522beb58884faf0"
assert v['aggregateTree']=='857e3cd45db0778dac20be1571ffc60d6bca1e75' and v['aggregateLaneCommit']=='5d3768f4a876f4ad0b68d9d1815da260bc7522cc'
assert v['studioCompiler']=={'count':366,'sha256':'caccd0227444da31de94fc781de48812232c687e59a92eb7f43eb4ad657f0c53'}
assert v['webCompiler']=={'count':479,'sha256':'e36380f38f5b85696a59230b33c65df93f44748ff07c5530589cc90d4ff14b44'}
print(v['aggregateTree'])
PY
)"
[[ "$T" =~ ^[a-f0-9]{40}$ ]]
git worktree add --detach "$L" "$B"
git -C "$L" apply --check "$SHARED/aggregate.patch"
git -C "$L" apply --index "$SHARED/aggregate.patch"
test "$(git -C "$L" write-tree)" = "$T"
export GIT_AUTHOR_NAME='R114 proof lane' GIT_AUTHOR_EMAIL='r114-proof@example.invalid' GIT_COMMITTER_NAME='R114 proof lane' GIT_COMMITTER_EMAIL='r114-proof@example.invalid'
export GIT_AUTHOR_DATE='2027-01-02T00:00:00Z' GIT_COMMITTER_DATE='2027-01-02T00:00:00Z'
lane="$(printf 'R114 all-six frozen NEW aggregate lane\n' | git -C "$L" commit-tree "$T" -p "$B")"
test "$lane" = 5d3768f4a876f4ad0b68d9d1815da260bc7522cc
git -C "$L" reset --hard "$lane"
test "$(git -C "$L" rev-parse HEAD^)" = "$B"; test "$(git -C "$L" rev-parse HEAD^{tree})" = "$T"
test -z "$(git -C "$L" status --porcelain --untracked-files=no)"
printf '%s\n' "$lane" "$T" "$B" > "$O/source.txt"
cd "$L"
test "$(sha256sum apps/studio/index.html | cut -d' ' -f1)" = "$S"
test "$(sha256sum apps/studio/node_editor.js | cut -d' ' -f1)" = "$N"
sha256sum apps/studio/index.html apps/studio/node_editor.js > "$O/product-pins.txt"
sha256sum scripts/r114-studio-shader-graph-pointer.test.cjs scripts/r114-studio-shader-graph-pointer/browser.cjs scripts/r114-studio-shader-graph-pointer/verify.py > "$O/source-pins.txt"
node --version > "$O/node.txt"
[[ "$(cat "$O/node.txt")" =~ ^v24\.[0-9]+\.[0-9]+$ ]]
capture source env TRIA_R114_STUDIO_NODE_EDITOR="$L/apps/studio/node_editor.js" node --test --test-reporter=tap scripts/r114-studio-shader-graph-pointer.test.cjs
test ! -s "$O/source.stderr"
capture closure python3 -B -c 'import json,pathlib,subprocess,sys;sys.path.insert(0,"scripts");from artifact_inputs import input_snapshot; names=set(subprocess.check_output(["git","ls-files"]).decode().splitlines());v=input_snapshot(pathlib.Path.cwd(),names,"studio");j=json.loads(pathlib.Path(sys.argv[1]).read_bytes())["studioCompiler"];assert len(v["files"])==j["count"] and v["sha256"]==j["sha256"];print(json.dumps(v,sort_keys=True))' "$SHARED/aggregate-pins.json"
C="$(python3 -B -c 'import json,sys;print(len(json.load(open(sys.argv[1]))["files"]))' "$O/closure.stdout")"
test "$C" = 366
capture toolchain timeout 2m rustup target add wasm32-unknown-unknown
capture bindgen timeout 10m cargo install wasm-bindgen-cli --version 0.2.105 --locked
capture build timeout 6m python3 -B scripts/build_pages.py --output "$RUNNER_TEMP/r114-studio-new-pages" --report "$O/studio-pages.build.json"
cp "$RUNNER_TEMP/r114-studio-new-pages/studio/index.html" "$O/studio.html"
capture binding python3 -B -c 'import json,pathlib,hashlib,sys; b=json.loads(pathlib.Path(sys.argv[1]).read_bytes()); c=json.loads(pathlib.Path(sys.argv[2]).read_bytes()); h=hashlib.sha256(pathlib.Path(sys.argv[3]).read_bytes()).hexdigest(); assert b["mode"]=="fresh_build" and b["inputs"]==c and b["outputs"]=={"dist/Tria-Studio.html":h}; print(json.dumps({"compilerCount":len(c["files"]),"compilerSHA256":c["sha256"],"htmlSHA256":h},sort_keys=True))' "$O/studio-pages.build.json" "$O/closure.stdout" "$O/studio.html"
capture playwright-install timeout 2m npm install --no-save --no-package-lock playwright@1.62.1
capture browser-install timeout 3m npx playwright install --with-deps chromium
capture browser timeout 8m node scripts/r114-studio-shader-graph-pointer/browser.cjs new "$L" "$O/studio.html" "$O/studio-pages.build.json" "$O/raw"
test ! -s "$O/browser.stderr"
capture verify python3 -B scripts/r114-studio-shader-graph-pointer/verify.py new "$L" "$O/studio.html" "$O/studio-pages.build.json" "$O/raw" "$O/source.stdout" "$O/source.stderr" "$O/source.exit" "$O/browser.stdout" "$O/browser.stderr" "$O/browser.exit" --expected-editor-sha256 "$N" --expected-compiler-count "$C" --chromium-version 151.0.7922.34
capture pair python3 -B "$P/verify-pair.py" "$P/old-pair-pin.json" "$O/source.stdout" "$O/raw"
test ! -s "$O/verify.stderr" && test ! -s "$O/pair.stderr"
test "$(find "$O/raw" -type f | wc -l)" = 31
test -z "$(git status --porcelain --untracked-files=no)"
printf 'R114_STUDIO_NEW_HARD_PASS source_fixed=4 source_healthy=2 browser_fixed=1 browser_healthy=1 raw=31 paired_native=30 paired_layout=10 fresh_build=1 physical=0\n'
