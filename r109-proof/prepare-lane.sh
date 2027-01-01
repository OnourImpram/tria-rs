#!/usr/bin/env bash
set -euo pipefail
B=d2ce05970fe1e72fd85031e0190c756adf1bfb98
P=$(realpath "$1"); L=$2; expected=${3:-}; shift 3
[[ ! -e "$L" ]]
[[ "$expected" =~ ^[0-9a-f]{40}$ ]]
[[ $(git rev-parse "$B^{tree}") == 4714661f803ed381b5c853979b78e7e261266b55 ]]
(cd "$P"; sha256sum --strict -c SHA256SUMS)
git worktree add --detach "$L" "$B"
cd "$L"
for p in "$@"; do git apply --check "$P/$p"; git apply --index "$P/$p"; done
git diff --cached --check
[[ $(git write-tree) == "$expected" ]]
git -c user.name='Tria NEW evidence' -c user.email='tria-ci@users.noreply.github.com' commit -m 'R109 isolated NEW product + frozen test lane'
[[ $(git show -s --format=%P HEAD) == "$B" ]]
[[ $(git rev-parse HEAD^{tree}) == "$expected" ]]
[[ -z $(git status --porcelain) ]]
git rev-parse HEAD HEAD^{tree} HEAD^
