#!/usr/bin/env bash
set -euo pipefail
p=a413028575a6746786b2f58a7a7b0e30997cc143
[[ $(git rev-parse HEAD) = "$GITHUB_SHA" && $(git rev-parse HEAD^) = "$p" ]]
[[ $(git rev-parse "$p^{tree}") = 150c20bfe1cd77ff850ffa0acf218b825c47d3b3 ]]
[[ $(git rev-parse "$p^") = 33cd1d4a11c895aba135eced091a1abdbf9a67e1 ]]
[[ $(git rev-parse "$p^^") = b46e34af1b4206fe902ed731c4e2dd95e547bcfe ]]
[[ $(git rev-parse "$p^^^") = 22c2d1e88d75e8ddbb6477cce8add9b3a9d62b3b ]]
[[ -z $(git status --porcelain --untracked-files=no) ]]
python3 - <<'PY'
import subprocess
G=lambda *a:subprocess.check_output(['git',*a]).decode().splitlines()
a=G('diff','--name-status','HEAD^','HEAD')
assert set(a)=={'M\t.github/workflows/ci.yml','A\t.github/workflows/r65-combined-build.yml','A\tscripts/verify-r65-product-tree.sh'},a
PY
printf 'R65 normalized candidate=%s tree=%s helper=%s helper_tree=%s\n' "$p" "$(git rev-parse "$p^{tree}")" "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})"
