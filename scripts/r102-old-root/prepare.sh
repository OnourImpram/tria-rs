#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
BASE=b81ccdda7a5fadb7279e458c78d9221f6ff46bf8
TREE=657013538b8b25164c4825a58be728d27a81737f
H="$ROOT/scripts/r102-old-root"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse HEAD^^{tree})" = "$TREE"
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$ROOT"; sha256sum --strict -c "$H/helper-pins.sha256")
git diff --name-only "$BASE" HEAD | while IFS= read -r f; do
 case "$f" in .github/workflows/ci.yml|scripts/r102-old-root/*|scripts/r102-studio-legacy-import-transaction/*) ;; *) echo "Unexpected scope: $f"; exit 2;; esac
done
lane="${1:?lane}"; W="${2:?new path}"
test ! -e "$W"
git worktree add --detach "$W" "$BASE"
case "$lane" in
cpu) patches=("$H/cpu/r102-medium-band-old-proof.patch");;
gpu) patches=("$H/gpu/old-test.patch");;
geometry) patches=("$H/geometry/r102-lathe-frozen.patch");;
assets) patches=("$H/assets/r102-pcd-rgba-old-only.patch");;
web) patches=("$H/assets/r102-pcd-rgba-old-only.patch" "$H/sdk/r102-sdk-old-proof.patch");;
studio) patches=();;
*) exit 2;;
esac
for p in "${patches[@]}"; do git -C "$W" apply --check --index "$p"; git -C "$W" apply --index "$p"; done
if ((${#patches[@]})); then
 git -C "$W" -c user.name='Tria scoped test fixture' -c user.email='ci@users.noreply.github.com' commit --quiet --no-verify -m "R102 frozen OLD $lane tests only"
 test "$(git -C "$W" rev-parse HEAD^)" = "$BASE"
else
 test "$(git -C "$W" rev-parse HEAD)" = "$BASE"
fi
git -C "$W" rev-parse HEAD HEAD^{tree}
test -z "$(git -C "$W" status --porcelain --untracked-files=no)"
