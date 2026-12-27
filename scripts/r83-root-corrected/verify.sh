#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
cd "$(git rev-parse --show-toplevel)"
base=db331d60c9483d7e58698197f5a393886e9b0063
base_tree=29486d0027e82ad7bc3ec615d67f7d008941165d
canonical=058af78723d7b598d5ed876f7de982ce379d6c7d
canonical_tree=564061d55ce91c1477032f71eb716df5b9a01478
product=f3bffa8812890556fa6767a7c21c59142d52a4ad
product_tree=b80e9ff970b28fef8b74b79becd35b1ca447558f
normalized=624705c0e96131b8117d25a51feb50e0daea99e0
normalized_tree=b26290c5dead8919cee55ffe2a260fe6dbe3e156
p=scripts/r83-root-corrected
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
test "$(wc -l < "$p/canonical-paths.txt")" -eq 26
test "$(wc -l < "$p/product-paths.txt")" -eq 24
test "$(wc -l < "$p/normalization-paths.txt")" -eq 21
test "$(wc -l < "$p/source-paths.txt")" -eq 46
echo "e95ad63fe005ea4f264c614532547b50d765a84ed8453f37a4cb919b665b6a49  $p/source-pins.sha256" | sha256sum -c -
echo "056945fc9c78b136480c84f9a90505b2e73322378e9927f884a0286fa90b415f  $p/rows.json" | sha256sum -c -
echo "200945320db8b6c6afd0ff8e618ca1c4bcc683448b39becc487bc8d3176a7552  $p/scope-rows.json" | sha256sum -c -
sha256sum --strict -c "$p/source-pins.sha256"
python3 - "$product" "$normalized" <<'PY'
import hashlib,json,subprocess,sys
from pathlib import Path
p=Path('scripts/r83-root-corrected')
rows=json.loads((p/'scope-rows.json').read_bytes())
changed=json.loads((p/'rows.json').read_bytes())
assert len(rows)==26 and len({x['path'] for x in rows})==26
assert len(changed)==21 and {x['path'] for x in changed}=={x['path'] for x in rows if x['changed']}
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
echo "b8c646efac2cdd8d6737811cec5686d97c4148d1999ec0663bb4d8fc148efcdb  $p/helper-pins.sha256" | sha256sum -c -
sha256sum --strict -c "$p/helper-pins.sha256"
git diff --check "$base" "$normalized"
git diff --check "$normalized" HEAD
printf 'R83_ROOT_CORRECTED_EXACT helper=%s tree=%s normalized=%s product=%s canonical=%s base=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$normalized" "$product" "$canonical" "$base"
