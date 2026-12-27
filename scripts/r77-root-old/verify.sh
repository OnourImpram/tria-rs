#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git show -s --format=%P HEAD)" = 2e391e6c66dba52570a9d27afa7ab7ee95acef8a
test "$(git rev-parse 'HEAD^^{tree}')" = b22202b6c3970cd533a9db6e6d639b03d819b934
test "$(git show -s --format=%P HEAD^)" = e49421299acf045a49c0c4cb439e5ef04e20bbf7
test "$(git rev-parse 'HEAD~2^{tree}')" = 6c0ead82cf1b24d18a8de014d54bfc0d5c090bf6
test -z "$(git status --porcelain --untracked-files=all)"
git diff --name-status --no-renames HEAD^ HEAD | LC_ALL=C sort -k2,2 | cmp - scripts/r77-root-old/paths.txt
sha256sum -c scripts/r77-root-old/helper-pins.sha256
git show -s --format='%H %T %P' HEAD HEAD^ HEAD~2
