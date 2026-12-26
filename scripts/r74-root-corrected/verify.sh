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
diff -u <(printf '%s\n' .github/workflows/ci.yml scripts/r74-display-capture-corrected/fixture-pins.sha256 scripts/r74-display-capture-corrected/helper-pins.sha256 scripts/r74-display-capture-corrected/old-actual-joined.json scripts/r74-display-capture-corrected/run-r74-display-capture.sh scripts/r74-display-capture-corrected/source-pins-corrected.sha256 scripts/r74-display-capture-corrected/source-pins-old.sha256 scripts/r74-display-capture-corrected/verify-r74-display-capture.py scripts/r74-full-native/current-pins.json scripts/r74-full-native/helper-pins.sha256 scripts/r74-full-native/run-workspace.sh scripts/r74-full-native/verify-workspace.py scripts/r74-gpu-display-lut-corrected/r72-accepted-current-raw.json scripts/r74-gpu-display-lut-corrected/run.sh scripts/r74-gpu-display-lut-corrected/source-and-helper.paths scripts/r74-gpu-display-lut-corrected/source-and-helper.sha256 scripts/r74-gpu-display-lut-corrected/verify-lut.py scripts/r74-gpu-display-lut-corrected/verify-priors.py scripts/r74-gpu-display-lut-corrected/verify-r73.py scripts/r74-gpu-display-lut-corrected/verify-retained-map.py scripts/r74-gpu-display-lut-corrected/verify-retained.py scripts/r74-mesh-sweep-corrected/current-pins.json scripts/r74-mesh-sweep-corrected/helper-pins.sha256 scripts/r74-mesh-sweep-corrected/mesh-sweep-oracle.py scripts/r74-mesh-sweep-corrected/old-original.zip scripts/r74-mesh-sweep-corrected/physics-inventory.py scripts/r74-mesh-sweep-corrected/prior-full-native-original.zip scripts/r74-mesh-sweep-corrected/prior-physics-actual.json scripts/r74-mesh-sweep-corrected/run-corrected-proof.sh scripts/r74-mesh-sweep-corrected/run-r74-mesh-sweep.sh scripts/r74-mesh-sweep-corrected/verify-r74-corrected.py scripts/r74-mesh-sweep-corrected/verify-r74-mesh-sweep.py scripts/r74-obj-sidecars-corrected/helper-pins.sha256 scripts/r74-obj-sidecars-corrected/old-receipts.json scripts/r74-obj-sidecars-corrected/run-r74-obj-sidecars-corrected.py scripts/r74-obj-sidecars-corrected/source-pins.sha256 scripts/r74-obj-sidecars-corrected/verify-r74-obj-sidecars.py scripts/r74-obj-sidecars-corrected/wire-oracle.json scripts/r74-root-corrected/verify.sh scripts/r74-sdk-draw-hits-corrected/r74-draw-hits-corrected-proof.py) <(git diff --name-only HEAD^ HEAD | LC_ALL=C sort)
sha256sum -c <<'R74_CORRECTED_HELPER_PINS'
0602e31d6584e5cfddcf1af15287e7ba485fd71bade0d9a5b8e3752f0b6f5fbe  scripts/r74-display-capture-corrected/fixture-pins.sha256
454a73685664bd0658c83f9e0b7f3ef9b3433c2a0f47a4ebf423523dd5ee47a4  scripts/r74-display-capture-corrected/helper-pins.sha256
cbabe4d9abf2d5a929966db7e4b49b25f506775674940079aea5b9bf47c9253f  scripts/r74-display-capture-corrected/old-actual-joined.json
b8234f28a6625b218a9677748cee04a9bcd506e0776d8f3e103b028983b4358e  scripts/r74-display-capture-corrected/run-r74-display-capture.sh
62d9d1b1c058bd2592de28bf0667268efcb1fa9c7abce75778eba10d16265342  scripts/r74-display-capture-corrected/source-pins-corrected.sha256
050961d1e4575a11e2db38ef3c5d5055042ad52df394a15305c87137a4bbec17  scripts/r74-display-capture-corrected/source-pins-old.sha256
5c6c3d9e142819a41bdd8686648c61585e05cd974fd4ac6645446c77faa2d5de  scripts/r74-display-capture-corrected/verify-r74-display-capture.py
28495f671d741698aee166e792a19c76a2cae64ffcd4ab7d03eac106a5fed00b  scripts/r74-full-native/current-pins.json
99d27e611b4a4e31af9d23d5ffaef738672160cf569e125d25d2690ccfbcba50  scripts/r74-full-native/helper-pins.sha256
ee86cb60f25032c1abd1496324880fc917bffb7862818b47552baea6c59a9cbe  scripts/r74-full-native/run-workspace.sh
9f4e1939176148e2cf1180f18b1b17a3b42d3f874eb04f54038902317e0a4df7  scripts/r74-full-native/verify-workspace.py
9401b0f1427df056909aee21e0b934e8e49b09196531337b0c3b2fccd611b627  scripts/r74-gpu-display-lut-corrected/r72-accepted-current-raw.json
96c2810a6ec2f392bba96d72c3f480fc36677a92bc4ed821d0e3b12cf2ac1e28  scripts/r74-gpu-display-lut-corrected/run.sh
91d46181ada4b3b4206452f361547df0d7617d5afb10ed2049776bb25b4f1d39  scripts/r74-gpu-display-lut-corrected/source-and-helper.paths
0a7a5767a51c391c054edab9955b4419e6484702520649fa6d59fe47292c9040  scripts/r74-gpu-display-lut-corrected/source-and-helper.sha256
2efe94d6df1f2368269773dcb923c517cb18458ccf95ae534f76cfd0d8256c7a  scripts/r74-gpu-display-lut-corrected/verify-lut.py
34641bba2e355ade941739c274cabe06cc2d524c44172e89cb938b946741fba8  scripts/r74-gpu-display-lut-corrected/verify-priors.py
55d079a632041fb691ec1058b545a7df440507570a73c0e206fcca18c69c02c4  scripts/r74-gpu-display-lut-corrected/verify-r73.py
5b216ea246edb55a406db237464a658f325edb6ce1fafa3b8794e349e3558bf5  scripts/r74-gpu-display-lut-corrected/verify-retained-map.py
96a58d3a96dd1e64487edb767c096769867e1c3649d6fe465f15efd2934b5405  scripts/r74-gpu-display-lut-corrected/verify-retained.py
d15b4f7f5b81228afa85fbf2c20683e32f082927ea898eee3b730018e580188b  scripts/r74-mesh-sweep-corrected/current-pins.json
fe45abfb7d2a08b10a43670856f0083348da233fa0d201c1f92e67553e6b4f2e  scripts/r74-mesh-sweep-corrected/helper-pins.sha256
f4f7f9cc6669b088949037162680941e345d2ed0e895b635db77a5902d98f8c1  scripts/r74-mesh-sweep-corrected/mesh-sweep-oracle.py
a1e7220b8af6b33b275d5ef09e3de93cb7a85bef9ab289a4b52369e95e6e4bce  scripts/r74-mesh-sweep-corrected/old-original.zip
453f2c3681b631a2a1ad23abbc19d3371de475955421bbc244416f7b60944ccc  scripts/r74-mesh-sweep-corrected/physics-inventory.py
b74835e8b459b8a1b08a797f4c4388ac248fdd11f2b5f830b26e8a5145899c7f  scripts/r74-mesh-sweep-corrected/prior-full-native-original.zip
507bb53fa06b163979a5d9762bf740ab70d82d8a866510a9c6c4b8928c19cd1c  scripts/r74-mesh-sweep-corrected/prior-physics-actual.json
84a4b4a6a6f662efc3c9a70cedbcd1d163f11dddacc7396fc3834f831b25c6a8  scripts/r74-mesh-sweep-corrected/run-corrected-proof.sh
286f8deec8202dc192e759dd82c92a2f6814c644cf1f46b6d349090b1b11d2ce  scripts/r74-mesh-sweep-corrected/run-r74-mesh-sweep.sh
c6f8ac654d382ce4895ef5076785cbf7656630a8f36b267ccda4e40a6eb39efc  scripts/r74-mesh-sweep-corrected/verify-r74-corrected.py
0043fa3c60d411c03b4abcb8bfc88d71808596686e7aa6881080d94dfa4b35e4  scripts/r74-mesh-sweep-corrected/verify-r74-mesh-sweep.py
a5cf0d1c039056dab3b1b2cdb5feda35da7f9e576e35bd399b0bc37a533286c8  scripts/r74-obj-sidecars-corrected/helper-pins.sha256
2f762c87c393f1685514ae760c731b1878c616a99e3560d1c89079d2d4578f18  scripts/r74-obj-sidecars-corrected/old-receipts.json
689b371835e2eee7f09c7186de74522991c7f8b8d13850f66dee2de7e7fd04ed  scripts/r74-obj-sidecars-corrected/run-r74-obj-sidecars-corrected.py
0f4dc202d33abe733ffab517a253d80bb1b4c13c92360c488d29aff93cce6103  scripts/r74-obj-sidecars-corrected/source-pins.sha256
ad661b05b32726b2467b68578443c8de891ed4c69ff8b58a05c296141bd9d5c8  scripts/r74-obj-sidecars-corrected/verify-r74-obj-sidecars.py
de6406c00998d1f5bf1c9d97b5021bb47ba96ca8f5be40798b8dbb89e2d4c171  scripts/r74-obj-sidecars-corrected/wire-oracle.json
a50d22d98ddd37086b30e95d759899d019f075e591d295498ae9113718fb888c  scripts/r74-sdk-draw-hits-corrected/r74-draw-hits-corrected-proof.py
R74_CORRECTED_HELPER_PINS
