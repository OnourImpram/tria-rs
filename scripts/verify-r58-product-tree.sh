#!/usr/bin/env bash
# Temporary helper only. Root binds exact product tree and helper-only additions
# before any launch. Reconstructs the product tree in a disposable index.
set -euo pipefail
expected="6cbbcf09d01a4ec79b128b869d75a2f3ba4bca60"
old_ci="6970f699fae3860ebb90243dfc1cc3b2ac8ee12c"
helper_paths=(
  ".github/workflows/r58-fresh.yml"
  ".github/workflows/r58-native.yml"
  "scripts/run-r58-combined-gpu.sh"
  "scripts/verify-r58-combined-gpu.py"
  "scripts/verify-r58-full4-native-v2.py"
  "scripts/verify-r58-native-combined.py"
  "scripts/verify-r58-product-tree.sh"
)
[[ "$expected" =~ ^[0-9a-f]{40}$ ]] || { echo 'Unbound exact product tree'; exit 2; }
[[ -n "${GITHUB_SHA:-}" && "$(git rev-parse HEAD)" == "$GITHUB_SHA" ]] || exit 2
test -z "$(git status --porcelain --untracked-files=no)"
test "$(git cat-file -t "$old_ci")" = blob
temp_index="$(mktemp "${RUNNER_TEMP:-/tmp}/r58-product-index.XXXXXX")"
rm -f "$temp_index"
trap 'rm -f "$temp_index"' EXIT
export GIT_INDEX_FILE="$temp_index"
git read-tree HEAD
for path in "${helper_paths[@]}"; do
  [[ "$path" != "__R58_HELPER_ADDITIONS__" ]] || exit 2
  git ls-files --error-unmatch -- "$path" > /dev/null
  git update-index --force-remove -- "$path"
done
git update-index --add --cacheinfo "100644,$old_ci,.github/workflows/ci.yml"
actual="$(git write-tree)"
printf 'head=%s\nhelper_tree=%s\nexpected_product_tree=%s\nreconstructed_product_tree=%s\n' \
  "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$expected" "$actual"
printf 'helper_added=%s\n' "${helper_paths[@]}"
printf 'ci_restored_blob=%s\n' "$old_ci"
test "$actual" = "$expected"
