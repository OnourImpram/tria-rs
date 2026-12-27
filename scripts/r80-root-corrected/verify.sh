#!/usr/bin/env bash
set -euo pipefail
cd "${1:-$PWD}"
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git rev-list --parents -n1 HEAD)" = "$GITHUB_SHA 3655496ad184d278b2dc80e9c1e6fb333362ca32"
test "$(git rev-parse 'HEAD^^{tree}')" = db72a6df632e4ffb3c33490a935333c59c2b65f8
test "$(git rev-list --parents -n1 HEAD^)" = "3655496ad184d278b2dc80e9c1e6fb333362ca32 bde819bc5e7f62cba13189f6cc0b0e7b6e95d9d6"
test "$(git rev-parse 'HEAD~2^{tree}')" = 2a5f9b3b77d925d8238afae3d64aa02055bf6455
test "$(git rev-list --parents -n1 HEAD~2)" = "bde819bc5e7f62cba13189f6cc0b0e7b6e95d9d6 945b3df848d97765d74be01420bf1ff7710e8a65"
test "$(git rev-parse 'HEAD~3^{tree}')" = 97136e91257989af5ece48be139bc3da79e54884
test "$(git rev-list --parents -n1 HEAD~3)" = "945b3df848d97765d74be01420bf1ff7710e8a65 aee7c37ea6ec578dee799097fe0ab5b569d3ded1"
test "$(git rev-parse 'HEAD~4^{tree}')" = d8b9a8181076afda566c9b29bdca7289424b5d82
test "$(git rev-parse '838d547445bb869769c242b3ccc2e8f65d4208c9^{tree}')" = efc9fbb52e9895115d954ec7892850e0a8fee253
test "$(git rev-list --parents -n1 838d547445bb869769c242b3ccc2e8f65d4208c9)" = "838d547445bb869769c242b3ccc2e8f65d4208c9 945b3df848d97765d74be01420bf1ff7710e8a65"
test -z "$(git status --porcelain --untracked-files=all)"
printf '%s  %s\n' "${2:?expected helper manifest digest}" scripts/r80-root-corrected/helper-pins.sha256 | sha256sum -c -
git diff --name-status --no-renames HEAD^ HEAD | LC_ALL=C sort -k2,2 | cmp - scripts/r80-root-corrected/paths.txt
sha256sum -c scripts/r80-root-corrected/helper-pins.sha256
sha256sum -c scripts/r80-root-corrected/source-pins.sha256
git show -s --format='%H %T %P' HEAD HEAD^ HEAD~2 HEAD~3 HEAD~4
