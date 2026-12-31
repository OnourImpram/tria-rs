#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
BASE=ac966eebf065259d76d2672d8a2316fd93d3de56
TREE=45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096
H="$ROOT/scripts/r103-new-root"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse HEAD^^{tree})" = "$TREE"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$ROOT"; sha256sum --strict -c "$H/helper-pins.sha256")
git diff --name-only "$BASE" HEAD | while IFS= read -r f; do
 case "$f" in .github/workflows/ci.yml|scripts/r103-new-root/*|scripts/r103-studio-audio-activation/*) ;; *) echo "Unexpected scope: $f"; exit 2;; esac
done
lane="${1:?lane}"; W="${2:?new path}"
test ! -e "$W"
mapfile -t rows < <(python3 -B - "$H/lane-inputs.json" "$lane" <<'PY'
import json,sys
rows=[x for x in json.load(open(sys.argv[1])) if x[0]==sys.argv[2]]
assert len(rows)==1
_,patches,tree=rows[0]
print(tree)
for p in patches: print(p)
PY
)
test "${#rows[@]}" -gt 1
expected="${rows[0]}"
git worktree add --detach "$W" "$BASE"
for p in "${rows[@]:1}"; do git -C "$W" apply --check --index "$H/$p"; git -C "$W" apply --index "$H/$p"; done
GIT_AUTHOR_DATE=2026-12-31T11:10:00Z GIT_COMMITTER_DATE=2026-12-31T11:10:00Z git -C "$W" -c user.name='Tria scoped test fixture' -c user.email='ci@users.noreply.github.com' commit --quiet --no-verify -m "R103 frozen NEW $lane isolated product"
test "$(git -C "$W" rev-parse HEAD^)" = "$BASE"
test "$(git -C "$W" rev-list --parents -n1 HEAD | wc -w)" = 2
test "$(git -C "$W" rev-parse HEAD^{tree})" = "$expected"
git -C "$W" rev-parse HEAD HEAD^{tree}
test -z "$(git -C "$W" status --porcelain --untracked-files=no)"
