#!/usr/bin/env bash
set -euo pipefail
base=32835f0edf17eb1a71c06105e9f91d9aaa6988f6
base_tree=aa8c62c586e302ab0bf677187e331edd0d0d49ce
canonical=3c6b96eb204e0041b2ae92e89238d4cfae2fe370
canonical_tree=a4bc06de49527b4c6703930db4d67ff8a77d046b
product=78c03de006801007fd8378047c15c28550dc6dbe
product_tree=9e98fcf779d551fc98b8bb85cc436b2de536c00b
normalized=1fe374a18ba13f3590b6e0ca8857a9f15de38d47
normalized_tree=44bf13489d9e15454b459cf1d1894efe545d73d0
test "$(git rev-list --parents -n1 HEAD)" = "$(git rev-parse HEAD) $normalized"
test "$(git rev-list --parents -n1 "$normalized")" = "$normalized $product"
test "$(git rev-list --parents -n1 "$product")" = "$product $canonical"
test "$(git rev-list --parents -n1 "$canonical")" = "$canonical $base"
for pair in "$base:$base_tree" "$canonical:$canonical_tree" "$product:$product_tree" "$normalized:$normalized_tree"; do
  ref=${pair%%:*}; tree=${pair#*:}; test "$(git rev-parse "$ref^{tree}")" = "$tree"
done
test -z "$(git status --porcelain --untracked-files=no)"
p=scripts/r81-root-corrected
# The actual formatter normalized 16 Rust paths. The only additional sibling
# change is one independently reviewed desired-path browser navigation fixture.
cmp <(git diff --name-only "$product" "$normalized" | LC_ALL=C sort) "$p/normalization-paths.txt"
sha256sum -c "$p/format-pins.sha256"
python3 - "$product" <<'PYREPAIR'
import difflib, hashlib, subprocess, sys
from pathlib import Path
n='scripts/r81-studio-frame-selected/frame-browser.cjs'
old=subprocess.check_output(['git','show',sys.argv[1]+':'+n]);new=Path(n).read_bytes()
assert hashlib.sha256(old).hexdigest()=='5836d1a2bee622478567659f089ba5660da2f55a2d97efa9df6e3bc2c245960f'
assert hashlib.sha256(new).hexdigest()=='b0f2826cb3646384d88f6e233d1e48fa2a6ebd160f659a6cebd1a079026e213e'
delta=''.join(difflib.unified_diff(old.decode().splitlines(keepends=True),new.decode().splitlines(keepends=True),fromfile='a/'+n,tofile='b/'+n)).encode()
expected=Path('scripts/r81-root-corrected/navigation-only.patch').read_bytes()
assert delta==expected and hashlib.sha256(expected).hexdigest()=='ec2ad12b98321fa5e6517864f1a52a71a7b62f64b86710bbff575fd2f0b4eb97'
PYREPAIR
cmp <(git diff --name-only "$base" "$normalized" | LC_ALL=C sort) "$p/source-paths.txt"
cmp <(git diff --name-only "$normalized" HEAD | LC_ALL=C sort) "$p/helper-paths.txt"
echo "373b15efaee66a55a3a2b31ca8bc61ee53e09086f6613dbf8c23cf18a3373747  $p/source-pins.sha256" | sha256sum -c -
sha256sum -c "$p/source-pins.sha256"
echo "20b198f911f3dcdc6691f8a072b619c1325fe493afca68563972b15cb7bed37a  $p/helper-pins.sha256" | sha256sum -c -
sha256sum -c "$p/helper-pins.sha256"
git diff --check "$base" "$normalized"
git diff --check "$normalized" HEAD
printf 'R81 exact corrected helper=%s tree=%s normalized=%s product=%s canonical=%s base=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$normalized" "$product" "$canonical" "$base"
