#!/usr/bin/env bash
set -euo pipefail
P=1105ffa48558997abfd95c08361d503d0f90591f
T=e97584520b66627d8913ee5940cb3ced49f77afc
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$P"
test "$(git rev-parse "$P^{tree}")" = "$T"
test "$(git rev-parse HEAD~2)" = 5e06d1cb5979f8d8a77f642a133db3b4bd663ca4
test "$(git rev-parse 'HEAD~2^{tree}')" = cb95479883a3ec3360e9d04d59d655f642b135e6
test "$(git rev-parse HEAD~3)" = ae342d6f644eae3ef43e2767bb369f26e3e54556
test "$(git rev-parse 'HEAD~3^{tree}')" = 4edae9efadc62cfbaf841abb26247d7116b969e6
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - "$P" <<'PYGUARD'
import subprocess,sys
p=sys.argv[1]
a=subprocess.check_output(['git','diff','--name-status',p,'HEAD']).decode().splitlines()
expected=['M\t.github/workflows/ci.yml', 'A\tscripts/r71-fresh-host/old-installed.receipt.json', 'A\tscripts/r71-fresh-host/old-source.receipt.json', 'A\tscripts/r71-fresh-host/strict.py', 'A\tscripts/r71-sdk-drawlayers-corrected/r71-drawlayers-corrected-proof.py', 'A\tscripts/r71-studio-edit-actions-host/run-r71-corrected-studio.sh', 'A\tscripts/verify-r71-product-tree.sh']
assert a==expected,(a,expected)
PYGUARD
sha256sum -c <<'PIN'
33f10bb1abe9344429accf29cca02a871c28f7a517895646bbe9edbaf01d862f  scripts/r71-fresh-host/old-installed.receipt.json
6bf3e402d61b2f3461ad2fbeb28d82b2cbc6ff3721a1fd5e27da68eb49a52b80  scripts/r71-fresh-host/old-source.receipt.json
88a7bb54a182794cb323e85df8ea0c7bb0ed71976af2c6fdb076707679633ea4  scripts/r71-fresh-host/strict.py
ac88764a9e9c53a4c0c4c6068b9f8ff05a2c9998901dfdb195dd84cb37ebdbba  scripts/r71-sdk-drawlayers-corrected/r71-drawlayers-corrected-proof.py
3cef73d6a138195832a9cedc7663e0094891cb479b37fa46c91a1f004f2b2bd9  scripts/r71-studio-edit-actions-host/run-r71-corrected-studio.sh
PIN
printf 'exact_product=%s tree=%s helper=%s\n' "$P" "$T" "$GITHUB_SHA"
