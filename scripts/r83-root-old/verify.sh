#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
cd "$(git rev-parse --show-toplevel)"
base='db331d60c9483d7e58698197f5a393886e9b0063'
base_tree='29486d0027e82ad7bc3ec615d67f7d008941165d'
canonical='058af78723d7b598d5ed876f7de982ce379d6c7d'
canonical_tree='564061d55ce91c1477032f71eb716df5b9a01478'
test "$(git show -s --format=%P HEAD)" = "$canonical"
test "$(git show -s --format=%P "$canonical")" = "$base"
test "$(git rev-parse "$canonical^{tree}")" = "$canonical_tree"
test "$(git rev-parse "$base^{tree}")" = "$base_tree"
test -z "$(git status --porcelain --untracked-files=no)"
p=scripts/r83-root-old
diff -u "$p/source-paths.txt" <(git diff --name-only "$base" "$canonical" | LC_ALL=C sort)
diff -u "$p/helper-paths.txt" <(git diff --name-only "$canonical" HEAD | LC_ALL=C sort)
test "$(wc -l < "$p/source-paths.txt")" -eq 26
sha256sum --strict -c "$p/source-pins.sha256"
sha256sum --strict -c "$p/helper-pins.sha256"
printf 'R83_ROOT_OLD_EXACT helper=%s canonical=%s canonical_tree=%s base=%s paths=26\n' "$(git rev-parse HEAD)" "$canonical" "$canonical_tree" "$base"
