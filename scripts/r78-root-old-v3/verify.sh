#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-parse HEAD^)" = b7d348a21d9c8b365ecb098ec521f386bc06b5ae
test "$(git rev-parse HEAD^^{tree})" = 1d7eb61c87d0ab39e5d31f7469d35c19473c648b
test "$(git rev-parse HEAD~2)" = 23be97ba7bf73a95b1c237712fbca968f81b9129
test "$(git rev-parse HEAD~3)" = 860977d59977eb43b973dde5b2b6e5995aa0b95c
test "$(git rev-list --parents -n 1 HEAD | wc -w)" = 2
diff -u <(printf '%s\n' '.github/workflows/ci.yml' 'scripts/r78-root-old-v3/helper-pins.sha256' 'scripts/r78-root-old-v3/verify.sh' 'scripts/r78-sdk-raw-point-pixel-old/run-r78-raw-point-pixel-old.py') <(git diff --name-only HEAD^ HEAD | LC_ALL=C sort)
test -z "$(git status --porcelain --untracked-files=all)"
sha256sum -c scripts/r78-root-old-v3/helper-pins.sha256
printf '%s\n' 'V3 helper provenance and exact path delta verified.'
