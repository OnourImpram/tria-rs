#!/usr/bin/env bash
set -euo pipefail
B=c2bf5088267ff9f70fe34e796b69641b6cba8970
BT=f90fb1350b11dc77841001ec6c92aa2e0d1ee3ae
T=8b416b1cc4a465d02ddf37cedd9d5a9f9cca1615
C=e7b79322a6c3f563c32171721f707c582a7ddf01
S=a9833d4e48fb903188ca649fb4c84b0db4d52f7b9845faa0a6b447acd7703246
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
  local tag=$1 expect=$2 rc=0; shift 2
  printf '%q ' "$@" > "$O/commands/$tag.command"; printf '\n' >> "$O/commands/$tag.command"
  "$@" > "$O/$tag.stdout" 2> "$O/$tag.stderr" || rc=$?
  printf '%s\n' "$rc" > "$O/$tag.exit"
  cat "$O/$tag.stdout"; cat "$O/$tag.stderr" >&2
  [[ "$rc" == "$expect" ]]
}
test "$GITHUB_EVENT_NAME" = push
test "$GITHUB_REF" = refs/heads/hezarfen/r115-old-proof
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse "$B^{tree}")" = "$BT"
printf '%s\n' "$GITHUB_SHA" "$(git rev-parse HEAD^{tree})" "$B" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "$GITHUB_JOB" > "$O/host.txt"
(cd "$P" || exit 1; sha256sum --strict -c SHA256SUMS) > "$O/helper-pins.txt"
test "$(sha256sum "$P/lane.patch" | cut -d' ' -f1)" = 7f117d7e8a6f60e4f7009072c3b099d23c5503a67acb45739dfaf9d85160ff81
git worktree add --detach "$L" "$B"
git -C "$L" apply --check "$P/lane.patch"
git -C "$L" apply --index "$P/lane.patch"
test "$(git -C "$L" write-tree)" = "$T"
export GIT_AUTHOR_NAME='R115 proof lane' GIT_AUTHOR_EMAIL='r115-proof@example.invalid' GIT_COMMITTER_NAME='R115 proof lane' GIT_COMMITTER_EMAIL='r115-proof@example.invalid'
export GIT_AUTHOR_DATE='2027-01-02T00:00:00Z' GIT_COMMITTER_DATE='2027-01-02T00:00:00Z'
lane="$(printf 'R115 Studio frozen OLD lane\n' | git -C "$L" commit-tree "$T" -p "$B")"
test "$lane" = "$C"
git -C "$L" reset --hard "$lane"
test "$(git -C "$L" rev-parse HEAD^)" = "$B"; test "$(git -C "$L" rev-parse HEAD^{tree})" = "$T"
test -z "$(git -C "$L" status --porcelain --untracked-files=no)"
printf '%s\n' "$lane" "$T" "$B" > "$O/source.txt"
cd "$L"
sha256sum --strict -c "$P/source.sha256" > "$O/source-pins.txt"
cp "$P/source.sha256" "$O/source-expected.sha256"
node --version > "$O/node.txt"
[[ "$(cat "$O/node.txt")" =~ ^v24\.[0-9]+\.[0-9]+$ ]]
capture closure 0 python3 -B -c 'import json,pathlib,subprocess,sys;sys.path.insert(0,"scripts");from artifact_inputs import input_snapshot; names=set(subprocess.check_output(["git","ls-files"]).decode().splitlines());v=input_snapshot(pathlib.Path.cwd(),names,"studio");assert len(v["files"])==366 and v["sha256"]=="9bc5a91d2a16f210e8ec0d326e9e4d68b5e24e22d3b2ccbd41e3b25417ecdd8e";print(json.dumps(v,sort_keys=True))'
capture source 1 env TRIA_R115_STUDIO_SOURCE="$L/apps/studio/index.html" node --test --test-reporter=tap scripts/r115-studio-shader-uniform.test.cjs
test ! -s "$O/source.stderr"
export CARGO_TARGET_DIR="$RUNNER_TEMP/r115-studio-target"
capture native 101 timeout 12m env TRIA_R115_STUDIO_NATIVE_OUT="$O/native-raw" cargo test --locked --manifest-path apps/studio/Cargo.toml --test r115_shader_uniform_old -- --nocapture --test-threads=1
capture native-guard 0 python3 -B scripts/r115-studio-shader-uniform/verify-native.py old "$O/native.stdout" "$O/native.stderr" "$O/native.exit" "$O/native-raw"
test ! -s "$O/native-guard.stderr"
capture toolchain 0 timeout 2m rustup target add wasm32-unknown-unknown
capture bindgen 0 timeout 10m cargo install wasm-bindgen-cli --version 0.2.105 --locked
capture build 0 timeout 7m python3 -B scripts/build_pages.py --output "$RUNNER_TEMP/r115-studio-old-pages" --report "$O/studio-pages.build.json"
cp "$RUNNER_TEMP/r115-studio-old-pages/studio/index.html" "$O/studio.html"
capture binding 0 python3 -B -c 'import json,pathlib,hashlib,sys; b=json.loads(pathlib.Path(sys.argv[1]).read_bytes()); c=json.loads(pathlib.Path(sys.argv[2]).read_bytes()); h=hashlib.sha256(pathlib.Path(sys.argv[3]).read_bytes()).hexdigest(); assert b["mode"]=="fresh_build" and b["inputs"]==c and b["outputs"]=={"dist/Tria-Studio.html":h}; print(json.dumps({"compilerCount":len(c["files"]),"compilerSHA256":c["sha256"],"htmlSHA256":h},sort_keys=True))' "$O/studio-pages.build.json" "$O/closure.stdout" "$O/studio.html"
capture playwright-install 0 timeout 2m npm install --no-save --no-package-lock playwright@1.62.1
capture browser-install 0 timeout 3m npx playwright install --with-deps chromium
capture browser 1 timeout 8m node scripts/r115-studio-shader-uniform/browser.cjs old "$L" "$O/studio.html" "$O/studio-pages.build.json" "$O/browser-raw"
test ! -s "$O/browser.stderr"
capture verify 0 python3 -B scripts/r115-studio-shader-uniform/verify.py old "$L" "$O/studio.html" "$O/studio-pages.build.json" "$O/browser-raw" "$O/source.stdout" "$O/source.stderr" "$O/source.exit" "$O/browser.stdout" "$O/browser.stderr" "$O/browser.exit" --expected-template-sha256 "$S" --expected-compiler-count 366 --chromium-version 151.0.7922.34
test ! -s "$O/verify.stderr"
test "$(find "$O/native-raw" -type f | wc -l)" = 32
test "$(find "$O/browser-raw" -type f | wc -l)" = 28
test -z "$(git status --porcelain --untracked-files=no)"
printf 'R115_STUDIO_OLD_HARD_PASS controlled_red=1 controlled_healthy=2 native_red=1 native_healthy=1 native_raw=32 browser_red=1 browser_healthy=4 browser_raw=28 fresh_build=1 physical=0\n'
