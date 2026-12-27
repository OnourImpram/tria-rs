#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
cd "$(git rev-parse --show-toplevel)"
base=a837d11f73cedea0d6efe2c257f95d4c05bf04f6
base_tree=94c52e26b9260dcc0d850b0f1d0b11f0f404cee7
canonical=55e59fff3ba7f4875c1a10048be969ee763255d1
canonical_tree=89282801b5747fc7c334eddbef9bb63418647cf2
product=7a0fe8723a74f066ed576b34a7f74f1d6804ad7d
product_tree=ca6b51c19b653d0a3310e60db9d67b34aff6587a
normalized=d8e98d87e031aa6bda0dd77aeb5b15f3f170039d
normalized_tree=7f6740e95f4bd45ee7795214e17cfb7eaaf7a7fc
p=scripts/r82-root-corrected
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
test "$(wc -l < "$p/canonical-paths.txt")" -eq 23
test "$(wc -l < "$p/product-paths.txt")" -eq 18
test "$(wc -l < "$p/normalization-paths.txt")" -eq 14
test "$(wc -l < "$p/source-paths.txt")" -eq 37
echo "17801a9a2b76c3fec026c1ac9c2de22146c9d61975e1fb6a96d73a74a428c3ad  $p/source-pins.sha256" | sha256sum -c -
echo "60a8a436984aa074dcb7d912a9adfb4fd083fcc97f53e7ce3678981c32c6ea60  $p/rows.json" | sha256sum -c -
echo "b1c070716a683943a1edcc4d097d220edaf7f8d76f81218b6ce82a1dd0c566aa  $p/scope-rows.json" | sha256sum -c -
sha256sum --strict -c "$p/source-pins.sha256"
python3 - "$product" "$normalized" <<'PY'
import hashlib,json,subprocess,sys
from pathlib import Path
p=Path('scripts/r82-root-corrected')
rows=json.loads((p/'scope-rows.json').read_bytes())
changed=json.loads((p/'rows.json').read_bytes())
assert len(rows)==23 and len({x['path'] for x in rows})==23
assert len(changed)==14 and {x['path'] for x in changed}=={x['path'] for x in rows if x['changed']}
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
echo "1e42643986375b9aa7a55795f625e15b773568241a06862f09655614f2008dec  $p/helper-pins.sha256" | sha256sum -c -
sha256sum --strict -c "$p/helper-pins.sha256"
git diff --check "$base" "$normalized"
git diff --check "$normalized" HEAD
printf 'R82_ROOT_CORRECTED_EXACT helper=%s tree=%s normalized=%s product=%s canonical=%s base=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$normalized" "$product" "$canonical" "$base"
