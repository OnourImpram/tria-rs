#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-list --parents -n1 HEAD)" = "$GITHUB_SHA a1af536bb0e7460c4c549290f3ada5e76ba1eecd"
test "$(git rev-parse HEAD~1^{tree})" = fd0145f132777c4c2d24d4f420025b2bc54166bb
test "$(git rev-list --parents -n1 HEAD~1)" = "a1af536bb0e7460c4c549290f3ada5e76ba1eecd 6f15e4dea7ad8d608b6935cd8d6244b173b7b95a"
test "$(git rev-parse HEAD~2^{tree})" = f6c869cf549e49465d91a753e2f86c92b12b9f1f
test "$(git rev-list --parents -n1 HEAD~2)" = "6f15e4dea7ad8d608b6935cd8d6244b173b7b95a e07e609f5d0769758332790dd75338ede0c32d44"
test "$(git rev-parse HEAD~3^{tree})" = 32a0ee4ea8d6f250cf54d039f27f6b65032ab0e5
test "$(git rev-list --parents -n1 HEAD~3)" = "e07e609f5d0769758332790dd75338ede0c32d44 5e122ade9efb7abe5ef9bd2a938e724250654223"
test "$(git rev-parse HEAD~4^{tree})" = 8d645586dd5270f3a0ac2424be136fc445060fb7
test -z "$(git status --porcelain --untracked-files=all)"
diff -u <(printf '%s\n' .github/workflows/ci.yml scripts/r74-fresh-host/old-installed.receipt.json scripts/r74-fresh-host/old-source.receipt.json scripts/r74-fresh-host/strict.py scripts/r74-obj-sidecars-corrected/helper-pins.sha256 scripts/r74-obj-sidecars-corrected/old-receipts.json scripts/r74-obj-sidecars-corrected/run-r74-obj-sidecars-corrected.py scripts/r74-obj-sidecars-corrected/source-pins.sha256 scripts/r74-obj-sidecars-corrected/verify-r74-obj-sidecars.py scripts/r74-obj-sidecars-corrected/wire-oracle.json scripts/r74-sdk-draw-hits-corrected/r74-draw-hits-corrected-proof.py scripts/r74-studio-static-glb-corrected/observe-corrected.py scripts/r74-studio-static-glb-corrected/old-controls.json scripts/r74-studio-static-glb-corrected/run-corrected-studio.sh scripts/verify-r74-product-tree.sh) <(git diff --name-only HEAD^ HEAD | LC_ALL=C sort)
sha256sum -c <<'R74_HELPER_PINS'
33f10bb1abe9344429accf29cca02a871c28f7a517895646bbe9edbaf01d862f  scripts/r74-fresh-host/old-installed.receipt.json
6bf3e402d61b2f3461ad2fbeb28d82b2cbc6ff3721a1fd5e27da68eb49a52b80  scripts/r74-fresh-host/old-source.receipt.json
76cbac8ba5f8c022e8a08a67dc6befe6b75d85b3abb237b5c3d7f4e410864eea  scripts/r74-fresh-host/strict.py
a5cf0d1c039056dab3b1b2cdb5feda35da7f9e576e35bd399b0bc37a533286c8  scripts/r74-obj-sidecars-corrected/helper-pins.sha256
2f762c87c393f1685514ae760c731b1878c616a99e3560d1c89079d2d4578f18  scripts/r74-obj-sidecars-corrected/old-receipts.json
689b371835e2eee7f09c7186de74522991c7f8b8d13850f66dee2de7e7fd04ed  scripts/r74-obj-sidecars-corrected/run-r74-obj-sidecars-corrected.py
0f4dc202d33abe733ffab517a253d80bb1b4c13c92360c488d29aff93cce6103  scripts/r74-obj-sidecars-corrected/source-pins.sha256
ad661b05b32726b2467b68578443c8de891ed4c69ff8b58a05c296141bd9d5c8  scripts/r74-obj-sidecars-corrected/verify-r74-obj-sidecars.py
de6406c00998d1f5bf1c9d97b5021bb47ba96ca8f5be40798b8dbb89e2d4c171  scripts/r74-obj-sidecars-corrected/wire-oracle.json
a50d22d98ddd37086b30e95d759899d019f075e591d295498ae9113718fb888c  scripts/r74-sdk-draw-hits-corrected/r74-draw-hits-corrected-proof.py
5f53c7d5f9cbbce0e1789bcf77c254bb38560d959bdf9bcea24f0088ac536783  scripts/r74-studio-static-glb-corrected/observe-corrected.py
dad126e2517217a20e9099ff6cbd06804699c665f48c43d5c4bb7e967224b650  scripts/r74-studio-static-glb-corrected/old-controls.json
555ea018e0d1d49e400300cc3f410ecf7d4c1f91a015d98d1c1a316bcc103339  scripts/r74-studio-static-glb-corrected/run-corrected-studio.sh
R74_HELPER_PINS
git show -s --format="%H %T %P" HEAD
git show -s --format="%H %T %P" HEAD^
