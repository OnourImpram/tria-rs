#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = fc26e3abacc2515e476b041dee568710e8231e1b
test "$(git rev-parse 'HEAD~1^{tree}')" = 491dbeae77bb045123793d92f1a2d93a55ffc55a
test "$(git rev-parse HEAD~2)" = 4badf9561f3106e440af434c1c0a82158898816f
test "$(git rev-parse 'HEAD~2^{tree}')" = cb6844444b7ff4fa138502883a25961028c0147e
test -z "$(git status --porcelain --untracked-files=no)"
git log -3 --format='%H %T %P'
