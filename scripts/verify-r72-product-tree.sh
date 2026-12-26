#!/usr/bin/env bash
set -euo pipefail
P=6a3780d0ab6e2833c5ecc208707b63fa663c771c
T=5ff561ed33390800b1a9ad3131e17ce6afd556ae
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test "$(git rev-parse HEAD^)" = "$P"
test "$(git rev-parse "$P^{tree}")" = "$T"
test "$(git rev-parse HEAD~2)" = 0a507219d79b7b5b16eea2b588d21fd1165615c2
test "$(git rev-parse 'HEAD~2^{tree}')" = c75ba58e6e47a09d49b376b093afcbae6341f95e
test "$(git rev-parse HEAD~3)" = 041c4a354b95fb56969fc8fb5ebc4992c8689754
test "$(git rev-parse 'HEAD~3^{tree}')" = 29e5caf04d22921650b47f0b8840fa7924159c11
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - "$P" <<'PYGUARD'
import subprocess,sys
a=subprocess.check_output(['git','diff','--name-status',sys.argv[1],'HEAD']).decode().splitlines()
expected=['M\t.github/workflows/ci.yml', 'A\tscripts/r72-first-local-glb-corrected/old-receipt.json', 'A\tscripts/r72-first-local-glb-corrected/verify-corrected.py', 'A\tscripts/r72-fresh-host/old-installed.receipt.json', 'A\tscripts/r72-fresh-host/old-source.receipt.json', 'A\tscripts/r72-fresh-host/strict.py', 'A\tscripts/r72-sdk-localworld-corrected/r72-localworld-corrected-proof.py', 'A\tscripts/verify-r72-product-tree.sh']
assert a==expected,(a,expected)
PYGUARD
sha256sum -c <<'PIN'
ea28e637becbbd4b9ad2a15543605068f717d7fe7b1f16736f1ca9de892c286a  scripts/r72-first-local-glb-corrected/old-receipt.json
be19acc89bceb1adc5910f8df072821748000f068a90e16368c31d69123ec39f  scripts/r72-first-local-glb-corrected/verify-corrected.py
33f10bb1abe9344429accf29cca02a871c28f7a517895646bbe9edbaf01d862f  scripts/r72-fresh-host/old-installed.receipt.json
6bf3e402d61b2f3461ad2fbeb28d82b2cbc6ff3721a1fd5e27da68eb49a52b80  scripts/r72-fresh-host/old-source.receipt.json
be2cf01006fb92f131518d65b256382a5e7b62778aa571ccdc0da22508b6f2c5  scripts/r72-fresh-host/strict.py
b114a86cf8483177161cf686529b70b35026c0eeef1603a5512459adb7493dcc  scripts/r72-sdk-localworld-corrected/r72-localworld-corrected-proof.py
PIN
printf 'exact_product=%s tree=%s helper=%s\n' "$P" "$T" "$GITHUB_SHA"
