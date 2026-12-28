#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
cd "$(git rev-parse --show-toplevel)"
base=3f928c115d7b200ce60cceada805025ab216a18b
canonical=d8573f7b834a13e6554901a1245949b29e8a1321
product=cd582de0d97fb8ed2efcf78179603b5876836671
v1=bc802e78a9ed8dee4db80cac616c31d847eb4355
v2=114ed26fba04ca16999b1865a6e39e922297e5a2
old_helper=29b906427cafdbadddf203823f1cca3564ca1c6e
fixture=crates/tria-wasm/src/geometry/r86_closest_surface_tests.rs
p=scripts/r86-web-v2-root
test "$(git show -s --format=%P HEAD)" = "$v2"
test "$(git show -s --format=%P "$v2")" = "$v1"
test "$(git show -s --format=%P "$old_helper")" = "$v1"
test "$(git show -s --format=%P "$v1")" = "$product"
test "$(git show -s --format=%P "$product")" = "$canonical"
test "$(git show -s --format=%P "$canonical")" = "$base"
for pair in "$base:e3b972e1166dc280f12ffde8afb1cb370a3fd9de" "$canonical:becb30780ec7e5c486c7fef65b3529b1d1ad405d" "$product:be21b23230b4f159e2d31ef2e67f74517d1a2f8d" "$v1:abecdbf5c032a81491cd16e432d6b3d6de65e1ce" "$v2:2508314374001187b5841f25475cdde93e07bd4b" "$old_helper:c19d65f017b452aadfea589e0bf9e10443c1c8e9"; do
  test "$(git rev-parse "${pair%%:*}^{tree}")" = "${pair#*:}"
done
test -z "$(git status --porcelain --untracked-files=all)"
test "$(git diff --name-only "$v1" "$v2")" = "$fixture"
cmp <(git diff --name-only "$base" "$v2" | sort) "$p/source-paths.txt"
test "$(wc -l < "$p/source-paths.txt")" -eq 47
cmp <(git diff --name-only "$v2" HEAD | sort) "$p/helper-paths.txt"
echo '59679bc8fe439d9df9e2ce00e0924268ed8c89607eef49b73f044b8e58bc2c06  scripts/r86-web-v2-root/source-paths.txt' | sha256sum -c -
echo '820bec3d150f3e1387dbcb5cf4fdb1084b6ee852ff76d2733657a36d476f518c  scripts/r86-web-v2-root/source-pins.sha256' | sha256sum -c -
sha256sum --strict -c "$p/source-pins.sha256"
echo 'fb128f18c73a56163f54f14c160d09776209940c3c16c4931c90255ab7479eff  scripts/r86-web-v2-root/formatter-scope-rows.json' | sha256sum -c -
python3 - "$product" "$v1" "$v2" "$fixture" <<'PY'
from pathlib import Path
import subprocess,hashlib,json,sys
repo=lambda ref,n: subprocess.check_output(['git','show',ref+':'+n])
prod,v1,v2,fixture=sys.argv[1:]
p=Path('scripts/r86-web-v2-root')
rows=json.loads((p/'formatter-scope-rows.json').read_bytes())
assert len(rows)==27 and len({r['path'] for r in rows})==27 and sum(r['changed'] for r in rows)==20
changed=b"    let invalid: [(u32, &[f32], f32, u32, &[f32]); 15] = ["
repaired=b"    type InvalidCase<'a> = (u32, &'a [f32], f32, u32, &'a [f32]);\n    let invalid: [InvalidCase<'_>; 15] = ["
old=repo(v1,fixture);new=repo(v2,fixture)
assert len(old)==4772 and hashlib.sha256(old).hexdigest()=='3b5bca5e6c7ff8a123e563bbc8f890c42320b27890799dc4f7d752b38697ff06'
assert len(new)==4822 and hashlib.sha256(new).hexdigest()=='57fba9aec2932dd0c68c79e50c07bead6b807405f63543ff6e1545b530ec569a'
assert old.count(changed)==new.count(repaired)==1 and old.replace(changed,repaired)==new
for r in rows:
 n=r['path']
 for phase,ref in [('old',prod),('new',v1)]:
  b=repo(ref,n);assert len(b)==r[phase+'Bytes'] and hashlib.sha256(b).hexdigest()==r[phase+'Sha256']
  assert subprocess.check_output(['git','rev-parse',ref+':'+n],text=True).strip()==r[phase+'GitBlob']
 assert repo(v2,n)==(new if n==fixture else repo(v1,n))==Path(n).read_bytes()
PY
echo "${TRIA_R86_WEB_V2_HELPER_MAP_SHA:?missing helper map pin}  $p/helper-pins.sha256" | sha256sum -c -
sha256sum --strict -c "$p/helper-pins.sha256"
git diff --check "$v1" "$v2"
git diff --check "$v2" HEAD
printf 'R86_WEB_V2_ROOT_EXACT helper=%s tree=%s repaired=%s originalNormalized=%s originalHelper=%s\n' "$(git rev-parse HEAD)" "$(git rev-parse HEAD^{tree})" "$v2" "$v1" "$old_helper"
