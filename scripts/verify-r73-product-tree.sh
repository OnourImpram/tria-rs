#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-list --parents -n1 HEAD)" = "$GITHUB_SHA b1047254ed17639074ad47a3ed8b97ddc547c6cb"
test "$(git rev-parse HEAD~1^{tree})" = 7d4739e9fc502775976f703417cb003490c5f341
test "$(git rev-parse HEAD~2)" = 3ef5bfad0204da1737c35c3f22e3f63b4bfff521
test "$(git rev-parse HEAD~2^{tree})" = b240311260e01a152a8267314d7c262d41898b05
test "$(git rev-parse HEAD~3)" = 35883656d2d52ea254f0543942811adbe2f772d0
test "$(git rev-parse HEAD~3^{tree})" = d7e97a46b1fe3a4027ec49dd830ad59256a9b29a
test -z "$(git status --porcelain --untracked-files=no)"
diff -u <(printf '%s\n' .github/workflows/ci.yml scripts/r73-fresh-host/old-installed.receipt.json scripts/r73-fresh-host/old-source.receipt.json scripts/r73-fresh-host/strict.py scripts/r73-sdk-manual-morph-corrected/r73-manual-morph-corrected-proof.py scripts/r73-studio-json-export-corrected/observe-corrected.py scripts/r73-studio-json-export-corrected/old-controls.json scripts/r73-studio-json-export-corrected/run-corrected-studio.sh scripts/verify-r73-product-tree.sh) <(git diff --name-only HEAD^ HEAD | LC_ALL=C sort)
sha256sum -c <<'R73_HELPER_PINS'
33f10bb1abe9344429accf29cca02a871c28f7a517895646bbe9edbaf01d862f  scripts/r73-fresh-host/old-installed.receipt.json
6bf3e402d61b2f3461ad2fbeb28d82b2cbc6ff3721a1fd5e27da68eb49a52b80  scripts/r73-fresh-host/old-source.receipt.json
035c94cba0c4659e32a29a38691702f1f0aed1d539868100b0433c3c5e68f0bc  scripts/r73-fresh-host/strict.py
cc3ec2f47d6c7246fa4e39d93520cd956e2f66b1bd59ce9917a5d735b98a16c3  scripts/r73-sdk-manual-morph-corrected/r73-manual-morph-corrected-proof.py
54befb507cf2e814d0262a82d70f5fd0952fa66cee795e54c154b6d9db1008ef  scripts/r73-studio-json-export-corrected/observe-corrected.py
7213a3e14625559850e74b0a130fb03681b1cb6e6f767277b07508e93cd70ba9  scripts/r73-studio-json-export-corrected/old-controls.json
103e0249aea2ea482e651f08864cc7f46918208162d47cefc4004cc60d505eb8  scripts/r73-studio-json-export-corrected/run-corrected-studio.sh
R73_HELPER_PINS
git show -s --format="%H %T %P" HEAD
git show -s --format="%H %T %P" HEAD^
