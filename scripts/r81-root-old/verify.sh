#!/usr/bin/env bash
set -euo pipefail
base=32835f0edf17eb1a71c06105e9f91d9aaa6988f6
base_tree=aa8c62c586e302ab0bf677187e331edd0d0d49ce
canonical=3c6b96eb204e0041b2ae92e89238d4cfae2fe370
canonical_tree=a4bc06de49527b4c6703930db4d67ff8a77d046b
test "$(git rev-parse HEAD^)" = "$canonical"
test "$(git rev-parse HEAD^^)" = "$base"
test "$(git rev-parse HEAD^^{tree})" = "$canonical_tree"
test "$(git rev-parse "${base}^{tree}")" = "$base_tree"
test -z "$(git status --porcelain --untracked-files=no)"
p=scripts/r81-root-old
cmp <(git diff --name-only "$base" "$canonical" | LC_ALL=C sort) "$p/source-paths.txt"
cmp <(git diff --name-only "$canonical" HEAD | LC_ALL=C sort) "$p/helper-paths.txt"
echo "28bf06ffe1a36c32fcdc0f5025a9b720fdcac8ef3622478f825537e5962f0729  $p/source-pins.sha256" | sha256sum -c -
sha256sum -c "$p/source-pins.sha256"
echo "2b89df8571d0f78a99d4113c90e7eb4fd0e0fab7b05e701d3b5fb8cd851fd31c  $p/helper-pins.sha256" | sha256sum -c -
sha256sum -c "$p/helper-pins.sha256"
git diff --check "$base" "$canonical"
git diff --check "$canonical" HEAD
printf 'R81 exact old helper=%s tree=%s canonical=%s base=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$canonical" "$base"
