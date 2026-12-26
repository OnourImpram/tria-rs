#!/usr/bin/env bash
# Bind 8fde14f4b93fd726bcf4549baafc15af689c9d17 and fe3922f0d66c7a6ed97e951c349ab557426e36db to the exact immutable
# product commit/tree. Bind scripts/r61-helper-paths.txt to all exact added
# helper paths, including itself and this script. No unknown-path allowances.
set -euo pipefail
product='8fde14f4b93fd726bcf4549baafc15af689c9d17'
product_tree='fe3922f0d66c7a6ed97e951c349ab557426e36db'
[[ $product =~ ^[0-9a-f]{40}$ && $product_tree =~ ^[0-9a-f]{40}$ ]]
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$product"
test "$(git rev-parse HEAD~1^{tree})" = "$product_tree"
test -z "$(git status --porcelain --untracked-files=no)"
paths=scripts/r61-helper-paths.txt
test -s "$paths"
# No deletions, renames, or production path modifications beyond helper CI.
actual=$(git diff-tree --no-commit-id --name-status -r HEAD^ HEAD | LC_ALL=C sort)
expected=$({ printf 'M\t.github/workflows/ci.yml\n'; while IFS= read -r path; do
  [[ $path =~ ^(\.github/workflows/|scripts/)[A-Za-z0-9._/-]+$ ]]
  [[ $path != .github/workflows/ci.yml && $path != *..* ]]
  printf 'A\t%s\n' "$path"
done < "$paths"; } | LC_ALL=C sort)
test "$actual" = "$expected"
test "$(LC_ALL=C sort -u "$paths" | wc -l)" -eq "$(wc -l < "$paths")"
temp_index=$(mktemp "${RUNNER_TEMP:-/tmp}/r61-product-index.XXXXXX")
rm -f "$temp_index"
trap 'rm -f "$temp_index"' EXIT
export GIT_INDEX_FILE="$temp_index"
git read-tree HEAD
while IFS= read -r path; do git update-index --force-remove -- "$path"; done < "$paths"
ci=$(git rev-parse "$product:.github/workflows/ci.yml")
git update-index --add --cacheinfo "100644,$ci,.github/workflows/ci.yml"
actual_product=$(git write-tree)
printf 'helper=%s\nhelper_tree=%s\nproduct=%s\nexpected_product_tree=%s\nactual_product_tree=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$product" "$product_tree" "$actual_product"
test "$actual_product" = "$product_tree"
