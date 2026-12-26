#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git show -s --format=%P HEAD)" = 828ec12e9111a02294f862fdd2b588690f340864
test "$(git rev-parse 'HEAD^^{tree}')" = 720f9fafdea06aac35d14022f833a8549c42addb
test "$(git show -s --format=%P HEAD^)" = a36f07a7518b4dc631627225895ff6f54f23f13c
test "$(git rev-parse 'HEAD~2^{tree}')" = 7b8f113a5c4f366cd998b1acbb37eab0e4617496
test -z "$(git status --porcelain)"
git diff --name-status HEAD^ HEAD | LC_ALL=C sort -k2,2 | cmp - scripts/r75-root-old/paths.txt
sha256sum -c scripts/r75-root-old/helper-pins.sha256
git show -s --format='%H %T %P' HEAD HEAD^ HEAD~2
