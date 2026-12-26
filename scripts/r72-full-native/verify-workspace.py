#!/usr/bin/env python3
"""R72 exact actual workspace guard: all retained R71 names and 13 new tests."""
import argparse,collections,difflib,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='041c4a354b95fb56969fc8fb5ebc4992c8689754'
BASE_TREE='29e5caf04d22921650b47f0b8840fa7924159c11'
TEST='0a507219d79b7b5b16eea2b588d21fd1165615c2'
TEST_TREE='c75ba58e6e47a09d49b376b093afcbae6341f95e'
PRIOR_NATIVE_TREE_SHA='92ce17ecee873f4de4175a51840229b9221c8fdba45a10e53c1124c8acc58dec'
NATIVE_ROOTS=['Cargo.toml','Cargo.lock']+['crates/'+x for x in ('tria','tria-animation','tria-assets','tria-audio','tria-camera','tria-extras','tria-geometry','tria-lod','tria-math','tria-particles','tria-physics','tria-render','tria-scene','tria-shader','tria-shadows','tria-splats','tria-text')]
PRIOR={'artifact':17924236871,'run':51978783356,'bytes':96004,'sha256':'effae898b355fadf9e093b44557edeead472e12275ad30fe00843d3104ade528','actual_product':'1105ffa48558997abfd95c08361d503d0f90591f','actual_tree':'e97584520b66627d8913ee5940cb3ced49f77afc','debug_sha256':'c2c9b5402ff220819f95cb532337ed0492557e0965a61f1ebedf91a28d47b971','release_sha256':'a3b7ad354e6b11372e60222f8699235d2bc561373b7dbd5c3f94c709bb8d4cd7','receipt_sha256':'b89d3940c65c5e331c216155f7003c139d5bd35cc44c6440c0f9ceba6e7e9672'}
PRIOR_CANONICAL='309275a3127ccff539740bf554b513260cd54277fa82153ad680e9d52065a7fa'
NEW_GROUPS={
 ('tria-assets','tests/r72_indexed_tga.rs'):{
  'r72_prior_nonindexed_tga_exact','r72_prior_tga_limits_and_short_payload',
  'r72_desired_indexed_tga_all_origins_raw_rle','r72_desired_indexed_tga_content_and_bounds',
  'r72_domain_indexed_tga_invalid_or_unsupported_headers','r72_desired_mtl_indexed_tga_image_decode'},
 ('tria-geometry','tests/r72_outline_legacy.rs'):{
  'r72_legacy_ordinary_cube_and_ordered_square','r72_legacy_seams_creases_and_nonmanifold','r72_legacy_degenerate_empty_and_topology'},
 ('tria-geometry','tests/r72_outline_desired.rs'):{
  'r72_desired_noncollinear_cancellation_retains_borders','r72_desired_tiny_finite_areas_retain_borders_and_crease','r72_desired_huge_finite_areas_retain_borders_and_crease'},
 ('tria-render','tests/r72_world_sprite_subview.rs'):{
  'r72_world_sprite_perspective_subviews_preserve_projected_extent'}
}
COUNT_OLD=(1548,0,13,312)
COUNT_NEW=(1561,0,13,316)
PACKAGES={'tria':[354,0,1,64],'tria-animation':[50,0,0,17],'tria-assets':[214,0,0,30],'tria-audio':[4,0,0,2],'tria-camera':[42,0,0,9],'tria-extras':[9,0,0,2],'tria-geometry':[172,0,0,28],'tria-lod':[4,0,0,2],'tria-math':[21,0,0,3],'tria-particles':[5,0,0,2],'tria-physics':[286,0,5,59],'tria-render':[332,0,7,80],'tria-scene':[32,0,0,7],'tria-shader':[7,0,0,2],'tria-shadows':[3,0,0,2],'tria-splats':[23,0,0,5],'tria-text':[3,0,0,2]}
HEADER=re.compile(r'^\s*(?:Running (?P<src>.+?) \((?P<exe>[^\n]+)\)|Doc-tests (?P<doc>\S+))\s*$',re.M)
RESULT=re.compile(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;[^\n]*$',re.M)
def canonical(groups):
 return H('\n'.join(sorted(json.dumps(g,sort_keys=True,separators=(',',':')) for g in groups)).encode())
def parse(raw):
 s=raw.decode();heads=list(HEADER.finditer(s));ends=list(RESULT.finditer(s))
 assert heads and len(heads)+1==len(ends)==len(re.findall(r'(?m)^test result:',s)), 'exact known rustdoc split only'
 groups=[]
 for i,h in enumerate(heads):
  block=s[h.end():heads[i+1].start() if i+1<len(heads) else len(s)]
  sums=list(RESULT.finditer(block));split=h['doc']=='tria_render';assert len(sums)==(2 if split else 1)
  if h['doc']:
   pkg=h['doc'].replace('_','-');src='Doc-tests '+h['doc']
  else:
   exe=h['exe'].replace('\\','/');m=re.search(r'/build/(tria(?:-[a-z]+)?)/[^/]+/out/',exe);assert m is not None,h.groupdict()
   pkg=m[1];src=h['src'].replace('\\','/')
  if split:assert [tuple(map(int,m.groups()[1:])) for m in sums]==[(12,0,0,0,0),(1,0,0,0,0)]
  begin=0
  for sub,m in enumerate(sums):
   passed,failed,ignored,measured,filtered=map(int,m.groups()[1:]);assert m[1]=='ok' and failed==measured==filtered==0
   seg=block[begin:m.start()];begin=m.end()
   names=re.findall(r'(?m)^test (.+?) \.\.\. (ok|ignored|FAILED)(?:[^\n]*)$',seg)
   assert len(names)==len(set(names))==passed+ignored,(pkg,src,passed,ignored)
   assert sum(status=='ok' for _,status in names)==passed and sum(status=='ignored' for _,status in names)==ignored
   assert re.findall(r'(?m)^running (\d+) tests?\s*$',seg)==[str(passed+ignored)],(pkg,src,sub)
   groups.append({'package':pkg,'source':src,'subgroup':sub,'passed':passed,'failed':failed,'ignored':ignored,'measured':measured,'filtered':filtered,'named':[list(x) for x in sorted(names)]})
 assert len({(g['package'],g['source'],g['subgroup']) for g in groups})==len(groups),'duplicate package/target'
 return groups
def totals(groups):
 return (sum(g['passed'] for g in groups),sum(g['failed'] for g in groups),sum(g['ignored'] for g in groups),len(groups))
def packages(groups):
 p=collections.defaultdict(lambda:[0,0,0,0])
 for g in groups:
  v=p[g['package']]
  v[0]+=g['passed'];v[1]+=g['failed'];v[2]+=g['ignored'];v[3]+=1
 return dict(sorted(p.items()))
def git(repo,*args):
 return subprocess.check_output(['git','-C',str(repo),*args])
def parents(repo,commit):
 return git(repo,'show','-s','--format=%P',commit).decode().split()
def bind(repo,product):
 # This binder creates pins only for an exact, explicitly selected canonical
 # normalized product commit. There is no floating branch or placeholder.
 assert re.fullmatch(r'[0-9a-f]{40}',product),product
 assert git(repo,'rev-parse',product+'^{commit}',BASE+'^{tree}',TEST+'^{tree}').decode().splitlines()==[product,BASE_TREE,TEST_TREE]
 assert parents(repo,product)==[TEST] and parents(repo,TEST)==[BASE]
 old_native=git(repo,'ls-tree','-r',BASE,'--',*NATIVE_ROOTS)
 assert len(old_native.splitlines())==521 and H(old_native)==PRIOR_NATIVE_TREE_SHA
 if subprocess.run(['git','-C',str(repo),'cat-file','-e',PRIOR['actual_product']+'^{commit}'],capture_output=True).returncode==0:
  assert git(repo,'ls-tree','-r',PRIOR['actual_product'],'--',*NATIVE_ROOTS)==old_native
 native=git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 assert len(native.splitlines())==526 and native!=old_native
 # Four newly executed targets plus one shared test support file.
 assert set(git(repo,'diff','--name-only','--diff-filter=A',BASE,product,'--',*NATIVE_ROOTS).decode().splitlines())=={f'crates/{pkg}/{test}' for pkg,test in NEW_GROUPS}|{'crates/tria-geometry/tests/r72_outline_support/mod.rs'}
 return {'product':product,'product_tree':git(repo,'rev-parse',product+'^{tree}').decode().strip(),'test_only':TEST,'test_only_tree':TEST_TREE,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'prior_native_inventory_entries':521,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA,'current_native_inventory_entries':len(native.splitlines()),'current_native_inventory_sha256':H(native)}
def source_pin(repo,expected_helper,pins):
 identity=bind(repo,pins['product']);assert identity==pins
 product=identity['product']
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}').decode().splitlines()==[expected_helper,product,identity['product_tree'],TEST,TEST_TREE,BASE,BASE_TREE]
 assert parents(repo,'HEAD')==[product]
 assert not git(repo,'status','--porcelain','--untracked-files=no')
 # No helper may add, remove, or change any native source or lock byte.
 assert git(repo,'ls-tree','-r','HEAD','--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r72-','scripts/r72-','scripts/verify-r72-'))) for x in diff),diff
 # AGENTS.md is a root doctest source even though it is outside NATIVE_ROOTS.
 assert git(repo,'show','HEAD:AGENTS.md')==git(repo,'show',product+':AGENTS.md')
 return dict(identity,actual_helper=expected_helper,actual_helper_tree=git(repo,'rev-parse','HEAD^{tree}').decode().strip(),helper_only_delta=diff)
