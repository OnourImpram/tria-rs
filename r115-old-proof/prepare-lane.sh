#!/usr/bin/env bash
set -euo pipefail
test "$#" = 3
P=$(realpath "$1"); kind=$2; L=$(realpath -m "$3")
B=c2bf5088267ff9f70fe34e796b69641b6cba8970
case "$kind" in
 cpu) T=2ae0702caf5e70dfeb7f93593f691d63e615d169 ;;
 geometry) T=6a0630fd011b9268ace43f3172eb83aa420b6eed ;;
 assets) T=2bd4ac3e9c6037988f0ed13868566f967f20be1e ;;
 gpu) T=c0ea907f7b907f186b9874cfda346a7e80a0aa5e ;;
 *) exit 2 ;;
esac
test ! -e "$L"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse "$B^{tree}")" = f90fb1350b11dc77841001ec6c92aa2e0d1ee3ae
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
git -c commit.gpgsign=false commit -m "Exact R115 OLD $kind test-only lane"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse HEAD^{tree})" = "$T"
test -z "$(git status --porcelain)"
git rev-parse HEAD HEAD^{tree} HEAD^
git diff --name-status "$B" HEAD
git diff --name-only -z "$B" HEAD | xargs -0 -r sha256sum
