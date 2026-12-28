#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
cd "$(git rev-parse --show-toplevel)"
base=457442ffcc8a72b912d4af3f8e7e06dae65bce15
base_tree=1655d5948d62fb8326de259f311009637efb0588
canonical=e00dd0023de51a1d83e3312cd6192a28834837be
canonical_tree=417aad37655f39eddec0a234da9860e6936208c7
product=e9b6f91d554ab22b00fb6ad5c50f388f8f7a118c
product_tree=e707d4afac9db2af8e5086febde669b8e310994c
normalized=80863cc3e589a73a95315fab0b5e708a4095ed23
normalized_tree=a7bc42b0de77e129a7faee25ae201b96f87d50ab
p=scripts/r85-root-studio-v2
test "$(git show -s --format=%P HEAD)" = "$normalized"
test "$(git show -s --format=%P "$normalized")" = "$product"
test "$(git show -s --format=%P "$product")" = "$canonical"
test "$(git show -s --format=%P "$canonical")" = "$base"
for pair in "$base:$base_tree" "$canonical:$canonical_tree" "$product:$product_tree" "$normalized:$normalized_tree"; do
  test "$(git rev-parse "${pair%%:*}^{tree}")" = "${pair#*:}"
done
test -z "$(git status --porcelain --untracked-files=all)"
cmp <(git diff --name-only "$base" "$canonical" | sort) "$p/canonical-paths.txt"
cmp <(git diff --name-only "$canonical" "$product" | sort) "$p/product-paths.txt"
cmp <(git diff --name-only "$product" "$normalized" | sort) "$p/normalization-paths.txt"
cmp <(git diff --name-only "$base" "$normalized" | sort) "$p/source-paths.txt"
cmp <(git diff --name-only "$normalized" HEAD | sort) "$p/helper-paths.txt"
test "$(wc -l < "$p/canonical-paths.txt")" -eq 27
test "$(wc -l < "$p/product-paths.txt")" -eq 28
test "$(wc -l < "$p/normalization-paths.txt")" -eq 18
test "$(wc -l < "$p/source-paths.txt")" -eq 51
echo "b1afa379e236a1b3eb58b26a00b9aaef38b5e8ce952a046c6e636bde8192d274  $p/source-pins.sha256" | sha256sum -c -
echo "0ee79283bd2a0d7317805867b913c4a65d202a11a9a216fa2d9e1f6bbd2ad776  $p/rows.json" | sha256sum -c -
echo "add8aa52dcd7a61a26fa62f53b8cee5cbf17c5a618c51ad7dd97424a5fe64a7e  $p/scope-rows.json" | sha256sum -c -
echo "96c84ff015735f46400b93e783f8aad6cf73854b6729f2585ca6d2b5fbd2064a  $p/canonical-paths.txt" | sha256sum -c -
echo "92ff6f8d189eac0b321221f94b683a6c30b4fbe4c59fa37f3ed02de6f6653a42  $p/product-paths.txt" | sha256sum -c -
echo "23f3d5816264f164531775c3f2ae5b6fda5915904f70b58cb12881cc91f875c7  $p/normalization-paths.txt" | sha256sum -c -
echo "5dfc283ed9dd21c3e2c4baacccadbff102b2a2f23d3c40abbb4628b68fc86564  $p/source-paths.txt" | sha256sum -c -
sha256sum --strict -c "$p/source-pins.sha256"
python3 - "$product" "$normalized" <<'PY'
import hashlib,json,subprocess,sys
from pathlib import Path
p=Path('scripts/r85-root-studio-v2')
rows=json.loads((p/'scope-rows.json').read_bytes())
changed=json.loads((p/'rows.json').read_bytes())
assert len(rows)==30 and len({x['path'] for x in rows})==30
assert len(changed)==18 and {x['path'] for x in changed}=={x['path'] for x in rows if x['changed']}
assert {x['path'] for x in changed}==set((p/'normalization-paths.txt').read_text().splitlines())
for x in rows:
    path=x['path']
    for prefix,ref in [('old',sys.argv[1]),('new',sys.argv[2])]:
        b=subprocess.check_output(['git','show',ref+':'+path])
        blob=subprocess.check_output(['git','rev-parse',ref+':'+path],text=True).strip()
        assert len(b)==x[prefix+'Bytes'] and hashlib.sha256(b).hexdigest()==x[prefix+'Sha256'] and blob==x[prefix+'GitBlob'],path
        if prefix=='new': assert Path(path).read_bytes()==b,path
    assert x['changed']==(x['oldSha256']!=x['newSha256'])
PY
echo "197923a048919a0666a08d5a5a52710476f6565f8bff6b7c72cb2b4b67601873  $p/helper-pins.sha256" | sha256sum -c -
sha256sum --strict -c "$p/helper-pins.sha256"
git diff --check "$base" "$normalized"
git diff --check "$normalized" HEAD
printf 'R85_ROOT_STUDIO_V2_EXACT helper=%s tree=%s normalized=%s product=%s canonical=%s base=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$normalized" "$product" "$canonical" "$base"
