#!/usr/bin/env bash
set -euo pipefail
ROOT=$(git rev-parse --show-toplevel)
BASE=b81ccdda7a5fadb7279e458c78d9221f6ff46bf8
H="$ROOT/scripts/r102-binding-only"
W="$RUNNER_TEMP/r102-canonical"
E="$RUNNER_TEMP/r102-binding-evidence"
mkdir -p "$E"
finish() { local rc=$?; trap - EXIT; if ! (cd "$E" && find . -type f ! -name SHA256SUMS -print0 | sort -z | xargs -0 -r sha256sum > SHA256SUMS); then rc=1; fi; exit "$rc"; }
trap finish EXIT
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-list --parents -n 1 HEAD | wc -w)" = 2
git diff --name-only "$BASE" HEAD | while IFS= read -r f; do
  case "$f" in .github/workflows/ci.yml|scripts/r102-binding-only/*) ;; *) echo "Unexpected host scope: $f"; exit 2;; esac
done
test -z "$(git status --porcelain --untracked-files=no)"
sha256sum --strict -c "$H/input-pins.sha256" > "$E/input-pins.log"
cat "$H"/parts/*.patchpart > "$RUNNER_TEMP/canonical.patch"
echo 'c8bf7a9d0136abade21e9e57f852f94c28cdb43eeee1ec9fb1b4703946b0f94f  '"$RUNNER_TEMP/canonical.patch" | sha256sum --strict -c -
git worktree add --detach "$W" "$BASE"
git -C "$W" apply --check --index "$RUNNER_TEMP/canonical.patch"
git -C "$W" apply --index "$RUNNER_TEMP/canonical.patch"
git -C "$W" diff --cached --name-only | diff -u "$H/changed-paths.txt" -
test "$(git -C "$W" write-tree)" = "$(cat "$H/expected-tree.txt")"
git -C "$W" diff --cached --check
date="$(git -C "$W" show -s --format=%cI "$BASE")"
GIT_AUTHOR_NAME='Tria canonical binding source' GIT_AUTHOR_EMAIL='ci@users.noreply.github.com' GIT_COMMITTER_NAME='Tria canonical binding source' GIT_COMMITTER_EMAIL='ci@users.noreply.github.com' GIT_AUTHOR_DATE="$date" GIT_COMMITTER_DATE="$date" git -C "$W" -c commit.gpgsign=false commit --quiet --no-verify -m 'R102 integrated effective source for canonical Web binding'
test "$(git -C "$W" rev-parse HEAD^)" = "$BASE"
test "$(git -C "$W" rev-parse HEAD^{tree})" = "$(cat "$H/expected-tree.txt")"
test -z "$(git -C "$W" status --porcelain --untracked-files=no)"
{ git rev-parse HEAD HEAD^{tree}; git -C "$W" rev-parse HEAD HEAD^{tree}; } > "$E/source-origin.txt"
git -C "$W" cat-file commit HEAD > "$E/effective-commit.txt"
cd "$W"
rustc -Vv > "$E/rustc.txt"; cargo -V > "$E/cargo.txt"; wasm-bindgen --version > "$E/bindgen.txt"
python3 -B scripts/web_sources.py --build 2>&1 | tee "$E/build.log"
python3 -B scripts/web_sources.py | tee "$E/strict.log"
python3 -B scripts/notices.py --web --check
python3 -B - "$E" <<'PY'
import sys, pathlib, json, shutil, subprocess, hashlib
sys.path.insert(0,str(pathlib.Path('scripts').resolve()))
from artifact_inputs import WEB_OUTPUT_NAMES, WEB_STAMP, WEB_REPORT
p=pathlib.Path(sys.argv[1])
names=sorted(WEB_OUTPUT_NAMES|{WEB_STAMP,WEB_REPORT})
assert len(names)==13
changed=subprocess.check_output(['git','diff','--name-only','HEAD'],text=True).splitlines()
assert set(changed)<=set(names)
assert all(pathlib.Path(k).is_file() for k in names)
files={}
for k in names:
 a=pathlib.Path(k); out=p/'generated'/k;out.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(a,out)
 files[k]={'bytes':a.stat().st_size,'sha256':hashlib.sha256(a.read_bytes()).hexdigest()}
(p/'generated.json').write_text(json.dumps({'files':files,'changed':changed},sort_keys=True,indent=2)+'\n')
print('R102 canonical binding exact 13 generated files')
PY
