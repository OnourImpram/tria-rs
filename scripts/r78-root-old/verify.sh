#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git show -s --format=%P HEAD)" = 23be97ba7bf73a95b1c237712fbca968f81b9129
test "$(git rev-parse 'HEAD^^{tree}')" = 3fcac4697ad0be97afe9bbaa6ceca51f7786c8fa
test "$(git show -s --format=%P HEAD^)" = 860977d59977eb43b973dde5b2b6e5995aa0b95c
test "$(git rev-parse 'HEAD~2^{tree}')" = fd949c44a2362553485cae86de718d832626a163
test -z "$(git status --porcelain --untracked-files=all)"
git diff --name-status --no-renames HEAD^ HEAD | LC_ALL=C sort -k2,2 | cmp - scripts/r78-root-old/paths.txt
sha256sum -c scripts/r78-root-old/helper-pins.sha256
git show -s --format='%H %T %P' HEAD HEAD^ HEAD~2
