#!/usr/bin/env bash
set -euo pipefail
test "$#" = 3
P=$(realpath "$1"); kind=$2; L=$(realpath -m "$3")
B=216041ab156f258a369b1abb935aad893f6b170b
case "$kind" in
 cpu) T=451ceb870f75188b3bc779ab6681f206b3095af6 ;;
 geometry) T=19da2a353b688183ec95cb62a75001cde2d79c05 ;;
 gpu) T=714b3b0cd3ca74ce24e336f3df462598e6149206 ;;
 assets) T=094ebc6953643b73e60d12125f500e6105a9c2aa ;;
 *) exit 2 ;;
esac
test ! -e "$L"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse "$B^{tree}")" = 74d0b1ee4c965c1f42ec7ac8c30ef1fec443cee1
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
git -c commit.gpgsign=false commit -m "Exact R114 NEW $kind test-only lane"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse HEAD^{tree})" = "$T"
test -z "$(git status --porcelain)"
git rev-parse HEAD HEAD^{tree} HEAD^
git diff --name-status "$B" HEAD
git diff --name-only -z "$B" HEAD | xargs -0 -r sha256sum
