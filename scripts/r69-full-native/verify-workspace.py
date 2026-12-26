#!/usr/bin/env python3
"""R69 exact root workspace actual guard: retain every R68 named status + nine additions."""
import argparse,collections,difflib,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='2e1ed9d94cb332fd13cd716834d83d666f5c91c7'
BASE_TREE='ddafa1d9310260f87e5eea7fc68a7759bba71a6e'
PRODUCT='41dfe0842c1d3c91715a3e259ae5cb032506e0b1'
PRODUCT_TREE='c42efac77537849a1b7aa4ad964341bad074a5f3'
PRIOR_NATIVE_TREE_SHA='9f54951f2a1dd5b4cbe574aa4ee7ee1129cd7f5d01f201838b9347339584d9ea'
NATIVE_ROOTS=['Cargo.toml','Cargo.lock']+['crates/'+x for x in ('tria','tria-animation','tria-assets','tria-audio','tria-camera','tria-extras','tria-geometry','tria-lod','tria-math','tria-particles','tria-physics','tria-render','tria-scene','tria-shader','tria-shadows','tria-splats','tria-text')]
PRIOR={'artifact':17911236231,'run':51944096343,'bytes':87861,'sha256':'7a6739669b19c5b731eb75a6b9cffa607b1fd1e7ff09f3c9b41e1b00813a7b64','actual_product':'4c54263a9705bcf60e897881162e5fdd80475183','actual_tree':'f0e9cacd9f126ae9a4d2767af2beaa27f6627abd','debug_sha256':'0ee0a8e8ae0a61c0be6d650f20e9bb549806883bfead6b7a6975a8ac735f59d2','release_sha256':'17843e73dfee7c55ae033ae07496e7bad4c0c2a14ef06ee3c341c9da65e4be40'}
PRIOR_CANONICAL='4b7cfc3477cbca2f4a50c50b206b443a47db140b9ca07daa5208549a1fc25131'
NEW_GROUPS={
 ('tria-physics','tests/r69_mesh_surface_legacy.rs'):{'r69_legacy_mesh_ray_and_primitive_scope'},
 ('tria-physics','tests/r69_mesh_surface_desired.rs'):{'r69_mesh_surface_closed_face_edge_corner_and_cutoff','r69_mesh_surface_current_pose_and_shell_not_solid','r69_mesh_surface_filter_roles_and_invalid_current_state'},
 ('tria-physics','tests/r69_mesh_surface_scaled_pose.rs'):{'r69_mesh_surface_scaled_pose_equivalence'},
 ('tria-render','tests/r69_opacity_mask_legacy.rs'):{'r69_legacy_base_alpha_full_images'},
 ('tria-render','tests/r69_opacity_mask_desired.rs'):{'r69_opacity_mask_admission_is_atomic','r69_opacity_masks_full_images_and_empty_binding'}}
