#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-list --parents -n1 HEAD)" = "$GITHUB_SHA e07e609f5d0769758332790dd75338ede0c32d44"
test "$(git rev-parse HEAD^{tree})" = "$(git rev-parse "$GITHUB_SHA^{tree}")"
test "$(git rev-parse HEAD~1^{tree})" = 32a0ee4ea8d6f250cf54d039f27f6b65032ab0e5
test "$(git rev-list --parents -n1 HEAD^)" = "e07e609f5d0769758332790dd75338ede0c32d44 5e122ade9efb7abe5ef9bd2a938e724250654223"
test "$(git rev-parse HEAD~2^{tree})" = 8d645586dd5270f3a0ac2424be136fc445060fb7
test -z "$(git status --porcelain --untracked-files=all)"
diff -u <(printf '%s\n' .github/workflows/ci.yml scripts/r74-display-capture-old/fixture-pins.sha256 scripts/r74-display-capture-old/helper-pins.sha256 scripts/r74-display-capture-old/run-r74-display-capture.sh scripts/r74-display-capture-old/source-pins-old.sha256 scripts/r74-display-capture-old/verify-r74-display-capture.py scripts/r74-gpu-display-lut-old/pins.sha256 scripts/r74-gpu-display-lut-old/run.sh scripts/r74-gpu-display-lut-old/verify.py scripts/r74-mesh-sweep-old/current-pins.json scripts/r74-mesh-sweep-old/helper-pins.sha256 scripts/r74-mesh-sweep-old/mesh-sweep-oracle.py scripts/r74-mesh-sweep-old/run-old-proof.sh scripts/r74-mesh-sweep-old/run-r74-mesh-sweep.sh scripts/r74-mesh-sweep-old/verify-old-lineage.py scripts/r74-mesh-sweep-old/verify-r74-mesh-sweep.py scripts/r74-obj-sidecars-old/extract-r74-r188.py scripts/r74-obj-sidecars-old/helper-pins.sha256 scripts/r74-obj-sidecars-old/run-r74-obj-sidecars-old.py scripts/r74-obj-sidecars-old/source-pins.sha256 scripts/r74-obj-sidecars-old/verify-r74-obj-sidecars.py scripts/r74-obj-sidecars-old/verify-r74-r188-obj-mtl.mjs scripts/r74-obj-sidecars-old/wire-oracle.json scripts/r74-obj-sidecars-old/wire-oracle.py scripts/r74-root-old/verify.sh scripts/r74-sdk-draw-hits-old/run-r74-draw-hits-old.py) <(git diff --name-only HEAD^ HEAD | LC_ALL=C sort)
sha256sum -c <<'R74_HELPER_PINS'
0121231160545cb738641df4e3dcd5e4e48fe6e44571d1c09b561e1108dc87cc  scripts/r74-display-capture-old/fixture-pins.sha256
38c4c9b53c84cd06bf9ed836583dc6e389762c493949f038c4d2f1dd46edf4d8  scripts/r74-display-capture-old/helper-pins.sha256
b8234f28a6625b218a9677748cee04a9bcd506e0776d8f3e103b028983b4358e  scripts/r74-display-capture-old/run-r74-display-capture.sh
050961d1e4575a11e2db38ef3c5d5055042ad52df394a15305c87137a4bbec17  scripts/r74-display-capture-old/source-pins-old.sha256
5c6c3d9e142819a41bdd8686648c61585e05cd974fd4ac6645446c77faa2d5de  scripts/r74-display-capture-old/verify-r74-display-capture.py
cb5f4a271d6d48e76212bd5a374f042ea015382dce5c0a425bdccb6ba327c306  scripts/r74-gpu-display-lut-old/pins.sha256
101ad345c7abf08dc5536019563c870673e6e303e8ca7c5942fd16293006c769  scripts/r74-gpu-display-lut-old/run.sh
2efe94d6df1f2368269773dcb923c517cb18458ccf95ae534f76cfd0d8256c7a  scripts/r74-gpu-display-lut-old/verify.py
d7b47689a87e0c0ab715eaf14b9fc4826db1a7ca923400f2ec0a205ab5a58aee  scripts/r74-mesh-sweep-old/current-pins.json
1b874edc35f679b143447ab78a6ecddffdeaf258a09cb0e9f52e5d1693295dc3  scripts/r74-mesh-sweep-old/helper-pins.sha256
f4f7f9cc6669b088949037162680941e345d2ed0e895b635db77a5902d98f8c1  scripts/r74-mesh-sweep-old/mesh-sweep-oracle.py
b65f4e21958e1c405fb14db9b489fcc2b6849aa2c39e3c01e949b464afb301c9  scripts/r74-mesh-sweep-old/run-old-proof.sh
286f8deec8202dc192e759dd82c92a2f6814c644cf1f46b6d349090b1b11d2ce  scripts/r74-mesh-sweep-old/run-r74-mesh-sweep.sh
e573540c170246d1cf227151a467799557af7a99b015a0856078e658a8e30b79  scripts/r74-mesh-sweep-old/verify-old-lineage.py
0043fa3c60d411c03b4abcb8bfc88d71808596686e7aa6881080d94dfa4b35e4  scripts/r74-mesh-sweep-old/verify-r74-mesh-sweep.py
c4b3e8b29ab6bed46a89e701d57e65baa8101b8e16d2a5f9b1deae14bac60271  scripts/r74-obj-sidecars-old/extract-r74-r188.py
81f1a57476ce5386a86983cc15b4680bd48cd2fdaa8696ca355df333de0d6fbe  scripts/r74-obj-sidecars-old/helper-pins.sha256
763ba39d798e5ca2aca6e15555d88afe559094127e8f551cf42f56e9a50771d5  scripts/r74-obj-sidecars-old/run-r74-obj-sidecars-old.py
ddba83c4c18f89f8b52432e2b53dfe4582e3bd23fa5afa8b4a737f978af7e013  scripts/r74-obj-sidecars-old/source-pins.sha256
ad661b05b32726b2467b68578443c8de891ed4c69ff8b58a05c296141bd9d5c8  scripts/r74-obj-sidecars-old/verify-r74-obj-sidecars.py
3369d435dd28785b361373eae2dab29e80d0fc66802530de95fcbe78c95b2ec7  scripts/r74-obj-sidecars-old/verify-r74-r188-obj-mtl.mjs
de6406c00998d1f5bf1c9d97b5021bb47ba96ca8f5be40798b8dbb89e2d4c171  scripts/r74-obj-sidecars-old/wire-oracle.json
70754256d46acebbb14f54320a9fc0f8c5aefd0a9d024d1a06c106386e28979d  scripts/r74-obj-sidecars-old/wire-oracle.py
08817c6d06577375d1d9ded6d8fda1540e6ac11df92b5ee7c52c3339f191b6cf  scripts/r74-sdk-draw-hits-old/run-r74-draw-hits-old.py
R74_HELPER_PINS
