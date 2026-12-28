#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
cd "$(git rev-parse --show-toplevel)"
base=d47f6d9bacf63c297c522d0e72d538dd67d7a82f
base_tree=3275c691c041c48e3860846cf98175831ffd4ded
canonical=57328d9d104373bf53cea3f48830eca9db2cde8d
canonical_tree=ae159b9e72c07061b1be49dc5975a87134db42ee
product=f4789ffef19ba399c284bdb5b9143784939ddf5e
product_tree=4d604e0eba06780f1c06c055c326da1ab82c2b73
normalized=482d53d408cb14264d4c13002472ff3fbb190a06
normalized_tree=e81ebc4cdd71357f87b2dcc2f0272f2741d2d6d3
p=scripts/r84-root-corrected
test "$(git show -s --format=%P HEAD)" = "$normalized"
test "$(git show -s --format=%P "$normalized")" = "$product"
test "$(git show -s --format=%P "$product")" = "$canonical"
test "$(git show -s --format=%P "$canonical")" = "$base"
for pair in "$base:$base_tree" "$canonical:$canonical_tree" "$product:$product_tree" "$normalized:$normalized_tree"; do
  test "$(git rev-parse "${pair%%:*}^{tree}")" = "${pair#*:}"
done
test -z "$(git status --porcelain --untracked-files=no)"
cmp <(git diff --name-only "$base" "$canonical" | sort) "$p/canonical-paths.txt"
cmp <(git diff --name-only "$canonical" "$product" | sort) "$p/product-paths.txt"
cmp <(git diff --name-only "$product" "$normalized" | sort) "$p/normalization-paths.txt"
cmp <(git diff --name-only "$base" "$normalized" | sort) "$p/source-paths.txt"
cmp <(git diff --name-only "$normalized" HEAD | sort) "$p/helper-paths.txt"
test "$(wc -l < "$p/canonical-paths.txt")" -eq 25
test "$(wc -l < "$p/product-paths.txt")" -eq 23
test "$(wc -l < "$p/normalization-paths.txt")" -eq 20
test "$(wc -l < "$p/source-paths.txt")" -eq 46
echo "1cdf386813bf165d6a9c3052dc5cb33d236d4e95d2605757776328d516589f6f  $p/source-pins.sha256" | sha256sum -c -
echo "d152b31d891132b31bc8519401809c6a9e9cbd771d05e2f6c5ffa0508ad8fb4e  $p/rows.json" | sha256sum -c -
echo "18e525c6624d73debe5adcb387fcf000e6c438f5fc088cb6215387854b4b26d3  $p/scope-rows.json" | sha256sum -c -
sha256sum --strict -c "$p/source-pins.sha256"
python3 - "$product" "$normalized" <<'PY'
import hashlib,json,subprocess,sys
from pathlib import Path
p=Path('scripts/r84-root-corrected')
rows=json.loads((p/'scope-rows.json').read_bytes())
changed=json.loads((p/'rows.json').read_bytes())
assert len(rows)==27 and len({x['path'] for x in rows})==27
assert len(changed)==20 and {x['path'] for x in changed}=={x['path'] for x in rows if x['changed']}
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
echo "125b00df8e93a996fb8a2464383a260892f2cf7bd544092021e285d1df29285d  $p/helper-pins.sha256" | sha256sum -c -
sha256sum --strict -c "$p/helper-pins.sha256"
git diff --check "$base" "$normalized"
git diff --check "$normalized" HEAD
printf 'R84_ROOT_CORRECTED_EXACT helper=%s tree=%s normalized=%s product=%s canonical=%s base=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$normalized" "$product" "$canonical" "$base"
