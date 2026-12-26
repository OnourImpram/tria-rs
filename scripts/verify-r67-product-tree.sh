#!/usr/bin/env bash
set -euo pipefail
P=6fcbd6aca68196b8c8aba6d562fad95a42fe9947
T=351ca0d0a81434eab5c1a3bb4d1f402ad47c1941
test "$(git rev-parse HEAD^)" = "$P"
test "$(git rev-parse "$P^{tree}")" = "$T"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - "$P" <<'PY'
import subprocess,sys
P=sys.argv[1]
d=set(subprocess.check_output(['git','diff','--name-status',P,'HEAD']).decode().splitlines())
expected={
 'M\t.github/workflows/ci.yml',
 'A\t.github/workflows/r67-combined-build.yml',
 'A\tscripts/r67-fresh-host/old-installed.receipt.json',
 'A\tscripts/r67-fresh-host/old-source.receipt.json',
 'A\tscripts/r67-fresh-host/strict.py',
 'A\tscripts/r67-studio-guide-host/run-r67-corrected-studio.sh',
 'A\tscripts/verify-r67-product-tree.sh',
}
assert d==expected,(sorted(d),sorted(expected))
PY
sha256sum -c <<'PIN'
e367e3dcd14f3de7dc0a4d264399891eed9b285769c0e8b9f0212e48f3ecb2d9  .github/workflows/r67-combined-build.yml
33f10bb1abe9344429accf29cca02a871c28f7a517895646bbe9edbaf01d862f  scripts/r67-fresh-host/old-installed.receipt.json
6bf3e402d61b2f3461ad2fbeb28d82b2cbc6ff3721a1fd5e27da68eb49a52b80  scripts/r67-fresh-host/old-source.receipt.json
33e6af7f789d58a3140577e68357a87ba52c60cc67945f09ed10aad8f96c3057  scripts/r67-fresh-host/strict.py
e0ae449e68103f59c17179d965228a6b9e215bbdca1c2b1da1656ee00313e6ea  scripts/r67-studio-guide-host/run-r67-corrected-studio.sh
PIN
printf 'exact_product=%s tree=%s helper=%s\n' "$P" "$T" "$GITHUB_SHA"
