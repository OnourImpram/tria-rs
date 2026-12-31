#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
BASE=b81ccdda7a5fadb7279e458c78d9221f6ff46bf8
TREE=657013538b8b25164c4825a58be728d27a81737f
H="$ROOT/scripts/r102-new-root"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-list --parents -n 1 HEAD | wc -w)" = 2
test "$(git rev-parse HEAD^)" = "$BASE"
test "$(git rev-parse HEAD^^{tree})" = "$TREE"
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$ROOT"; sha256sum --strict -c "$H/helper-pins.sha256")
git diff --name-only "$BASE" HEAD | while IFS= read -r f; do
 case "$f" in .github/workflows/ci.yml|scripts/r102-new-root/*) ;; *) echo "Unexpected scope: $f"; exit 2;; esac
done
lane="${1:?lane}"; W="${2:?new path}"
test ! -e "$W"
git worktree add --detach "$W" "$BASE"
case "$lane" in
cpu) patches=("$H/cpu/r102-medium-band-old-proof.patch" "$H/cpu/r102-cpu-medium-band-product.patch");;
gpu) patches=("$H/gpu/combined-from-B.patch");;
geometry) patches=("$H/geometry/r102-lathe-frozen.patch" "$H/geometry/r102-lathe-product.patch");;
assets) patches=("$H/assets/r102-pcd-rgba-old-only.patch" "$H/assets/r102-pcd-rgba-product.patch");;
web) patches=("$H/assets/r102-pcd-rgba-old-only.patch" "$H/sdk/r102-sdk-old-proof.patch" "$H/assets/r102-pcd-rgba-product.patch" "$H/sdk/r102-sdk-product.patch");;
*) exit 2;;
esac
for p in "${patches[@]}"; do git -C "$W" apply --check --index "$p"; git -C "$W" apply --index "$p"; done
date="$(git -C "$W" show -s --format=%cI "$BASE")"
GIT_AUTHOR_NAME='Tria scoped test fixture' GIT_AUTHOR_EMAIL='ci@users.noreply.github.com' GIT_COMMITTER_NAME='Tria scoped test fixture' GIT_COMMITTER_EMAIL='ci@users.noreply.github.com' GIT_AUTHOR_DATE="$date" GIT_COMMITTER_DATE="$date" git -C "$W" -c commit.gpgsign=false -c i18n.commitEncoding=UTF-8 commit --quiet --no-verify -m "R102 isolated NEW $lane tests and product"
test "$(git -C "$W" rev-parse HEAD^)" = "$BASE"
case "$lane" in
cpu) expected=93168ee24796e8842a3565bc0dc2a3a080d0afcb;;
gpu) expected=eb9519b99b76c035f60e7124d07025e563992cd4;;
geometry) expected=a87ad334e1d30f5a67cd24f3d5b3b43782096823;;
assets) expected=84658d8ae87b7572e753e6a5a70e5198f6b8b8d6;;
web) expected=4b3e1020d55b2320dc97ec3c49c06a499c318f15;;
esac
test "$(git -C "$W" rev-parse HEAD^{tree})" = "$expected"
git -C "$W" rev-parse HEAD HEAD^{tree}
test -z "$(git -C "$W" status --porcelain --untracked-files=no)"
