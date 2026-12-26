#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-list --parents -n1 HEAD)" = "$GITHUB_SHA b1047254ed17639074ad47a3ed8b97ddc547c6cb"
test "$(git rev-parse HEAD~1^{tree})" = 7d4739e9fc502775976f703417cb003490c5f341
test "$(git rev-parse HEAD~2)" = 3ef5bfad0204da1737c35c3f22e3f63b4bfff521
test "$(git rev-parse HEAD~2^{tree})" = b240311260e01a152a8267314d7c262d41898b05
test "$(git rev-parse HEAD~3)" = 35883656d2d52ea254f0543942811adbe2f772d0
test "$(git rev-parse HEAD~3^{tree})" = d7e97a46b1fe3a4027ec49dd830ad59256a9b29a
test -z "$(git status --porcelain --untracked-files=all)"
diff -u <(printf '%s\n' .github/workflows/ci.yml scripts/r73-full-native/current-pins.json scripts/r73-full-native/helper-pins.sha256 scripts/r73-full-native/run-workspace.sh scripts/r73-full-native/verify-workspace.py scripts/r73-gpu-authored-tangent-backface-corrected/r72-accepted-current-raw.json scripts/r73-gpu-authored-tangent-backface-corrected/replay-old.py scripts/r73-gpu-authored-tangent-backface-corrected/run-lane.sh scripts/r73-gpu-authored-tangent-backface-corrected/self-test-verifier.py scripts/r73-gpu-authored-tangent-backface-corrected/source-and-helper.paths scripts/r73-gpu-authored-tangent-backface-corrected/source-and-helper.sha256 scripts/r73-gpu-authored-tangent-backface-corrected/source-scope.json scripts/r73-gpu-authored-tangent-backface-corrected/verify-corrected-manifest.py scripts/r73-gpu-authored-tangent-backface-corrected/verify-r73-gpu-authored-tangent-backface.py scripts/r73-gpu-authored-tangent-backface-corrected/verify-retained.py scripts/r73-impulse-corrected/current-pins.json scripts/r73-impulse-corrected/helper-pins.sha256 scripts/r73-impulse-corrected/impulse-oracle.py scripts/r73-impulse-corrected/old-primary-original.zip scripts/r73-impulse-corrected/old-supplement-original.zip scripts/r73-impulse-corrected/physics-inventory.py scripts/r73-impulse-corrected/prior-physics-actual.json scripts/r73-impulse-corrected/run-r73-impulse-corrected.sh scripts/r73-impulse-corrected/run-r73-impulse-linear.sh scripts/r73-impulse-corrected/run-r73-impulse.sh scripts/r73-impulse-corrected/verify-r73-impulse-corrected.py scripts/r73-impulse-corrected/verify-r73-impulse-linear.py scripts/r73-impulse-corrected/verify-r73-impulse.py scripts/r73-ply-aliases-corrected/extract-r73-r188-ply.py scripts/r73-ply-aliases-corrected/helper-pins.sha256 scripts/r73-ply-aliases-corrected/old-native.json.gz scripts/r73-ply-aliases-corrected/old-reference-source.json scripts/r73-ply-aliases-corrected/old-reference.json scripts/r73-ply-aliases-corrected/old-retained.json scripts/r73-ply-aliases-corrected/run-r73-ply-aliases-corrected.sh scripts/r73-ply-aliases-corrected/source-pins.sha256 scripts/r73-ply-aliases-corrected/verify-r73-official-r188-ply.mjs scripts/r73-ply-aliases-corrected/verify-r73-ply-aliases.py scripts/r73-ply-aliases-corrected/verify-r73-ply-old-new.py scripts/r73-ply-aliases-corrected/verify-r73-ply-retained.py scripts/r73-ply-aliases-corrected/wire-oracle.json scripts/r73-ply-aliases-corrected/wire_oracle.py scripts/r73-render-corrected/all-helper-pins.sha256 scripts/r73-render-corrected/corrected-source-pins.sha256 scripts/r73-render-corrected/fixture-pins.sha256 scripts/r73-render-corrected/helper-pins.sha256 scripts/r73-render-corrected/old-line/debug/receipt.json scripts/r73-render-corrected/old-line/joined.json scripts/r73-render-corrected/old-line/release/receipt.json scripts/r73-render-corrected/r72-prior-corrected-actual.json scripts/r73-render-corrected/retained-source-pins.sha256 scripts/r73-render-corrected/run-r73-render-corrected-joined.sh scripts/r73-render-corrected/run-r73-world-line-subview.sh scripts/r73-render-corrected/source-pins-old.sha256 scripts/r73-render-corrected/verify-r72-world-sprite-subview.py scripts/r73-render-corrected/verify-r73-render-retained-and-joined.py scripts/r73-render-corrected/verify-r73-world-line-subview.py scripts/r73-sdk-manual-morph-corrected/r73-manual-morph-corrected-proof.py scripts/verify-r73-corrected-native-tree.sh) <(git diff --name-only HEAD^ HEAD | LC_ALL=C sort)
sha256sum -c <<'R73_HELPER_PINS'
d4c5ad9954612b514a4bd3a5741feaaf52320762999d582a06653df72083e5ca  scripts/r73-full-native/current-pins.json
7bee1e5e10c49c964cbb487b7e660226d99cc1c60a302790a91ab8e97a2e9472  scripts/r73-full-native/helper-pins.sha256
ee86cb60f25032c1abd1496324880fc917bffb7862818b47552baea6c59a9cbe  scripts/r73-full-native/run-workspace.sh
17890a283a2081f6afa878fbd32e47befb2fcf124d831c9bab4066e652d7fb54  scripts/r73-full-native/verify-workspace.py
9401b0f1427df056909aee21e0b934e8e49b09196531337b0c3b2fccd611b627  scripts/r73-gpu-authored-tangent-backface-corrected/r72-accepted-current-raw.json
da77aba6f76ca7d64f01eef4ca816235f8eb98f964af468bf55b2986fec7a7d7  scripts/r73-gpu-authored-tangent-backface-corrected/replay-old.py
3ef9992ce9438094a447a6b835100d75cf7516032645d2a3ae68953f69a21be5  scripts/r73-gpu-authored-tangent-backface-corrected/run-lane.sh
b75f1db37265d0e3fecbd56676dfa390ff39a9ef6b854c0d4075b2e195bfa7bb  scripts/r73-gpu-authored-tangent-backface-corrected/self-test-verifier.py
9d285424851aad9e0cbb4ed5c3a472bfcc34c9f97cd10f2bcc47ca4df9a76f37  scripts/r73-gpu-authored-tangent-backface-corrected/source-and-helper.paths
3c5658a6884bdaf9d4609881bbc61ed6ff7732e435bec9e928d879a01bebd4f9  scripts/r73-gpu-authored-tangent-backface-corrected/source-and-helper.sha256
a80dfa5d0e08a8515648a5af732ec32421060df97fb4cfdad27becf7cb47640d  scripts/r73-gpu-authored-tangent-backface-corrected/source-scope.json
6cc7ad81b8e236ced69c8929717c3c1737d7d1b6356aa7f1d88188db74ca9f26  scripts/r73-gpu-authored-tangent-backface-corrected/verify-corrected-manifest.py
55d079a632041fb691ec1058b545a7df440507570a73c0e206fcca18c69c02c4  scripts/r73-gpu-authored-tangent-backface-corrected/verify-r73-gpu-authored-tangent-backface.py
a07868247febcf5e28e10e614eb48a5d9b2141e09567a7e8bb15d4f4a102ee46  scripts/r73-gpu-authored-tangent-backface-corrected/verify-retained.py
f2d82931b06f0a4ee29c0820ebbb44a53d0c204082d84a14d39317c8bdfab6bc  scripts/r73-impulse-corrected/current-pins.json
e4d2501366a3cc5eb61e0332ad693ebcfc741bc5e9ac78afc4faaa23e3e333c7  scripts/r73-impulse-corrected/helper-pins.sha256
15a3ef082369ff0ac6b3211d3a83267698846c1cd497963ff262e4ca4d3320ac  scripts/r73-impulse-corrected/impulse-oracle.py
e32ccbee8e4bab27475860becf847ea2da228e42bc4cf9205cbdaec617374e34  scripts/r73-impulse-corrected/old-primary-original.zip
905647583f6f6a24ba91b1ef9cf94ad0499fa3c212edc5b449869da6eac0aab7  scripts/r73-impulse-corrected/old-supplement-original.zip
77b71c7e1956ff52e276f59031c9038807ef675e0a68a53c2a9eec8ca7567b78  scripts/r73-impulse-corrected/physics-inventory.py
f3e1621aae51f2cce11f0b489d18904dc952f576e245ede7e80fb932660715de  scripts/r73-impulse-corrected/prior-physics-actual.json
856ecb52d7aaf4c9c1e808ee50dbe0e6fb12eba2fe794ac2f01a261086512e81  scripts/r73-impulse-corrected/run-r73-impulse-corrected.sh
d54d222d377f3209eda5a2cca449a597459dede132feda5173fc5146f221853e  scripts/r73-impulse-corrected/run-r73-impulse-linear.sh
f459cc08f7d9f4d47300fe08e9a1ecc709113364380bbc9f8bc666044d7f62ef  scripts/r73-impulse-corrected/run-r73-impulse.sh
ec43862573134bddfd42a409123121202dafe8b85b683c7d9a0c27a0d370332b  scripts/r73-impulse-corrected/verify-r73-impulse-corrected.py
a87fb5f8f2e057f566347920f4e059daf4757980a16bf2113f8408f1a424d9c6  scripts/r73-impulse-corrected/verify-r73-impulse-linear.py
98256cf5253d256d60f43ee7ca2c19b09cecc11500b7d3ca3aacb28e87c34b33  scripts/r73-impulse-corrected/verify-r73-impulse.py
0b5aa86676fed0848f1e4fc61ec94709c4a0aad427aa11254efc0f3a736c60e1  scripts/r73-ply-aliases-corrected/extract-r73-r188-ply.py
3686b48337e2c39952614a111c7a21224222722b59b4d6be675eab888b6b175d  scripts/r73-ply-aliases-corrected/helper-pins.sha256
8b3ee307d278f188f68f2e6d47eb4f70b4d64afeef10df3c9063240db0e00a2e  scripts/r73-ply-aliases-corrected/old-native.json.gz
efb26f6a3323987eb74a8f4861ea1d81974ee6f47c42716d4614871061a83551  scripts/r73-ply-aliases-corrected/old-reference-source.json
a45dac0e450aff63964567aaf688e31f150e41cbcc763dbbb76aea32154c57e9  scripts/r73-ply-aliases-corrected/old-reference.json
3efc41be8392c657284408051539f79a8936d760c87cdac1789661ec8d3e2792  scripts/r73-ply-aliases-corrected/old-retained.json
68050338e96d22b58662b2e5fdda9ecee137b8ab001e7985b698bc41f4ff5c3e  scripts/r73-ply-aliases-corrected/run-r73-ply-aliases-corrected.sh
ae5f6fe9bd72aa9c735b57a3f2d38317a9f9119ed20a6a21b21b7e07b442e354  scripts/r73-ply-aliases-corrected/source-pins.sha256
fa76a2eadfafc1215093dfff4566e7e01eb71b9a44219e4eeb50e5af11a0b50d  scripts/r73-ply-aliases-corrected/verify-r73-official-r188-ply.mjs
abd87cb70bd8a1e4ae748103e107067091687f5af09290163786f02d43f09c91  scripts/r73-ply-aliases-corrected/verify-r73-ply-aliases.py
d2eaa34a630dc0b4f6c9be4f50ca3805fb657444febe3c626fcd047be7353177  scripts/r73-ply-aliases-corrected/verify-r73-ply-old-new.py
ea335e0bf996020bc2dde8556a3d5e90c5bfce2eb6d49b4fcb0f33762ef59a00  scripts/r73-ply-aliases-corrected/verify-r73-ply-retained.py
0c3698e9255aef00716040e273f1b61615eea431d3a2a96ac0e96ff1a46713e8  scripts/r73-ply-aliases-corrected/wire-oracle.json
e69209ed9721865a9b5e5c532ed07bd7d832ae61fdf8f67fa10f57be4338d1e9  scripts/r73-ply-aliases-corrected/wire_oracle.py
5535fd58636095d2ce200a0633c1f017975ad702dc97e4e347c7569662e2f7de  scripts/r73-render-corrected/all-helper-pins.sha256
50c2a8fe119397bda6e903ff195e36725432429e614e3b2df339c06f678a972c  scripts/r73-render-corrected/corrected-source-pins.sha256
f46f72ff9ed1b40777ced75a96d16dba3926a9052a22dea276a476de40c4b37c  scripts/r73-render-corrected/fixture-pins.sha256
0101b5ec9de1125a9ad6e74315b9b6c6d504a60005a22cbeab8422ea98d7d8db  scripts/r73-render-corrected/helper-pins.sha256
6077da2696a354306031bba252d989492c9a5fbba8a0201387432e2f72525c6d  scripts/r73-render-corrected/old-line/debug/receipt.json
ab31995b0805708e9a0ebc376f56d35cedd5c59fe1dd00337012d70063aa4c59  scripts/r73-render-corrected/old-line/joined.json
6077da2696a354306031bba252d989492c9a5fbba8a0201387432e2f72525c6d  scripts/r73-render-corrected/old-line/release/receipt.json
4d777c88e1cd0ec5e63589ab9162583b007f939ddec0f7903481d11adf07cd78  scripts/r73-render-corrected/r72-prior-corrected-actual.json
467f329a090fea6e56e39176382afbaeb0d09584f94eee59b04cf4483711658b  scripts/r73-render-corrected/retained-source-pins.sha256
71ca2a3e47cd43440744b21163bf6902da7613f11975f4462a0e3b3e4b4eb4a4  scripts/r73-render-corrected/run-r73-render-corrected-joined.sh
e9948d99848eafdf3395dcb4ba665fb485ace42450d5511c6863bf3fd00b1fbd  scripts/r73-render-corrected/run-r73-world-line-subview.sh
345a21565bf676943902cbefb75a73310a3ae1d0a8c69c406fc7ade536c675e7  scripts/r73-render-corrected/source-pins-old.sha256
88dea20e7d81904c175b72e99c0f9e432311dc2b92c2701663b2fc6a3d91bbf6  scripts/r73-render-corrected/verify-r72-world-sprite-subview.py
f33abc2cb458b84663535fa8c1d946ef0d82e7c83b8097df1d76535fe9f25e8f  scripts/r73-render-corrected/verify-r73-render-retained-and-joined.py
728b0841f311eb4a8671f8d835bcb028363d701c69aa7bab3a9859a4287e563c  scripts/r73-render-corrected/verify-r73-world-line-subview.py
cc3ec2f47d6c7246fa4e39d93520cd956e2f66b1bd59ce9917a5d735b98a16c3  scripts/r73-sdk-manual-morph-corrected/r73-manual-morph-corrected-proof.py
R73_HELPER_PINS
