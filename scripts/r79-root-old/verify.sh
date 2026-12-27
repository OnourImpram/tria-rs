#!/usr/bin/env bash
set -euo pipefail
cd "${1:-$PWD}"
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git show -s --format=%P HEAD)" = 6bbf90e7daf049aaf6722d65b7e3dce1604c5016
test "$(git rev-parse 'HEAD^{tree}')" != 358bb8515c16cc569a09e4571076655c2748f73f
test "$(git rev-parse 'HEAD^^{tree}')" = 358bb8515c16cc569a09e4571076655c2748f73f
test "$(git show -s --format=%P HEAD^)" = 8fd6b8092151333c07eede2b0e9185e54edaaa2d
test "$(git rev-parse 'HEAD~2^{tree}')" = af237bc0b3216c99d833d899db7d77f8b7fc6920
test -z "$(git status --porcelain --untracked-files=all)"
test -n "${2:?expected helper manifest digest}"
printf '%s  %s\n' "$2" scripts/r79-root-old/helper-pins.sha256 | sha256sum -c -
git diff --name-status --no-renames HEAD^ HEAD | LC_ALL=C sort -k2,2 | cmp - scripts/r79-root-old/paths.txt
sha256sum -c scripts/r79-root-old/helper-pins.sha256
git show -s --format='%H %T %P' HEAD HEAD^ HEAD~2
