#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
cd "$(git rev-parse --show-toplevel)"
base=92d12cbbfe4c77533b3a1467ae7dcac908418f69
base_tree=713be7e1139f384a3cbd9c2cfbd5a901301d721b
canonical=29de6b10a490806515af308d08c1f45a199c6707
canonical_tree=b8ec40f58e573b6f1b6355322b6727271290923e
product=5cdc3cf1ace39147ec1f59d4e9f1fa9665a170c6
product_tree=9b163aee1fb1d7e9a5399af7c0ddde6c9c80f68f
normalized=b47e94abbf371909fa4b31fbca0af4d77284ee20
normalized_tree=e139be0191c3f5f675a4f04228cb0d5d604c436a
p=scripts/r87-corrected-root
parent() { git cat-file commit "$1" | sed -n '/^$/q;s/^parent //p'; }
test "$(parent HEAD)" = "$normalized"
test "$(parent "$normalized")" = "$product"
test "$(parent "$product")" = "$canonical"
test "$(parent "$canonical")" = "$base"
for pair in "$base:$base_tree" "$canonical:$canonical_tree" "$product:$product_tree" "$normalized:$normalized_tree"; do
  test "$(git rev-parse "${pair%%:*}^{tree}")" = "${pair#*:}"
done
test -z "$(git status --porcelain --untracked-files=all)"
cmp <(git diff --name-only "$base" "$canonical" | sort) "$p/canonical-paths.txt"
cmp <(git diff --name-only "$canonical" "$product" | sort) "$p/product-paths.txt"
cmp <(git diff --name-only "$product" "$normalized" | sort) "$p/normalization-paths.txt"
cmp <(git diff --name-only "$base" "$normalized" | sort) "$p/source-paths.txt"
cmp <(git diff --name-only "$normalized" HEAD | sort) "$p/helper-paths.txt"
test "$(wc -l < "$p/product-paths.txt")" -eq 22
test "$(wc -l < "$p/normalization-paths.txt")" -eq 16
echo "f0bfaf8cf978e63b1513bd78c687d0865986b2c80631f1cb400df7eb08d75e32  $p/canonical-paths.txt" | sha256sum -c -
echo "ddc72f566864c122899484099e4512896dd3e9419a1685aaefc5987bd452844d  $p/formatter-rows.json" | sha256sum -c -
echo "bcf5508a07d8db127a087c715ca098d68518d10570fd81b0aa559b8788c7e946  $p/normalization-paths.txt" | sha256sum -c -
echo "7e2f8dd7091d3fb299288a45f920d5b3a6d1bb7b7634a880f11b11c211cf0b31  $p/product-paths.txt" | sha256sum -c -
echo "4bfadf53f7527760c6c9ef7a56c175d73bf18e885aca1c6cee134bb31976be76  $p/source-paths.txt" | sha256sum -c -
echo "7ad6bc0f5b7808ec380f2c57f2513fb374b250973a68859b014473c3098d7b98  $p/source-pins.sha256" | sha256sum -c -
sha256sum --strict -c "$p/source-pins.sha256"
python3 - "$product" "$normalized" <<'PY'
import hashlib,json,subprocess,sys
from pathlib import Path
p=Path('scripts/r87-corrected-root')
rows=json.loads((p/'formatter-rows.json').read_bytes())
assert len(rows)==22 and len({x['path'] for x in rows})==22
assert {x['path'] for x in rows if x['changed']}==set((p/'normalization-paths.txt').read_text().splitlines())
for x in rows:
    path=x['path']
    for k,ref in [('before',sys.argv[1]),('after',sys.argv[2])]:
        b=subprocess.check_output(['git','show',ref+':'+path])
        blob=subprocess.check_output(['git','rev-parse',ref+':'+path],text=True).strip()
        assert len(b)==x[k+'_bytes'] and hashlib.sha256(b).hexdigest()==x[k] and blob==x[k+'_blob'],path
        if k=='after': assert Path(path).read_bytes()==b,path
    assert x['changed']==(x['before']!=x['after'])
PY
echo "${TRIA_R87_HELPER_MAP_SHA:?missing immutable helper map pin}  $p/helper-pins.sha256" | sha256sum -c -
sha256sum --strict -c "$p/helper-pins.sha256"
git diff --check "$base" "$normalized"
git diff --check "$normalized" HEAD
printf 'R87_ROOT_CORRECTED_EXACT helper=%s tree=%s normalized=%s product=%s canonical=%s base=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$normalized" "$product" "$canonical" "$base"
