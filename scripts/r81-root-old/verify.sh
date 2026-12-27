#!/usr/bin/env bash
set -euo pipefail
base=32835f0edf17eb1a71c06105e9f91d9aaa6988f6
base_tree=aa8c62c586e302ab0bf677187e331edd0d0d49ce
canonical=d9e7b5799c7ae1612655d5f03c4a16dc47c623c7
canonical_tree=cfda85cf5d4a15a0f163c89bc3591a0a2304d715
test "$(git rev-parse HEAD^)" = "$canonical"
test "$(git rev-parse HEAD^^)" = "$base"
test "$(git rev-parse HEAD^^{tree})" = "$canonical_tree"
test "$(git rev-parse "${base}^{tree}")" = "$base_tree"
test -z "$(git status --porcelain --untracked-files=no)"
p=scripts/r81-root-old
cmp <(git diff --name-only "$base" "$canonical" | LC_ALL=C sort) "$p/source-paths.txt"
cmp <(git diff --name-only "$canonical" HEAD | LC_ALL=C sort) "$p/helper-paths.txt"
echo "8263fc2505d7a45373a5036a53d91b75c025ee7e1c050bd9157654cb47cdf591  $p/source-pins.sha256" | sha256sum -c -
sha256sum -c "$p/source-pins.sha256"
echo "efaa4161d52bc7294101a4e7bffdad9e49916e1bce7f901815e37c5903f7d0c2  $p/helper-pins.sha256" | sha256sum -c -
sha256sum -c "$p/helper-pins.sha256"
git diff --check "$base" "$canonical"
git diff --check "$canonical" HEAD
printf 'R81 exact old helper=%s tree=%s canonical=%s base=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$canonical" "$base"