def map_doc(n,repo,product,maps,shifts):
 m=re.fullmatch(r'(.+?[.]rs)( - .*?[(]line )([0-9]+)([)].*)',n)
 if not m:return n
 path=m[1];line=int(m[3])
 if path=='crates/tria/src/lib.rs' and ' - AgentsGuide (line ' in n:
  # rustdoc reports line offsets into an included AGENTS.md (far beyond
  # lib.rs's physical lines). Both the include and the source anchor are
  # exact from prior actual accepted source; no generic unmapped exception.
  assert line in (235,296)
  old=git(repo,'show',BASE+':'+path).decode().splitlines();new=git(repo,'show',product+':'+path).decode().splitlines()
  anchor=['#[doc = include_str!("../../../AGENTS.md")]','struct AgentsGuide;']
  for token in anchor:assert old.count(token)==new.count(token)==1 and old.index(token)==new.index(token)
  old_doc=git(repo,'show',BASE+':AGENTS.md');new_doc=git(repo,'show',product+':AGENTS.md')
  assert old_doc==new_doc and H(old_doc)=='80f180ed5819bf3381266069a235de75da287f1b11c939e8c7dc65a004aae1af'
  return n
 if path not in maps:
  old=git(repo,'show',BASE+':'+path).decode().splitlines();new=git(repo,'show',product+':'+path).decode().splitlines()
  maps[path]={j+k+1:i+k+1 for i,j,count in difflib.SequenceMatcher(a=old,b=new,autojunk=False).get_matching_blocks() for k in range(count)}
 assert line in maps[path],('unverified prior doc source anchor',n)
 previous=maps[path][line]
 if previous!=line:shifts.append({'source':path,'current_line':line,'prior_line':previous})
 return m[1]+m[2]+str(previous)+m[4]
