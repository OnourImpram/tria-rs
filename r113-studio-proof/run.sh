#!/usr/bin/env bash
set -euo pipefail
B=5c8f6df580a7ec0de5c11ef91f217d457dc209e2
BT=aedba1285cc0ff9d21ed8fe21987e50e21efc95f
T=37311f21ba0632eaa376a116a5cbd46bad081183
S=c71d3af966a397e856081234b7c3c72243bc34149bfc8135232e6d7143d41cda
P="$(realpath "$1")"; L="$2"; O="$(realpath "$3")"
[[ -d "$O" && ! -e "$L" ]]; mkdir -p "$O/commands"
manifest() {
  (cd "$O"; find . -type f ! -path './SHA256SUMS' -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum > SHA256SUMS || exit 1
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
test "$GITHUB_REF" = refs/heads/hezarfen/r113-old-proof
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse "$B^{tree}")" = "$BT"
printf '%s\n' "$GITHUB_SHA" "$(git rev-parse HEAD^{tree})" "$B" "$GITHUB_RUN_ID" "$GITHUB_RUN_ATTEMPT" "$GITHUB_JOB" > "$O/host.txt"
(cd "$P"; sha256sum --strict -c SHA256SUMS) > "$O/helper-pins.txt"
git worktree add --detach "$L" "$B"
git -C "$L" apply --index "$P/test-only.patch"
test "$(git -C "$L" write-tree)" = "$T"
export GIT_AUTHOR_NAME='R113 proof lane' GIT_AUTHOR_EMAIL='r113-proof@example.invalid' GIT_COMMITTER_NAME='R113 proof lane' GIT_COMMITTER_EMAIL='r113-proof@example.invalid'
export GIT_AUTHOR_DATE='2027-01-02T00:00:00Z' GIT_COMMITTER_DATE='2027-01-02T00:00:00Z'
lane="$(printf 'R113 frozen Studio old test-only lane\n' | git -C "$L" commit-tree "$T" -p "$B")"
git -C "$L" reset --hard "$lane"
test "$(git -C "$L" rev-parse HEAD^)" = "$B"; test "$(git -C "$L" rev-parse HEAD^{tree})" = "$T"
test -z "$(git -C "$L" status --porcelain --untracked-files=no)"
printf '%s\n' "$lane" "$T" "$B" > "$O/source.txt"
cd "$L"
test "$(sha256sum apps/studio/index.html | cut -d' ' -f1)" = "$S"
sha256sum scripts/r113-studio-timeline-gizmo.test.cjs scripts/r113-studio-timeline-gizmo/browser.cjs scripts/r113-studio-timeline-gizmo/verify.py > "$O/source-pins.txt"
node --version > "$O/node.txt"
[[ "$(cat "$O/node.txt")" =~ ^v24\.[0-9]+\.[0-9]+$ ]]
capture source 1 env TRIA_R113_STUDIO_SOURCE="$L/apps/studio/index.html" node --test --test-reporter=tap scripts/r113-studio-timeline-gizmo.test.cjs
test ! -s "$O/source.stderr"
capture closure 0 python3 -B -c 'import json,pathlib,subprocess,sys;sys.path.insert(0,"scripts");from artifact_inputs import input_snapshot; names=set(subprocess.check_output(["git","ls-files"]).decode().splitlines());v=input_snapshot(pathlib.Path.cwd(),names,"studio");assert len(v["files"])==363 and v["sha256"]=="e1a8f455e10f09e4d185a387abcc20fd496f8cd7a06581f17eaf8c47ac222e86";print(json.dumps(v,sort_keys=True))'
capture toolchain 0 timeout 2m rustup target add wasm32-unknown-unknown
capture bindgen 0 timeout 10m cargo install wasm-bindgen-cli --version 0.2.105 --locked
capture build 0 timeout 6m python3 -B scripts/build_pages.py --output "$RUNNER_TEMP/r113-studio-pages" --report "$O/studio-pages.build.json"
cp "$RUNNER_TEMP/r113-studio-pages/studio/index.html" "$O/studio.html"
capture playwright-install 0 timeout 2m npm install --no-save --no-package-lock playwright@1.62.1
capture browser-install 0 timeout 3m npx playwright install --with-deps chromium
capture browser 1 timeout 8m node scripts/r113-studio-timeline-gizmo/browser.cjs old "$L" "$O/studio.html" "$O/studio-pages.build.json" "$O/raw"
test ! -s "$O/browser.stderr"
capture verify 0 python3 -B scripts/r113-studio-timeline-gizmo/verify.py old "$L" "$O/studio.html" "$O/studio-pages.build.json" "$O/raw" "$O/source.stdout" "$O/source.stderr" "$O/source.exit" "$O/browser.stdout" "$O/browser.stderr" "$O/browser.exit" --expected-template-sha256 "$S" --chromium-version 151.0.7922.34
test "$(find "$O/raw" -type f | wc -l)" = 59
test -z "$(git status --porcelain --untracked-files=no)"
printf 'R113_STUDIO_OLD_HARD_PASS source_red=2 source_healthy=3 browser_red=2 browser_healthy=2 raw=59 fresh_build=1 physical=0\n'
