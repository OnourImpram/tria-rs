#!/usr/bin/env bash
set -euo pipefail
product=c68ffdb348b72229adec4704c311289ce072938b
tree=cf3a36becbc0ce3f5839aa2890982e8e289ef6a6
v1=bc7b3496fb844531c2eab5213cf4e93b8fe5ec11
v1tree=18243444943b1e362748fdb14f483b02126ce4f1
fixture=crates/tria-render/tests/r63_baked_lightmap_support/mod.rs
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$product"
test "$(git rev-parse "$product^{tree}")" = "$tree"
test "$(git rev-parse "$product^")" = "$v1"
test "$(git rev-parse "$v1^{tree}")" = "$v1tree"
test "$(git diff --name-status "$v1" "$product")" = "$(printf 'M\t%s' "$fixture")"
test "$(git rev-parse "$v1:$fixture")" = 48793bb09ebbf7dd3c673e0911667e350e83789d
test "$(git rev-parse "$product:$fixture")" = 7c836a2d33cf67cfc4c712d9fc729be89adf456c
test -z "$(git status --porcelain --untracked-files=no)"
paths=scripts/r63-native-focused-helper-paths.txt
actual=$(git diff-tree --no-commit-id --name-status -r HEAD^ HEAD | LC_ALL=C sort)
expected=$({ printf 'M\t.github/workflows/ci.yml\n'; while IFS= read -r path; do
 [[ $path =~ ^(\.github/workflows/|scripts/)[A-Za-z0-9._/-]+$ && $path != .github/workflows/ci.yml && $path != *..* ]]
 printf 'A\t%s\n' "$path"
done < "$paths"; } | LC_ALL=C sort)
test "$actual" = "$expected"
test "$(sort -u "$paths" | wc -l)" -eq "$(wc -l < "$paths")"
temp_index=$(mktemp "${RUNNER_TEMP:-/tmp}/r63-native-focused.XXXXXX");rm -f "$temp_index";trap 'rm -f "$temp_index"' EXIT
export GIT_INDEX_FILE="$temp_index"
git read-tree HEAD
while IFS= read -r path; do git update-index --force-remove -- "$path"; done < "$paths"
ci=$(git rev-parse "$product:.github/workflows/ci.yml")
git update-index --add --cacheinfo "100644,$ci,.github/workflows/ci.yml"
test "$(git write-tree)" = "$tree"
printf 'helper=%s\nhelper_tree=%s\nproduct=%s\nproduct_tree=%s\nprevious_actual_source=%s\nprevious_actual_tree=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$product" "$tree" "$v1" "$v1tree"
