#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git show -s --format=%P HEAD)" = a5a865a1052fef64a7c505fbda098dedaf4d0653
test "$(git rev-parse 'HEAD^^{tree}')" = 14c53ff74ad55ea33d7cc46d821b01d5c5a4634a
test "$(git show -s --format=%P HEAD^)" = bc8082719da9b2deb2783336d0fc2f43494197af
test "$(git rev-parse 'HEAD~2^{tree}')" = da3490daade4c8552a3a8308cceedd94adedd483
test -z "$(git status --porcelain --untracked-files=all)"
git diff --name-status --no-renames HEAD^ HEAD | LC_ALL=C sort -k2,2 | cmp - scripts/r76-root-old/paths.txt
sha256sum -c scripts/r76-root-old/helper-pins.sha256
git show -s --format='%H %T %P' HEAD HEAD^ HEAD~2
