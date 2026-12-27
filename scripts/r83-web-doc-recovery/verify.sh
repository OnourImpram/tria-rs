#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
cd "$(git rev-parse --show-toplevel)"
p=scripts/r83-web-doc-recovery
base=db331d60c9483d7e58698197f5a393886e9b0063
canonical=058af78723d7b598d5ed876f7de982ce379d6c7d
product=f3bffa8812890556fa6767a7c21c59142d52a4ad
normalized=624705c0e96131b8117d25a51feb50e0daea99e0
v2=6df8dc0a5f2034927d093dcd409af57e624dccc9
failed=aaca5088892bc1defc6b06cd85e59d40fc5ae402
for pair in "$base:29486d0027e82ad7bc3ec615d67f7d008941165d" "$canonical:564061d55ce91c1477032f71eb716df5b9a01478" "$product:b80e9ff970b28fef8b74b79becd35b1ca447558f" "$normalized:b26290c5dead8919cee55ffe2a260fe6dbe3e156" "$v2:6cbb6e17140a090452fe7bf77ba5cd6a05c6deff" "$failed:9bacbd2fcb99f4800330f46db2349fee0ae3290f"; do
  test "$(git rev-parse "${pair%%:*}^{tree}")" = "${pair#*:}"
done
test "$(git show -s --format=%P HEAD)" = "$v2"
test "$(git show -s --format=%P "$v2")" = "$normalized"
test "$(git show -s --format=%P "$failed")" = "$normalized"
test "$(git show -s --format=%P "$normalized")" = "$product"
test "$(git show -s --format=%P "$product")" = "$canonical"
test "$(git show -s --format=%P "$canonical")" = "$base"
test "$(git diff --name-only "$normalized" "$v2")" = packages/tria-web/README.md
test "$(git diff --name-only "$base" "$v2" | wc -l)" -eq 46
test "$(git diff --name-only "$normalized" "$failed" | wc -l)" -eq 56
test "$(git rev-parse "$normalized:packages/tria-web/README.md")" = 90a81a660e8e2849b6c0ba345378a93385e58eb2
test "$(git rev-parse "$v2:packages/tria-web/README.md")" = d06c01f8071c65afee5167935830d4e0765b4dcf
echo 'b9c5d7a56b7d6a0832aaa87f1e535ba6822125f1a1778162c095119385393e08  packages/tria-web/README.md' | sha256sum -c -
test -z "$(git status --porcelain --untracked-files=no)"
cmp <(git diff --name-only "$v2" HEAD | sort) "$p/helper-paths.txt"
echo '9b230668a581e4f032afa929b80d81f807ae0690925c1c2d36de15274f3c0b3c  scripts/r83-web-doc-recovery/helper-pins.sha256' | sha256sum -c -
sha256sum --strict -c "$p/helper-pins.sha256"
git diff --check "$normalized" "$v2"
git diff --check "$v2" HEAD
printf 'R83_WEB_DOC_RECOVERY_EXACT helper=%s tree=%s v2=%s normalized=%s prior_failed=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$v2" "$normalized" "$failed"
