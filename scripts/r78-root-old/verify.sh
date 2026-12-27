#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git show -s --format=%P HEAD)" = a7a4923eb165f427b27b9c55055a26b60f91ec64
test "$(git rev-parse 'HEAD^^{tree}')" = 2afcc2ff2b523959bb059eafebf3351a3fc7ac91
test "$(git show -s --format=%P HEAD^)" = 860977d59977eb43b973dde5b2b6e5995aa0b95c
test "$(git rev-parse 'HEAD~2^{tree}')" = fd949c44a2362553485cae86de718d832626a163
test -z "$(git status --porcelain --untracked-files=all)"
git diff --name-status --no-renames HEAD^ HEAD | LC_ALL=C sort -k2,2 | cmp - scripts/r78-root-old/paths.txt
sha256sum -c scripts/r78-root-old/helper-pins.sha256
git show -s --format='%H %T %P' HEAD HEAD^ HEAD~2
