#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git show -s --format=%P HEAD)" = ba75d9d6c4817d943e17d0e7dd5578691ad0b018
test "$(git rev-parse 'HEAD^^{tree}')" = c55d977e3bf45125f162f242ece00cec75e5e951
test "$(git show -s --format=%P HEAD^)" = a36f07a7518b4dc631627225895ff6f54f23f13c
test "$(git rev-parse 'HEAD~2^{tree}')" = 7b8f113a5c4f366cd998b1acbb37eab0e4617496
test -z "$(git status --porcelain)"
git diff --name-status HEAD^ HEAD | LC_ALL=C sort -k2,2 | cmp - scripts/r75-root-old/paths.txt
sha256sum -c scripts/r75-root-old/helper-pins.sha256
git show -s --format='%H %T %P' HEAD HEAD^ HEAD~2
