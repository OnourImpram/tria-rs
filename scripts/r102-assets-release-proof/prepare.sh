#!/usr/bin/env bash
set -euo pipefail
B=b81ccdda7a5fadb7279e458c78d9221f6ff46bf8
TREE=657013538b8b25164c4825a58be728d27a81737f
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse HEAD^^{tree})" = "$TREE"
test -z "$(git status --porcelain --untracked-files=no)"
H="$PWD/scripts/r102-assets-release-proof"
sha256sum --strict -c "$H/pins.sha256"
git diff --name-only "$B" HEAD | while IFS= read -r f; do
 case "$f" in .github/workflows/ci.yml|scripts/r102-assets-release-proof/*) ;; *) exit 2;; esac
done
W="$RUNNER_TEMP/lane"
test ! -e "$W"
git worktree add --detach "$W" "$B"
git -C "$W" apply --check --index "$H/r102-pcd-rgba-old-only.patch"
git -C "$W" apply --index "$H/r102-pcd-rgba-old-only.patch"
git -C "$W" -c user.name='Tria scoped test fixture' -c user.email='ci@users.noreply.github.com' commit --quiet -m 'R102 frozen OLD assets test only'
test "$(git -C "$W" rev-parse HEAD^{tree})" = ea2932f46435dc45cd68cec2fff4df95a4af5678
test -z "$(git -C "$W" status --porcelain)"
git -C "$W" rev-parse HEAD HEAD^{tree}
python3 -B "$H/test-verifier-v2.py"
