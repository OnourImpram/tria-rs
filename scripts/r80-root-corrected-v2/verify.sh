#!/usr/bin/env bash
set -euo pipefail
cd "${1:-$PWD}"
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?}"
test "$(git rev-list --parents -n1 HEAD)" = "$GITHUB_SHA 496c803689d9501f67020cc205e3950cb653caec"
test "$(git rev-parse 'HEAD^^{tree}')" = 6314a12a0bec46e4a551a12251523f41a5a59739
test "$(git rev-list --parents -n1 HEAD^)" = '496c803689d9501f67020cc205e3950cb653caec 3655496ad184d278b2dc80e9c1e6fb333362ca32'
test "$(git rev-parse 'HEAD~2^{tree}')" = db72a6df632e4ffb3c33490a935333c59c2b65f8
test "$(git rev-list --parents -n1 HEAD~2)" = '3655496ad184d278b2dc80e9c1e6fb333362ca32 bde819bc5e7f62cba13189f6cc0b0e7b6e95d9d6'
test "$(git rev-parse 'HEAD~3^{tree}')" = 2a5f9b3b77d925d8238afae3d64aa02055bf6455
test "$(git rev-list --parents -n1 HEAD~3)" = 'bde819bc5e7f62cba13189f6cc0b0e7b6e95d9d6 945b3df848d97765d74be01420bf1ff7710e8a65'
test "$(git rev-parse 'HEAD~4^{tree}')" = 97136e91257989af5ece48be139bc3da79e54884
test "$(git rev-list --parents -n1 HEAD~4)" = '945b3df848d97765d74be01420bf1ff7710e8a65 aee7c37ea6ec578dee799097fe0ab5b569d3ded1'
test "$(git rev-parse 'HEAD~5^{tree}')" = d8b9a8181076afda566c9b29bdca7289424b5d82
test "$(git rev-parse '859e2b2ac799da2b59f128d0f4a7f8fcfe9823d9^{tree}')" = 93e6f0f160de81465b21cdceda01d0f4af5aca1b
test "$(git rev-list --parents -n1 859e2b2ac799da2b59f128d0f4a7f8fcfe9823d9)" = '859e2b2ac799da2b59f128d0f4a7f8fcfe9823d9 3655496ad184d278b2dc80e9c1e6fb333362ca32'
test "$(git rev-parse '838d547445bb869769c242b3ccc2e8f65d4208c9^{tree}')" = efc9fbb52e9895115d954ec7892850e0a8fee253
test "$(git rev-list --parents -n1 838d547445bb869769c242b3ccc2e8f65d4208c9)" = '838d547445bb869769c242b3ccc2e8f65d4208c9 945b3df848d97765d74be01420bf1ff7710e8a65'
printf 'M\tcrates/tria-render/tests/r80_depth_offset_desired.rs\nM\tscripts/r80-studio-local-translation/verify-translation.py\n' | cmp - <(git diff --name-status --no-renames HEAD~2 HEAD^)
test "$(git rev-parse 'HEAD~2:crates/tria-render/tests/r80_depth_offset_desired.rs')" = "ab0dfdc376206c7dd871d452cdb4aaef979507fc"
test "$(git rev-parse 'HEAD^:crates/tria-render/tests/r80_depth_offset_desired.rs')" = 2f7518de7da8d82b78cd297e44c353620c0fb908
test "$(git rev-parse 'HEAD~2:scripts/r80-studio-local-translation/verify-translation.py')" = 90af8871cec0904ce77b91c4382ce4b223128a69
test "$(git rev-parse 'HEAD^:scripts/r80-studio-local-translation/verify-translation.py')" = b783234f0caf27ae207a0b1615bc81f6c3541f42
test -z "$(git status --porcelain --untracked-files=all)"
printf '%s  %s\n' "${2:?expected helper manifest digest}" scripts/r80-root-corrected-v2/helper-pins.sha256 | sha256sum -c -
git diff --name-status --no-renames HEAD^ HEAD | LC_ALL=C sort -k2,2 | cmp - scripts/r80-root-corrected-v2/paths.txt
sha256sum -c scripts/r80-root-corrected-v2/helper-pins.sha256
sha256sum -c scripts/r80-root-corrected-v2/source-pins.sha256
git show -s --format='%H %T %P' HEAD HEAD^ HEAD~2 HEAD~3 HEAD~4 HEAD~5
