#!/usr/bin/env bash
set -euo pipefail
p=a7363f69890e6ec1c6b93aa88b340a1c51c60e7f
base=7d3a5a56d7a3a470e930f78ccfe04a30d96c20cd
[[ $(git rev-parse HEAD) = "$GITHUB_SHA" && $(git rev-parse HEAD^) = "$p" ]]
[[ $(git rev-parse "$p^{tree}") = 5c2778c256a0ad6c46c0cd38761af92e6360e934 ]]
[[ $(git rev-parse "$p^") = 9c27935520c8ac76b35fe1556f008f704603346e ]]
[[ $(git rev-parse "$base^{tree}") = 9584d87ed75e6c1ee58935bb0ba0630d9d95c39c ]]
git merge-base --is-ancestor "$base" "$p"
[[ -z $(git status --porcelain --untracked-files=no) ]]
python3 - <<'PY'
import subprocess
G=lambda *a:subprocess.check_output(['git',*a]).decode().splitlines()
a=G('diff','--name-status','HEAD^','HEAD')
assert set(a)=={'M\t.github/workflows/ci.yml','A\t.github/workflows/r66-combined-build.yml','A\tscripts/verify-r66-product-tree.sh','A\tscripts/r66-studio-shortcut-host/run-corrected.sh'},a
PY
printf 'R66 normalized candidate=%s tree=%s helper=%s helper_tree=%s\n' "$p" "$(git rev-parse "$p^{tree}")" "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})"
