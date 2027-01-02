#!/usr/bin/env bash
set -euo pipefail
test "$#" = 3
P=$(realpath "$1"); kind=$2; L=$(realpath -m "$3")
B=a1798a619b5c45fdc63608cd39a7bdc0e00757b9
case "$kind" in
 cpu) T=369eb7dd10d7cb168b758793d6c1e3029ff0a27f ;;
 geometry) T=f3e71e10c85fabbb818129d33da12884cb75c522 ;;
 assets) T=fe4efc86e3f102ddc0279ab78aa76608226b3b28 ;;
 gpu) T=6b5640a8bb9efded4c162d16bd469893ef2edd57 ;;
 *) exit 2 ;;
esac
test ! -e "$L"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse "$B^{tree}")" = cd84db6f966eb2054f1983cbd05b91e4affdc9f2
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
git -c commit.gpgsign=false commit -m "Exact R112 NEW $kind product+frozen lane"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse HEAD^{tree})" = "$T"
test -z "$(git status --porcelain)"
git rev-parse HEAD HEAD^{tree} HEAD^
git diff --name-status "$B" HEAD
git diff --name-only -z "$B" HEAD | xargs -0 -r sha256sum
