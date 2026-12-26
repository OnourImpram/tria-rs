#!/usr/bin/env bash
set -euo pipefail
: "${GITHUB_SHA:?}" "${ACCEPTED:?}" "${ACCEPTED_TREE:?}" "${TEST_SOURCE:?}" "${TEST_TREE:?}"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$TEST_SOURCE"
test "$(git rev-parse 'HEAD~1^{tree}')" = "$TEST_TREE"
test "$(git rev-parse HEAD~2)" = "$ACCEPTED"
test "$(git rev-parse 'HEAD~2^{tree}')" = "$ACCEPTED_TREE"
test -z "$(git status --porcelain --untracked-files=no)"
printf '%s\n' "actual exact lineage $GITHUB_SHA -> $TEST_SOURCE ($TEST_TREE) -> $ACCEPTED ($ACCEPTED_TREE)"