def retained(groups,repo,product):
 out=[];added={};maps={};shifts=[]
 for g in groups:
  key=(g['package'],g['source'])
  if key in NEW_GROUPS:
   assert key not in added and set(map(tuple,g['named']))=={(n,'ok') for n in NEW_GROUPS[key]} and g['passed']==len(NEW_GROUPS[key]) and g['ignored']==0 and g['subgroup']==0
   added[key]=sorted(NEW_GROUPS[key]);continue
  g=dict(g);names=[list(x) for x in g['named']]
  if g['source'].startswith('Doc-tests '):names=[[map_doc(n,repo,product,maps,shifts),status] for n,status in names]
  g['named']=sorted(names);out.append(g)
 assert set(added)==set(NEW_GROUPS)
 assert totals(out)==COUNT_OLD and canonical(out)==PRIOR_CANONICAL,('retained prior canonical',canonical(out),totals(out))
 return {'retained_canonical_sha256':canonical(out),'new_groups':[{'package':p,'source':s,'names':v} for (p,s),v in sorted(added.items())],'verified_doc_anchor_shifts':shifts}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('bind','inputs','joined'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--evidence',type=pathlib.Path);p.add_argument('--helper');p.add_argument('--product');p.add_argument('--pins',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 r=a.repo;e=a.evidence
 if a.phase=='bind':
  assert a.product and not a.helper and not a.pins and e is None
  a.out.write_text(json.dumps(bind(r,a.product),sort_keys=True,indent=2)+'\n');return
 assert e is not None and a.helper and a.pins and not a.product
 identity=source_pin(r,a.helper,json.loads(a.pins.read_bytes()))
 product=identity['product']
 if a.phase=='inputs':
  a.out.write_text(json.dumps(identity,sort_keys=True,indent=2)+'\n');return
 assert json.loads((e/'lineage.json').read_bytes())==identity
 assert (e/'lineage.exit').read_bytes()==b'0\n' and (e/'versions.exit').read_bytes()==b'0\n'
 v=(e/'versions.log').read_text();assert 'rustc 1.101.0 (4fe83d837 2026-12-22)' in v and 'cargo 1.101.0 (6b5fa4792 2026-12-16)' in v and 'rustfmt 1.' in v and 'clippy 0.1.101' in v
 profiles={}
 for profile in ('debug','release'):
  assert (e/f'{profile}.exit').read_bytes()==b'0\n';raw=(e/f'{profile}.log').read_bytes();groups=parse(raw);assert totals(groups)==COUNT_NEW
  per=packages(groups);assert per==PACKAGES,(per,PACKAGES)
  record=retained(groups,r,product)
  profiles[profile]={'passed':COUNT_NEW[0],'failed':COUNT_NEW[1],'ignored':COUNT_NEW[2],'groups':COUNT_NEW[3],'filtered':0,'logBytes':len(raw),'sha256':H(raw),'canonical_full_named_sha256':canonical(groups),'packages':per,**record}
 assert profiles['debug']['canonical_full_named_sha256']==profiles['release']['canonical_full_named_sha256']
 strict={n:{'exit':int((e/f'{n}.exit').read_text()),'bytes':(e/f'{n}.log').stat().st_size,'sha256':H((e/f'{n}.log').read_bytes())} for n in ('fmt','clippy')}
 good=all(row['exit']==0 for row in strict.values())
 result={'classification':'R72_actual_full_workspace_strict_pass' if good else 'R72_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':{**PRIOR,'package_qualified_named_sha256':PRIOR_CANONICAL},'profiles':profiles,'strict':strict,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles; separate GPU/WASM/Studio/game workspaces excluded. Every retained package-qualified named status exact after only new API tests removed and exact unchanged doc comment line mapping. No broad performance claim.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
