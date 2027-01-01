#!/usr/bin/env bash
set -euo pipefail
ROOT="$(git rev-parse --show-toplevel)"
B=827fcf19ead697b1dbd6f53f69fdf1b98658bb22
BT=63e7d0e4fb8154e955d89b589541c2beff28cde1
H="$ROOT/scripts/r106-old-proof"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$B"
test "$(git rev-parse HEAD^^{tree})" = "$BT"
test "$(git rev-list --parents -n1 HEAD | wc -w)" = 2
test -z "$(git status --porcelain --untracked-files=no)"
(cd "$ROOT"; sha256sum --strict -c "$H/helper-pins.sha256")
git diff --name-only "$B" HEAD | while IFS= read -r f; do
 case "$f" in .github/workflows/ci.yml|scripts/r106-old-proof/*|scripts/r106-studio-gizmo-config/*) ;; *) echo "Unexpected scope: $f"; exit 2;; esac
done
lane="${1:?lane}"; W="${2:?new path}"
test ! -e "$W"; git worktree add --detach "$W" "$B"
case "$lane" in
cpu) patches=("$H/cpu/old.patch"); expected=bba0e8b15bd735e6ba1d7c538bddf4e89de52065;;
gpu) patches=("$H/gpu/old.patch"); expected=252d83d3ca317cbce17698290ad61cf4e01e0782;;
geometry) patches=("$H/geometry/old.patch"); expected=2189746317875d0298972e00e3d61fc8ff05c017;;
assets) patches=("$H/assets/native-old.patch"); expected=4ce2acc5a725021df6052bd8c88082d29442d559;;
web) patches=("$H/assets/web-old.patch" "$H/sdk/old.patch"); expected=28376dd01b18939bdf5de33447c045b8bd7264ce;;
sdk-native) patches=("$H/sdk/old.patch"); expected=ebba52e5a603c02aba1918442762680a19e296f9;;
studio) patches=(); expected="$BT";;
*) echo "Unknown or unfrozen lane $lane"; exit 2;;
esac
# Exact frozen test-only patch bytes, no whitespace normalization.
for p in "${patches[@]}"; do git -C "$W" apply --check --index --whitespace=nowarn "$p"; git -C "$W" apply --index --whitespace=nowarn "$p"; done
if ((${#patches[@]})); then
 GIT_AUTHOR_DATE=2027-01-01T01:14:00Z GIT_COMMITTER_DATE=2027-01-01T01:14:00Z git -C "$W" -c user.name='Tria scoped test fixture' -c user.email='ci@users.noreply.github.com' commit --quiet --no-verify -m "R106 frozen OLD $lane tests only"
 test "$(git -C "$W" rev-parse HEAD^)" = "$B"
 test "$(git -C "$W" rev-list --parents -n1 HEAD | wc -w)" = 2
else test "$(git -C "$W" rev-parse HEAD)" = "$B"; fi
test "$(git -C "$W" rev-parse HEAD^{tree})" = "$expected"
git -C "$W" rev-parse HEAD HEAD^{tree}
test -z "$(git -C "$W" status --porcelain --untracked-files=no)"