PRIVATE='frame::tests::r69_opacity_green_constant_and_varying_level_zero'
COUNT_OLD=(1516,0,13,300)
COUNT_NEW=(1525,0,13,305)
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
def source_pin(repo,expected_helper,product):
 assert product==PRODUCT
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}',BASE+'^{tree}').decode().splitlines()==[expected_helper,product,PRODUCT_TREE,BASE_TREE]
 assert not git(repo,'status','--porcelain','--untracked-files=no')
 # Every tracked product path remains exact in the helper. Only temporary
 # workflows and helper scripts are allowed on top of the product.
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r69-','scripts/r69-'))) for x in diff),diff
 # The accepted squash main and actual previous V3 product native source
 # inventory were byte-identical in the independent original audit.
 old_native=git(repo,'ls-tree','-r',BASE,'--',*NATIVE_ROOTS)
 assert len(old_native.splitlines())==505 and H(old_native)==PRIOR_NATIVE_TREE_SHA
 assert git(repo,'show',BASE+':AGENTS.md')==git(repo,'show',product+':AGENTS.md') and H(git(repo,'show',BASE+':AGENTS.md'))=='80f180ed5819bf3381266069a235de75da287f1b11c939e8c7dc65a004aae1af'
 if subprocess.run(['git','-C',str(repo),'cat-file','-e',PRIOR['actual_product']+'^{commit}'],capture_output=True).returncode==0:
  assert git(repo,'ls-tree','-r',PRIOR['actual_product'],'--',*NATIVE_ROOTS)==old_native
 return {'actual_helper':expected_helper,'actual_helper_tree':git(repo,'rev-parse','HEAD^{tree}').decode().strip(),'product':product,'product_tree':PRODUCT_TREE,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'helper_only_delta':diff,'prior_native_inventory_entries':505,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA}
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
 out=[];added={};private=0;maps={};shifts=[]
 for g in groups:
  key=(g['package'],g['source'])
  if key in NEW_GROUPS:
   assert key not in added and set(map(tuple,g['named']))=={(n,'ok') for n in NEW_GROUPS[key]} and g['passed']==len(NEW_GROUPS[key]) and g['ignored']==0 and g['subgroup']==0
   added[key]=sorted(NEW_GROUPS[key]);continue
  g=dict(g);names=[list(x) for x in g['named']]
  if key==('tria-render','unittests src/lib.rs'):
   assert names.count([PRIVATE,'ok'])==1;names.remove([PRIVATE,'ok']);g['passed']-=1;private+=1
  if g['source'].startswith('Doc-tests '):names=[[map_doc(n,repo,product,maps,shifts),status] for n,status in names]
  g['named']=sorted(names);out.append(g)
 assert set(added)==set(NEW_GROUPS) and private==1
 assert totals(out)==COUNT_OLD and canonical(out)==PRIOR_CANONICAL,('retained prior canonical',canonical(out),totals(out))
 return {'retained_canonical_sha256':canonical(out),'new_groups':[{'package':p,'source':s,'names':v} for (p,s),v in sorted(added.items())],'new_private_unit':PRIVATE,'verified_doc_anchor_shifts':shifts}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('inputs','joined'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--evidence',type=pathlib.Path,required=True);p.add_argument('--helper',required=True);p.add_argument('--product',required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 r=a.repo;e=a.evidence;identity=source_pin(r,a.helper,a.product)
 if a.phase=='inputs':
  a.out.write_text(json.dumps(identity,sort_keys=True,indent=2)+'\n');return
 assert json.loads((e/'lineage.json').read_bytes())==identity
 assert (e/'lineage.exit').read_bytes()==b'0\n' and (e/'versions.exit').read_bytes()==b'0\n'
 v=(e/'versions.log').read_text();assert 'rustc 1.101.0 (4fe83d837 2026-12-22)' in v and 'cargo 1.101.0 (6b5fa4792 2026-12-16)' in v and 'rustfmt 1.' in v and 'clippy 0.1.101' in v
 profiles={}
 for profile in ('debug','release'):
  assert (e/f'{profile}.exit').read_bytes()==b'0\n';raw=(e/f'{profile}.log').read_bytes();groups=parse(raw);assert totals(groups)==COUNT_NEW
  per=packages(groups);assert per['tria-physics']==[286,0,5,59] and per['tria-render']==[330,0,7,78]
  record=retained(groups,r,a.product)
  profiles[profile]={'passed':COUNT_NEW[0],'failed':COUNT_NEW[1],'ignored':COUNT_NEW[2],'groups':COUNT_NEW[3],'filtered':0,'logBytes':len(raw),'sha256':H(raw),'canonical_full_named_sha256':canonical(groups),'packages':per,**record}
 assert profiles['debug']['canonical_full_named_sha256']==profiles['release']['canonical_full_named_sha256']
 strict={n:{'exit':int((e/f'{n}.exit').read_text()),'bytes':(e/f'{n}.log').stat().st_size,'sha256':H((e/f'{n}.log').read_bytes())} for n in ('fmt','clippy')}
 good=all(row['exit']==0 for row in strict.values())
 result={'classification':'R69_actual_full_workspace_strict_pass' if good else 'R69_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':{**PRIOR,'package_qualified_named_sha256':PRIOR_CANONICAL},'profiles':profiles,'strict':strict,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles; separate GPU/WASM/Studio/game workspaces excluded. Every retained package-qualified named status exact after only new API tests removed and exact unchanged doc comment line mapping. No broad performance claim.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
