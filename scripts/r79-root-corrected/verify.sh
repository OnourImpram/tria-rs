#!/usr/bin/env bash
set -euo pipefail
cd "${1:-$PWD}"
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git show -s --format=%P HEAD)" = 16eb9441e4401d88591f4a0a0eb8a0070370450f
test "$(git rev-parse 'HEAD^^{tree}')" = 9efa6ba34b86a4c842bd637de804ff666c209a94
test "$(git show -s --format=%P HEAD^)" = 102e15210068cc8468b59b5096d09abaf9b0182a
test "$(git rev-parse 'HEAD~2^{tree}')" = a8e43bb449c16488832d52426b75e0ca730edab4
test "$(git show -s --format=%P HEAD~2)" = 6bbf90e7daf049aaf6722d65b7e3dce1604c5016
test "$(git rev-parse 'HEAD~3^{tree}')" = 358bb8515c16cc569a09e4571076655c2748f73f
test "$(git show -s --format=%P HEAD~3)" = 8fd6b8092151333c07eede2b0e9185e54edaaa2d
test "$(git rev-parse 'HEAD~4^{tree}')" = af237bc0b3216c99d833d899db7d77f8b7fc6920
test "$(git rev-parse 'bad67c049cb410f9e84fe28713bdc5720d327a2b^{tree}')" = 95a4e49365125a8198078a88fdc2fed7487d740e
test "$(git show -s --format=%P bad67c049cb410f9e84fe28713bdc5720d327a2b)" = 8fd6b8092151333c07eede2b0e9185e54edaaa2d
test "$(git diff --name-only bad67c049cb410f9e84fe28713bdc5720d327a2b 6bbf90e7daf049aaf6722d65b7e3dce1604c5016)" = scripts/r79-studio-post-capability/post-browser.cjs
test -z "$(git status --porcelain --untracked-files=all)"
printf '%s  %s\n' "${2:?expected helper manifest digest}" scripts/r79-root-corrected/helper-pins.sha256 | sha256sum -c -
git diff --name-status --no-renames HEAD^ HEAD | LC_ALL=C sort -k2,2 | cmp - scripts/r79-root-corrected/paths.txt
sha256sum -c scripts/r79-root-corrected/helper-pins.sha256
sha256sum -c scripts/r79-root-corrected/source-pins.sha256
git show -s --format='%H %T %P' HEAD HEAD^ HEAD~2 HEAD~3 HEAD~4
