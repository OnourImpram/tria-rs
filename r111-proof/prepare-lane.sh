#!/usr/bin/env bash
set -euo pipefail
test "$#" = 3
P=$(realpath "$1"); kind=$2; L=$(realpath -m "$3")
B=6d7f1c722cfc0820a4e9d3ae88d59a197d1b08ec
case "$kind" in
 cpu) T=d3e99a0266940e30385c49d411b4fb39cb3697d7 ;;
 geometry) T=a35cec4886cb7e52186490da3a194ff2fc8ac23d ;;
 assets) T=901f8965c27f140597886409eaa9678f160d367e ;;
 gpu) T=c4aa27acb4a6c48f8d2b13c05d6de12fc17bb441 ;;
 *) exit 2 ;;
esac
test ! -e "$L"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse "$B^{tree}")" = f2a2d82a23136298f314217fc44ac2c57216ee90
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
export GIT_AUTHOR_DATE='2027-01-01T00:00:00Z'
export GIT_COMMITTER_DATE='2027-01-01T00:00:00Z'
git -c commit.gpgsign=false commit -m "Exact R111 OLD $kind test-only lane"
test "$(git show -s --format=%P HEAD)" = "$B"
test "$(git rev-parse HEAD^{tree})" = "$T"
test -z "$(git status --porcelain)"
git rev-parse HEAD HEAD^{tree} HEAD^
git diff --name-status "$B" HEAD
git diff --name-only -z "$B" HEAD | xargs -0 -r sha256sum
