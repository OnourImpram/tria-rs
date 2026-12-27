#!/usr/bin/env bash
set -euo pipefail
V='35034aeed9ebe88c396dc40a7f95110522b4b03b'
VT='9a4acaa8221c3abd5204d3f3c2e78b62ca0c62c3'
N='ca01ede01161b7949b21c2042e667687a916ae67'
NT='9a8198cc405fcd0783657d3a115e530511329fdd'
P='e403ee71bb84074e0be9cdc7a53a1937520e26aa'
PT='174b9c3d692a9625befd116214b84792417cc4e0'
T='23be97ba7bf73a95b1c237712fbca968f81b9129'
TT='3fcac4697ad0be97afe9bbaa6ceca51f7786c8fa'
B='860977d59977eb43b973dde5b2b6e5995aa0b95c'
BT='fd949c44a2362553485cae86de718d832626a163'
H="$PWD/scripts/r78-root-corrected"
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:-$(git rev-parse HEAD)}"
test "$(git rev-list --parents -n1 HEAD)" = "$(git rev-parse HEAD) $V"
test "$(git rev-parse "$V^{tree}")" = "$VT"
test "$(git rev-list --parents -n1 "$V")" = "$V $N"
diff -u <(printf "%s\n" packages/tria-web/test/r78-raw-point-pixel.test.mjs scripts/npm_consumer.py) <(git diff --name-only "$N" "$V" | LC_ALL=C sort)
test "$(git rev-parse "$N^{tree}")" = "$NT"
test "$(git rev-list --parents -n1 "$N")" = "$N $P"
test "$(git rev-parse "$P^{tree}")" = "$PT"
test "$(git rev-list --parents -n1 "$P")" = "$P $T"
test "$(git rev-parse "$T^{tree}")" = "$TT"
test "$(git rev-list --parents -n1 "$T")" = "$T $B"
test "$(git rev-parse "$B^{tree}")" = "$BT"
test "$(git diff --name-only "$P" "$N" | wc -l)" = 19
test "$(git diff --name-only "$T" "$P" | wc -l)" = 26
test "$(git diff --name-only "$B" "$V" | wc -l)" = 51
test "$(wc -l < "$H/product-source.sha256")" = 51
test -z "$(git status --porcelain --untracked-files=all)"
git diff --name-only "$V" HEAD | LC_ALL=C sort > "${RUNNER_TEMP:-/tmp}/r78-helper-actual-paths"
cmp "$H/paths.txt" "${RUNNER_TEMP:-/tmp}/r78-helper-actual-paths"
sha256sum -c "$H/product-source.sha256"
sha256sum -c "$H/helper-pins.sha256"
printf 'helper=%s\nhelper_tree=%s\nproduct=%s\nproduct_tree=%s\ntest=%s\ntest_tree=%s\nbase=%s\nbase_tree=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$V" "$VT" "$T" "$TT" "$B" "$BT"
