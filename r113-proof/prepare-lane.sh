#!/usr/bin/env bash
set -euo pipefail
test "$#" = 3
P=$(realpath "$1"); kind=$2; L=$(realpath -m "$3")
B=5c8f6df580a7ec0de5c11ef91f217d457dc209e2
case "$kind" in
 splat) T=373b21c7ddd1fb96ba9c43cd544b6f9ecbf2b345 ;;
 geometry) T=f93ee99c8970968819e00270b21988cbb20acfe7 ;;
 assets) T=981d25ae557f78b8ae613e7107d80e5568d1a743 ;;
 gpu) T=408797f055f06d34d91644faeb4529587f256c15 ;;
 *) exit 2 ;;
esac
test ! -e "$L"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse "$B^{tree}")" = aedba1285cc0ff9d21ed8fe21987e50e21efc95f
test -z "$(git status --porcelain)"
git worktree add --detach "$L" "$B"
cd "$L"
git apply --check "$P/$kind/lane.patch"
git apply --index "$P/$kind/lane.patch"
git diff --cached --check
test "$(git write-tree)" = "$T"
export GIT_AUTHOR_NAME='Tria proof lane'
export GIT_AUTHOR_EMAIL='tria-ci@users.noreply.github.com'
export GIT_COMMITTER_NAME='Tria proof lane'
export GIT_COMMITTER_EMAIL='tria-ci@users.noreply.github.com'
export GIT_AUTHOR_DATE='2027-01-02T00:00:00Z'
export GIT_COMMITTER_DATE='2027-01-02T00:00:00Z'
git -c commit.gpgsign=false commit -m "Exact R113 OLD $kind test-only lane"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse HEAD^{tree})" = "$T"
test -z "$(git status --porcelain)"
git rev-parse HEAD HEAD^{tree} HEAD^
git diff --name-status "$B" HEAD
git diff --name-only -z "$B" HEAD | xargs -0 -r sha256sum
