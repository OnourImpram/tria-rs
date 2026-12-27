#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
cd "$(git rev-parse --show-toplevel)"
base='a837d11f73cedea0d6efe2c257f95d4c05bf04f6'
base_tree='94c52e26b9260dcc0d850b0f1d0b11f0f404cee7'
canonical='55e59fff3ba7f4875c1a10048be969ee763255d1'
canonical_tree='89282801b5747fc7c334eddbef9bb63418647cf2'
test "$(git show -s --format=%P HEAD)" = "$canonical"
test "$(git show -s --format=%P "$canonical")" = "$base"
test "$(git rev-parse "$canonical^{tree}")" = "$canonical_tree"
test "$(git rev-parse "$base^{tree}")" = "$base_tree"
test -z "$(git status --porcelain --untracked-files=no)"
p=scripts/r82-root-old
diff -u "$p/source-paths.txt" <(git diff --name-only "$base" "$canonical" | LC_ALL=C sort)
diff -u "$p/helper-paths.txt" <(git diff --name-only "$canonical" HEAD | LC_ALL=C sort)
test "$(wc -l < "$p/source-paths.txt")" -eq 23
sha256sum --strict -c "$p/source-pins.sha256"
sha256sum --strict -c "$p/helper-pins.sha256"
printf 'R82_ROOT_OLD_EXACT helper=%s canonical=%s canonical_tree=%s base=%s paths=23\n' "$(git rev-parse HEAD)" "$canonical" "$canonical_tree" "$base"
