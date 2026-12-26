#!/usr/bin/env bash
set -euo pipefail
P=fb18ce742159d1e5b6d1fe89dd72b1ec5492db30
T=ca73d694dd416684439cb756c54a0b37c48e1324
test "$(git rev-parse HEAD^)" = "$P"
test "$(git rev-parse "$P^{tree}")" = "$T"
test "$(git rev-parse HEAD)" = "$GITHUB_SHA"
test -z "$(git status --porcelain --untracked-files=no)"
python3 -B - "$P" <<'PYGUARD'
import subprocess,sys
P=sys.argv[1]
d=set(subprocess.check_output(['git','diff','--name-status',P,'HEAD']).decode().splitlines())
expected={'A\t.github/workflows/r68-combined-build.yml',
'A\tscripts/r68-fresh-host/old-installed.receipt.json',
'A\tscripts/r68-fresh-host/old-source.receipt.json',
'A\tscripts/r68-fresh-host/strict.py',
'A\tscripts/r68-sdk-corrected/r68-sdk-corrected-proof.py',
'A\tscripts/r68-studio-wgsl-host/run-r68-corrected-studio-v4.sh',
'A\tscripts/verify-r68-product-tree.sh',
'M\t.github/workflows/ci.yml'}
assert d==expected,(sorted(d),sorted(expected))
PYGUARD
sha256sum -c <<'PIN'
6f3aace5a9a41fb7f97f161bc79a9c005c1e2122e1b5ec92a1dc80b50de6c8a8  .github/workflows/r68-combined-build.yml
33f10bb1abe9344429accf29cca02a871c28f7a517895646bbe9edbaf01d862f  scripts/r68-fresh-host/old-installed.receipt.json
6bf3e402d61b2f3461ad2fbeb28d82b2cbc6ff3721a1fd5e27da68eb49a52b80  scripts/r68-fresh-host/old-source.receipt.json
3abe90190b57a271db81f185cc52caf3df1e33385e41c29cbde6d0fb5477c7eb  scripts/r68-fresh-host/strict.py
5f87151d9c1451db51ac765d4fa42b576ee5e3f59c8706669b42ef4f43ca6b6d  scripts/r68-studio-wgsl-host/run-r68-corrected-studio-v4.sh
14d3001379b0d9af199cf7c18051c1d114c3128481d330a394760317fa8ea10e  scripts/r68-sdk-corrected/r68-sdk-corrected-proof.py
PIN
printf 'exact_product=%s tree=%s helper=%s\n' "$P" "$T" "$GITHUB_SHA"
