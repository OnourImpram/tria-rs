#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
cd "$(git rev-parse --show-toplevel)"
base=3f928c115d7b200ce60cceada805025ab216a18b
base_tree=e3b972e1166dc280f12ffde8afb1cb370a3fd9de
canonical=d8573f7b834a13e6554901a1245949b29e8a1321
canonical_tree=becb30780ec7e5c486c7fef65b3529b1d1ad405d
product=cd582de0d97fb8ed2efcf78179603b5876836671
product_tree=be21b23230b4f159e2d31ef2e67f74517d1a2f8d
normalized=bc802e78a9ed8dee4db80cac616c31d847eb4355
normalized_tree=abecdbf5c032a81491cd16e432d6b3d6de65e1ce
p=scripts/r86-root-corrected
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
test "$(wc -l < "$p/canonical-paths.txt")" -eq 25
test "$(wc -l < "$p/product-paths.txt")" -eq 25
test "$(wc -l < "$p/normalization-paths.txt")" -eq 20
test "$(wc -l < "$p/source-paths.txt")" -eq 47
echo "592af4afdebc6c096239fcf19dd23d2d47097a85ebe6eda95eb5ad0580d2da35  $p/source-pins.sha256" | sha256sum -c -
echo "b5d203a8042f927a6c7d1837dbb14fd421c5981169d58dba39bf105eba511ea5  $p/rows.json" | sha256sum -c -
echo "fb128f18c73a56163f54f14c160d09776209940c3c16c4931c90255ab7479eff  $p/scope-rows.json" | sha256sum -c -
echo "753fa9645bdf3bddbd842eb9f3c6036750e812fc965ce74ed6f17b22aab1db27  $p/canonical-paths.txt" | sha256sum -c -
echo "bcf4a2573837a55b74b0a74744ba93824c87f0542be91b0ada53479d06a375c5  $p/product-paths.txt" | sha256sum -c -
echo "d18025ceaba53d4b1ec153af686b34ddaaadb6c47024ad88012ea9f7c7ea3d24  $p/normalization-paths.txt" | sha256sum -c -
echo "59679bc8fe439d9df9e2ce00e0924268ed8c89607eef49b73f044b8e58bc2c06  $p/source-paths.txt" | sha256sum -c -
sha256sum --strict -c "$p/source-pins.sha256"
python3 - "$product" "$normalized" <<'PY'
import hashlib,json,subprocess,sys
from pathlib import Path
p=Path('scripts/r86-root-corrected')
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
echo "${TRIA_R86_HELPER_MAP_SHA:?missing immutable helper map pin}  $p/helper-pins.sha256" | sha256sum -c -
sha256sum --strict -c "$p/helper-pins.sha256"
git diff --check "$base" "$normalized"
git diff --check "$normalized" HEAD
printf 'R86_ROOT_CORRECTED_EXACT helper=%s tree=%s normalized=%s product=%s canonical=%s base=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$normalized" "$product" "$canonical" "$base"
