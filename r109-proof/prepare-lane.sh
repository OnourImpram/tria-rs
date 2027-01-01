#!/usr/bin/env bash
set -euo pipefail
B=d2ce05970fe1e72fd85031e0190c756adf1bfb98
P=$(realpath "$1"); L=$2
[[ ! -e "$L" ]]
[[ $(git rev-parse "$B^{tree}") == 4714661f803ed381b5c853979b78e7e261266b55 ]]
(cd "$P"; sha256sum --strict -c SHA256SUMS)
git worktree add --detach "$L" "$B"
cd "$L"
git apply --check "$P/studio-new.patch"
git apply --index "$P/studio-new.patch"
git diff --cached --check
[[ $(git write-tree) == c902d89b79dcb89312d080b8c1b05552f0f05afe ]]
git -c user.name='Tria NEW evidence' -c user.email='tria-ci@users.noreply.github.com' commit -m 'R109 isolated Studio NEW evidence lane'
[[ $(git show -s --format=%P HEAD) == "$B" ]]
[[ $(git rev-parse HEAD^{tree}) == c902d89b79dcb89312d080b8c1b05552f0f05afe ]]
[[ -z $(git status --porcelain) ]]
git rev-parse HEAD HEAD^{tree} HEAD^
