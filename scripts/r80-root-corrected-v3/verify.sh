#!/usr/bin/env bash
set -euo pipefail
cd "${1:-$PWD}"
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git rev-list --parents -n1 HEAD)" = "$GITHUB_SHA 7ce4c3bf4e1c1e64fd8261885da424d79980ddb9"
test "$(git rev-parse 'HEAD~1^{tree}')" = ffbd9be25838434bc8c2e2af69a0c83daaaf3a88
test "$(git rev-list --parents -n1 HEAD~1)" = "7ce4c3bf4e1c1e64fd8261885da424d79980ddb9 496c803689d9501f67020cc205e3950cb653caec"
test "$(git rev-parse 'HEAD~2^{tree}')" = 6314a12a0bec46e4a551a12251523f41a5a59739
test "$(git rev-list --parents -n1 HEAD~2)" = "496c803689d9501f67020cc205e3950cb653caec 3655496ad184d278b2dc80e9c1e6fb333362ca32"
test "$(git rev-parse 'HEAD~3^{tree}')" = db72a6df632e4ffb3c33490a935333c59c2b65f8
test "$(git rev-list --parents -n1 HEAD~3)" = "3655496ad184d278b2dc80e9c1e6fb333362ca32 bde819bc5e7f62cba13189f6cc0b0e7b6e95d9d6"
test "$(git rev-parse 'HEAD~4^{tree}')" = 2a5f9b3b77d925d8238afae3d64aa02055bf6455
test "$(git rev-list --parents -n1 HEAD~4)" = "bde819bc5e7f62cba13189f6cc0b0e7b6e95d9d6 945b3df848d97765d74be01420bf1ff7710e8a65"
test "$(git rev-parse 'HEAD~5^{tree}')" = 97136e91257989af5ece48be139bc3da79e54884
test "$(git rev-list --parents -n1 HEAD~5)" = "945b3df848d97765d74be01420bf1ff7710e8a65 aee7c37ea6ec578dee799097fe0ab5b569d3ded1"
test "$(git rev-parse 'HEAD~6^{tree}')" = d8b9a8181076afda566c9b29bdca7289424b5d82
test "$(git rev-parse 'eb4500d0f1b84c1bcdad2d1f1c21e7d8bdecbec9^{tree}')" = cfcce2abf428ca534ac4e462c3298fccbb28a5b1
test "$(git rev-list --parents -n1 eb4500d0f1b84c1bcdad2d1f1c21e7d8bdecbec9)" = "eb4500d0f1b84c1bcdad2d1f1c21e7d8bdecbec9 496c803689d9501f67020cc205e3950cb653caec"
test "$(git rev-parse '859e2b2ac799da2b59f128d0f4a7f8fcfe9823d9^{tree}')" = 93e6f0f160de81465b21cdceda01d0f4af5aca1b
test "$(git rev-list --parents -n1 859e2b2ac799da2b59f128d0f4a7f8fcfe9823d9)" = "859e2b2ac799da2b59f128d0f4a7f8fcfe9823d9 3655496ad184d278b2dc80e9c1e6fb333362ca32"
test "$(git rev-parse '838d547445bb869769c242b3ccc2e8f65d4208c9^{tree}')" = efc9fbb52e9895115d954ec7892850e0a8fee253
test "$(git rev-list --parents -n1 838d547445bb869769c242b3ccc2e8f65d4208c9)" = "838d547445bb869769c242b3ccc2e8f65d4208c9 945b3df848d97765d74be01420bf1ff7710e8a65"
printf '%s' 'M	crates/tria-geometry/tests/r80_sampled_tube_transport.rs
M	crates/tria-wasm/src/textures/r80_texture_region_controls.rs
' | cmp - <(git diff --name-status --no-renames HEAD~2 HEAD~1)
test "$(git rev-parse 'HEAD~2:crates/tria-geometry/tests/r80_sampled_tube_transport.rs')" = f2e47f1da5a2ced9ba86682177d2b913009360d6
test "$(git rev-parse 'HEAD~1:crates/tria-geometry/tests/r80_sampled_tube_transport.rs')" = 70bbf915e21e6da1c2d92e41d87f44a6cf5cdf8d
test "$(git rev-parse 'HEAD~2:crates/tria-wasm/src/textures/r80_texture_region_controls.rs')" = 782e68d249a9c15c8a85de2ea2bb6d06a5d993e1
test "$(git rev-parse 'HEAD~1:crates/tria-wasm/src/textures/r80_texture_region_controls.rs')" = 4cdd96df26f3a0ad4e6aec3259cb552a8bf7ab37
printf '%s' 'M	crates/tria-render/tests/r80_depth_offset_desired.rs
M	scripts/r80-studio-local-translation/verify-translation.py
' | cmp - <(git diff --name-status --no-renames HEAD~3 HEAD~2)
test "$(git rev-parse 'HEAD~3:crates/tria-render/tests/r80_depth_offset_desired.rs')" = ab0dfdc376206c7dd871d452cdb4aaef979507fc
test "$(git rev-parse 'HEAD~2:crates/tria-render/tests/r80_depth_offset_desired.rs')" = 2f7518de7da8d82b78cd297e44c353620c0fb908
test "$(git rev-parse 'HEAD~3:scripts/r80-studio-local-translation/verify-translation.py')" = 90af8871cec0904ce77b91c4382ce4b223128a69
test "$(git rev-parse 'HEAD~2:scripts/r80-studio-local-translation/verify-translation.py')" = b783234f0caf27ae207a0b1615bc81f6c3541f42
test -z "$(git status --porcelain --untracked-files=all)"
printf '%s  %s\n' "${2:?expected helper manifest digest}" scripts/r80-root-corrected-v3/helper-pins.sha256 | sha256sum -c -
git diff --name-status --no-renames HEAD^ HEAD | LC_ALL=C sort -k2,2 | cmp - scripts/r80-root-corrected-v3/paths.txt
sha256sum -c scripts/r80-root-corrected-v3/helper-pins.sha256
sha256sum -c scripts/r80-root-corrected-v3/source-pins.sha256
git show -s --format='%H %T %P' HEAD HEAD~1 HEAD~2 HEAD~3 HEAD~4 HEAD~5 HEAD~6
