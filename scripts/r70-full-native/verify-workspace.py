#!/usr/bin/env python3
"""R70 exact root workspace actual guard: retain all R69 names and 12 new scene/PLY/facade tests."""
import argparse,collections,difflib,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='042bf7c56f2f27e3ab9621a4dc979e3dc6dccc7f'
BASE_TREE='086418123a95bc12842c2067e6c64dfe74f598d8'
PRODUCT='f184a1015109a2084a1bac33cc34e37d2efdce84'
PRODUCT_TREE='9cb4c6dbaabda2939f5c74d997570e00cfc91e73'
PRIOR_NATIVE_TREE_SHA='35b8c01ec621c6fb156ece8e79e8f7111aee6afb4394fd3b76893e4711e557ad'
NATIVE_ROOTS=['Cargo.toml','Cargo.lock']+['crates/'+x for x in ('tria','tria-animation','tria-assets','tria-audio','tria-camera','tria-extras','tria-geometry','tria-lod','tria-math','tria-particles','tria-physics','tria-render','tria-scene','tria-shader','tria-shadows','tria-splats','tria-text')]
PRIOR={'artifact':17915709765,'run':51957526193,'bytes':233602,'sha256':'c1776c3c5a6f51bbfcca76be57acf9ff404080e784ee8eb5b739b224edcc8723','actual_product':'41dfe0842c1d3c91715a3e259ae5cb032506e0b1','actual_tree':'c42efac77537849a1b7aa4ad964341bad074a5f3','debug_sha256':'486916a2bdc853fe59ff1df7b94c8fc6b6639940896b1191350a6f52880e170d','release_sha256':'ba9d0e6e044b0d10f159dead0014059cac8b5a029d5b432cd95350b2e354fc53'}
PRIOR_CANONICAL='f4790317e95b2f28b747dc2b97572eafaf93fae1b27ad3ec6245ed1fcc0bb73d'
NEW_GROUPS={
 ('tria-scene','tests/r70_scene_authored_metadata.rs'):{'r70_legacy_prune_healthy_retired_and_foreign','r70_legacy_snapshot_healthy_edit_add_remove','r70_prune_retains_every_live_authored_node_when_world_invalid','r70_snapshot_captures_authored_locals_despite_invalid_world'},
 ('tria-geometry','tests/r70_ply_edges.rs'):{'r70_prior_plain_points_unknown_edges_and_zero_count','r70_prior_mixed_face_edge_strips_and_writers','r70_prior_truncated_binary_remains_exact_error','r70_desired_explicit_edge_occurrences_all_encodings','r70_desired_explicit_edge_typed_domains_and_schema','r70_desired_explicit_edge_aggregate_preflight'},
 ('tria','tests/r70_ply_edges.rs'):{'r70_prior_manual_line_and_point_cpu_glb','r70_desired_edge_cpu_and_ordinary_glb_match_manual'}
}
COUNT_OLD=(1525,0,13,305)
COUNT_NEW=(1537,0,13,308)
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
 assert git(repo,'rev-parse','HEAD~2','HEAD~2^{tree}','HEAD~3').decode().splitlines()==['83f50fac3d87320e7d33f4b38a6668b9a54afab0','e040e9f7cfc4d60a2d04212b218f2bb2054ac347',BASE]
 assert not git(repo,'status','--porcelain','--untracked-files=no')
 # Every tracked product path remains exact in the helper. Only temporary
 # workflows and helper scripts are allowed on top of the product.
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r70-','scripts/r70-')) or x.split('\t')[1]=='crates/tria-wgpu/tests/r70_baked_residency_same_frame.rs') for x in diff),diff
 # The accepted squash main and actual previous V3 product native source
 # inventory were byte-identical in the independent original audit.
 old_native=git(repo,'ls-tree','-r',BASE,'--',*NATIVE_ROOTS)
 assert len(old_native.splitlines())==513 and H(old_native)==PRIOR_NATIVE_TREE_SHA
 if subprocess.run(['git','-C',str(repo),'cat-file','-e',PRIOR['actual_product']+'^{commit}'],capture_output=True).returncode==0:
  assert git(repo,'ls-tree','-r',PRIOR['actual_product'],'--',*NATIVE_ROOTS)==old_native
 return {'actual_helper':expected_helper,'actual_helper_tree':git(repo,'rev-parse','HEAD^{tree}').decode().strip(),'product':product,'product_tree':PRODUCT_TREE,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'helper_only_delta':diff,'prior_native_inventory_entries':513,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA}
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
  per=packages(groups);assert per['tria-physics']==[286,0,5,59] and per['tria-render']==[330,0,7,78] and per['tria-scene']==[32,0,0,7] and per['tria-geometry']==[160,0,0,24] and per['tria']==[354,0,1,64]
  record=retained(groups,r,a.product)
  profiles[profile]={'passed':COUNT_NEW[0],'failed':COUNT_NEW[1],'ignored':COUNT_NEW[2],'groups':COUNT_NEW[3],'filtered':0,'logBytes':len(raw),'sha256':H(raw),'canonical_full_named_sha256':canonical(groups),'packages':per,**record}
 assert profiles['debug']['canonical_full_named_sha256']==profiles['release']['canonical_full_named_sha256']
 strict={n:{'exit':int((e/f'{n}.exit').read_text()),'bytes':(e/f'{n}.log').stat().st_size,'sha256':H((e/f'{n}.log').read_bytes())} for n in ('fmt','clippy')}
 good=all(row['exit']==0 for row in strict.values())
 result={'classification':'R70_actual_full_workspace_strict_pass' if good else 'R70_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':{**PRIOR,'package_qualified_named_sha256':PRIOR_CANONICAL},'profiles':profiles,'strict':strict,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles; separate GPU/WASM/Studio/game workspaces excluded. Every retained package-qualified named status exact after only new API tests removed and exact unchanged doc comment line mapping. No broad performance claim.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
