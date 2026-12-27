#!/usr/bin/env bash
set -euo pipefail
test "$(git rev-parse HEAD)" = "${GITHUB_SHA:?exact actual helper checkout}"
test "$(git show -s --format=%P HEAD)" = '2ead4d226bcc9eb415795bbceb3924bd03ffd0e5'
test "$(git rev-parse 'HEAD~1^{tree}')" = '3b602f13b79bcbd39344283eb0e6a81f3b66b46d'
test "$(git show -s --format=%P HEAD~1)" = 'a5deffb5e4ad1ce30b02f61d3c11fc280b8462b8'
test "$(git rev-parse 'HEAD~2^{tree}')" = '70779d7cb054744ccf9e22df76123a0d575a5d99'
test "$(git show -s --format=%P HEAD~2)" = 'aa06725f88df3a55b2170b080cda7d7ff3af7955'
test "$(git rev-parse 'HEAD~3^{tree}')" = '20feba8c23a45f77e2f99ac86c53497ab904e577'
test "$(git show -s --format=%P HEAD~3)" = 'ebee6bd35da863a3934c46448e7513d8cd860882'
test "$(git rev-parse 'HEAD~4^{tree}')" = '3a1a97f45e9cb8a38019ab1c23db727bf7a0e4e9'
test "$(git show -s --format=%P HEAD~4)" = 'a27fc36b393c02395fa652003d565f4d43f61a22'
test "$(git rev-parse 'HEAD~5^{tree}')" = '3abb613992eb50de430a0fd84c2bb97e220b6509'
test "$(git show -s --format=%P HEAD~5)" = 'a5a865a1052fef64a7c505fbda098dedaf4d0653'
test "$(git rev-parse 'HEAD~6^{tree}')" = '14c53ff74ad55ea33d7cc46d821b01d5c5a4634a'
test "$(git show -s --format=%P HEAD~6)" = 'bc8082719da9b2deb2783336d0fc2f43494197af'
test "$(git rev-parse 'HEAD~7^{tree}')" = 'da3490daade4c8552a3a8308cceedd94adedd483'
test -z "$(git status --porcelain --untracked-files=all)"
git diff --name-status --no-renames HEAD^ HEAD | LC_ALL=C sort -k2,2 | cmp - scripts/r76-root-fresh/paths.txt
printf "%s  %s\n" "73004338505f1e475fc063b14cfba68a5df0e2778679cec845023b216ee789d5" scripts/r76-root-fresh/helper-pins.sha256 | sha256sum -c -
sha256sum -c scripts/r76-root-fresh/helper-pins.sha256
git show -s --format='%H %T %P' HEAD HEAD~1 HEAD~2 HEAD~3 HEAD~4 HEAD~5 HEAD~6 HEAD~7
