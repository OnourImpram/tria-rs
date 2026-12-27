#!/usr/bin/env python3
"""R77 exact actual workspace guard, immutable admitted R76 and four new groups."""
import argparse,collections,difflib,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='e49421299acf045a49c0c4cb439e5ef04e20bbf7';BASE_TREE='6c0ead82cf1b24d18a8de014d54bfc0d5c090bf6'
TEST='2e391e6c66dba52570a9d27afa7ab7ee95acef8a';TEST_TREE='b22202b6c3970cd533a9db6e6d639b03d819b934'
PRE_FORMAT='c38553d4f697e18642d35cbaf18cdf0d7092df4f';PRE_FORMAT_TREE='15ddcadb9aaccaf1bfeaabe2f6616b7883bc52fc';NORMALIZED='564c46d8a54854101d5ba71871e5a97ff385d162';NORMALIZED_TREE='7946872c87bc23b49f4fd1ddeb8403facb224c57'
FORMAT_ORIGINAL_SHA='d3b458e1a0f0c1ad663fdb8c53947f8f8aed75c80099f57cc3b4110b62374a40';FORMAT_ROWS_SHA='b98046fba21e1cbfef3ee6296b173819f51170d28758cd53d7bc349d969a0a7a';PRE_NATIVE_SHA='760684c0b0a396325ec673c6d92215660356ef975103b262fa78d15706b87a1c';CURRENT_NATIVE_SHA='649f4e922689a79aea202c48357887f551d82be46090fdf13144b03893900dfa'
PRIOR_NATIVE_TREE_SHA='9508320db6b87e456dd67003a729ca3c91e186d60b9232c457b1734539fceb4e'
TEST_NATIVE_TREE_SHA='a1ed50d67e3c0531b5e9d317fe7fcf3ed24118a76166ca998df4b03f4b919b74'
NATIVE_ROOTS=['Cargo.toml','Cargo.lock']+['crates/'+x for x in ('tria','tria-animation','tria-assets','tria-audio','tria-camera','tria-extras','tria-geometry','tria-lod','tria-math','tria-particles','tria-physics','tria-render','tria-scene','tria-shader','tria-shadows','tria-splats','tria-text')]
PRIOR={'artifact':17947749148,'run':52041055000,'job':160909623373,'bytes':101361,'sha256':'5e322927f3bef31070c1b85169dd9440dc61462515b8dc5ab929b1bcef82eed2','actual_product':'a5deffb5e4ad1ce30b02f61d3c11fc280b8462b8','actual_tree':'70779d7cb054744ccf9e22df76123a0d575a5d99','actual_helper':'2e95ef2c14f6b95cb724fc4a3779209f6c667898','debug_sha256':'0aa275551130b47ed59d228ac9bb78fcd6b7ae15fabaaa0506089b0943b475a1','release_sha256':'3dbe96fba216c73f26580f955f26fd2fb051f2d68b0ad8151aa43fc803019f7a','receipt_sha256':'d692a8ef542612bf49f8f8dffc980749df3b944b88dd1120d222f57b9a465ef6','manifest_sha256':'333eaa5e966b8462f6aba1c21e854ef2edb496f10f1d53a3912e35cc0cc6eec8','lineage_sha256':'06e9a1390556e44ba72b1edf939a77d498fab990c216fdc77b02503dcc4b9a46'}
PRIOR_CANONICAL='6a498357f21c4b6e54f0eefc77da033d7fc9cf2d1b088f6501836bdd1bf6baa9'
NEW_GROUPS={
 ('tria-geometry','tests/r77_reflected_affine_bake.rs'):{'r77_healthy_ordinary_and_positive_extreme_bakes','r77_tiny_uniform_reflection_preserves_outward_orientation','r77_anisotropic_reflection_preserves_outward_orientation','r77_dense_reflection_preserves_outward_orientation'},
 ('tria-render','tests/r77_depth_only_legacy.rs'):{'r77_legacy_ordinary_depth_and_order'},
 ('tria-render','tests/r77_depth_only_desired.rs'):{'r77_desired_depth_only_draw_color_preservation_and_atomic_admission'},
 ('tria-render','tests/r77_depth_only_api.rs'):set(),
}
SUPPORT_FILES={'crates/tria-render/tests/r77_depth_only_support/mod.rs'}
PRODUCT_ADDED={'crates/tria-render/src/depth_only.rs'}
COUNT_OLD=(1606,0,13,337);COUNT_NEW=(1612,0,13,341)
PACKAGES_OLD={'tria':[356,0,1,65],'tria-animation':[50,0,0,17],'tria-assets':[215,0,0,30],'tria-audio':[4,0,0,2],'tria-camera':[42,0,0,9],'tria-extras':[9,0,0,2],'tria-geometry':[194,0,0,37],'tria-lod':[4,0,0,2],'tria-math':[21,0,0,3],'tria-particles':[5,0,0,2],'tria-physics':[301,0,5,64],'tria-render':[337,0,7,86],'tria-scene':[32,0,0,7],'tria-shader':[7,0,0,2],'tria-shadows':[3,0,0,2],'tria-splats':[23,0,0,5],'tria-text':[3,0,0,2]}
PACKAGES=dict(PACKAGES_OLD,**{'tria-geometry':[198,0,0,38],'tria-render':[339,0,7,89]})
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
REPAIR='88a99205b50cc00d1e4b1e67aa6510b03574ce84';REPAIR_TREE='e6757a6cc2fa4f46369653482e0a66fbb64c17d2';REPAIR_CLOSURE='aef91cfdf22217716c91c87092b03a6e2498012df46d88a401299e952c91fad2'
REPAIR_FORMATS_SHA='383a5e7039ca6039736c76710191faeada33f517934ece1e21f0c336034178d1';V1_FORMATS_SHA='666237c45212fd2ecd42445bb1381619bb534dd913fd4cf88e83bebcb2b096ca'
V1_FAILED_HELPER='e8d25eb75f211ea5cb17281c6a6a36077e9e87f1';V1_FAILED_HELPER_TREE='a9c103e3e0d48271aadf8cfdda11144289618a16'
V1_FAILED_AFFINE={'bytes':25536,'sha256':'126ec1f388f55ffe0ed5727cd59d19477997ea1b7529bcb258e831fc5179ffda'}
V1_FAILED_FULL={'bytes':8365,'sha256':'77b6260f2c84c578f5e87a07811b88d645e7f977fc9e0c82cb8596a9c5322ba5'}
REPAIR_PATH='crates/tria-geometry/src/formats.rs'
def verify_repair(repo,normalized):
 assert all(re.fullmatch('[0-9a-f]{40}',x or '') for x in (REPAIR,REPAIR_TREE)) and re.fullmatch('[0-9a-f]{64}',REPAIR_CLOSURE or ''),'unbound R77 V2 repair'
 assert git(repo,'rev-parse',REPAIR+'^{tree}').decode().strip()==REPAIR_TREE and parents(repo,REPAIR)==[normalized]
 assert git(repo,'diff','--name-status',normalized,REPAIR).decode().splitlines()==['M\t'+REPAIR_PATH]
 before=git(repo,'show',normalized+':'+REPAIR_PATH);after=git(repo,'show',REPAIR+':'+REPAIR_PATH)
 call=b'let mut out = ply_header(mesh, faces).into_bytes();';decl=b'fn ply_header(mesh: &MeshData, faces: &[[u32; 3]]) -> String {'
 assert before.count(call)==2 and before.count(decl)==1 and H(before)==V1_FORMATS_SHA and H(after)==REPAIR_FORMATS_SHA
 assert before.replace(call,call.replace(b'ply_header',b'ply_export_header')).replace(decl,decl.replace(b'ply_header',b'ply_export_header'))==after
 return dict(repair=REPAIR,repair_tree=REPAIR_TREE,repair_parent=normalized,repair_path=REPAIR_PATH,repair_before_sha256=H(before),repair_after_sha256=H(after),repair_literal_writer_identifier_sites=3,v1_failure_preserved=dict(helper=V1_FAILED_HELPER,helper_tree=V1_FAILED_HELPER_TREE,affine=V1_FAILED_AFFINE,full=V1_FAILED_FULL,root_error='E0428 duplicate ply_header before native runtime'))

def normalized_binding(repo,product):
 assert all(re.fullmatch('[0-9a-f]{40}',x or '') for x in (PRE_FORMAT,PRE_FORMAT_TREE,NORMALIZED,NORMALIZED_TREE)), 'unbound R77 helper cannot verify runtime'
 assert all(re.fullmatch('[0-9a-f]{64}',x or '') for x in (FORMAT_ORIGINAL_SHA,FORMAT_ROWS_SHA,PRE_NATIVE_SHA,CURRENT_NATIVE_SHA))
 assert product==NORMALIZED and git(repo,'rev-parse',BASE+'^{tree}',TEST+'^{tree}',PRE_FORMAT+'^{tree}',product+'^{tree}').decode().splitlines()==[BASE_TREE,TEST_TREE,PRE_FORMAT_TREE,NORMALIZED_TREE]
 assert parents(repo,TEST)==[BASE] and parents(repo,PRE_FORMAT)==[TEST] and parents(repo,product)==[PRE_FORMAT]
 chain=[]
 for c,t,n,sha in [(BASE,BASE_TREE,554,PRIOR_NATIVE_TREE_SHA),(TEST,TEST_TREE,559,TEST_NATIVE_TREE_SHA),(PRE_FORMAT,PRE_FORMAT_TREE,560,PRE_NATIVE_SHA),(product,NORMALIZED_TREE,560,CURRENT_NATIVE_SHA)]:
  b=git(repo,'ls-tree','-r',c,'--',*NATIVE_ROOTS);assert len(b.splitlines())==n and H(b)==sha
  chain.append(dict(commit=c,tree=t,native_inventory_entries=n,native_inventory_sha256=sha))
 additions={f'crates/{pkg}/{test}' for pkg,test in NEW_GROUPS}|SUPPORT_FILES
 assert set(git(repo,'diff','--name-only','--diff-filter=A',BASE,TEST,'--',*NATIVE_ROOTS).decode().splitlines())==additions
 assert set(git(repo,'diff','--name-only','--diff-filter=A',TEST,PRE_FORMAT,'--',*NATIVE_ROOTS).decode().splitlines())==PRODUCT_ADDED
 assert set(git(repo,'diff','--name-only','--diff-filter=A',BASE,product,'--',*NATIVE_ROOTS).decode().splitlines())==additions|PRODUCT_ADDED
 assert not git(repo,'diff','--name-only','--diff-filter=ADR',PRE_FORMAT,product,'--',*NATIVE_ROOTS)
 if subprocess.run(['git','-C',str(repo),'cat-file','-e',PRIOR['actual_product']+'^{commit}'],capture_output=True).returncode==0:
  assert git(repo,'ls-tree','-r',PRIOR['actual_product'],'--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',BASE,'--',*NATIVE_ROOTS)
 return {'product':product,'product_tree':NORMALIZED_TREE,'preformat_product':PRE_FORMAT,'preformat_tree':PRE_FORMAT_TREE,'actual_formatter_original_sha256':FORMAT_ORIGINAL_SHA,'actual_formatter_rows_sha256':FORMAT_ROWS_SHA,'test_only':TEST,'test_only_tree':TEST_TREE,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'source_chain':chain,'prior_native_inventory_entries':554,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA,'test_native_inventory_entries':559,'test_native_inventory_sha256':TEST_NATIVE_TREE_SHA,'current_native_inventory_entries':560,'current_native_inventory_sha256':CURRENT_NATIVE_SHA}
def bind(repo,product):
 assert product==REPAIR
 a=normalized_binding(repo,NORMALIZED);repair=verify_repair(repo,NORMALIZED)
 current=git(repo,'ls-tree','-r',REPAIR,'--',*NATIVE_ROOTS);assert len(current.splitlines())==560 and H(current)==REPAIR_CLOSURE
 a['source_chain'].append(dict(commit=REPAIR,tree=REPAIR_TREE,native_inventory_entries=560,native_inventory_sha256=REPAIR_CLOSURE));a.update(product=REPAIR,product_tree=REPAIR_TREE,current_native_inventory_sha256=REPAIR_CLOSURE,normalized_v1=NORMALIZED,normalized_v1_tree=NORMALIZED_TREE,normalized_v1_native_inventory_sha256=CURRENT_NATIVE_SHA,**repair)
 return a
def source_pin(repo,expected_helper,pins):
 identity=bind(repo,pins['product']);assert identity==pins;product=identity['product']
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}','HEAD~4','HEAD~4^{tree}','HEAD~5','HEAD~5^{tree}').decode().splitlines()==[expected_helper,product,REPAIR_TREE,NORMALIZED,NORMALIZED_TREE,PRE_FORMAT,PRE_FORMAT_TREE,TEST,TEST_TREE,BASE,BASE_TREE]
 assert parents(repo,'HEAD')==[product] and not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r77-','scripts/r77-','scripts/verify-r77-'))) for x in diff),diff
 assert git(repo,'show','HEAD:AGENTS.md')==git(repo,'show',product+':AGENTS.md')
 return dict(identity,actual_helper=expected_helper,actual_helper_tree=git(repo,'rev-parse','HEAD^{tree}').decode().strip(),helper_only_delta=diff)
def historical(root):
 b=(root/'manifest.json').read_bytes();assert H(b)==PRIOR['manifest_sha256'];m=json.loads(b)
 actual={p.name:dict(bytes=p.stat().st_size,sha256=H(p.read_bytes())) for p in root.iterdir() if p.is_file() and p.name!='manifest.json'}
 assert all(p.is_file() for p in root.iterdir()) and actual==m and len(m)==16
 for n in ('clippy','debug','fmt','guard','lineage','release','versions'):assert (root/(n+'.exit')).read_bytes()==b'0\n'
 for n in ('fmt','guard','lineage'):assert (root/(n+'.log')).read_bytes()==b''
 assert H((root/'receipt.json').read_bytes())==PRIOR['receipt_sha256'] and H((root/'lineage.json').read_bytes())==PRIOR['lineage_sha256']
 r=json.loads((root/'receipt.json').read_bytes());lineage=json.loads((root/'lineage.json').read_bytes());assert r['source']==lineage
 assert r['classification']=='R76_actual_full_workspace_strict_pass' and r['strict_all_actual_pass'] is True
 assert lineage['product']==PRIOR['actual_product'] and lineage['product_tree']==PRIOR['actual_tree'] and lineage['actual_helper']==PRIOR['actual_helper']
 assert lineage['current_native_inventory_entries']==554 and lineage['current_native_inventory_sha256']==PRIOR_NATIVE_TREE_SHA
 prior={}
 for profile in ('debug','release'):
  raw=(root/(profile+'.log')).read_bytes();groups=parse(raw);assert H(raw)==PRIOR[profile+'_sha256'] and totals(groups)==COUNT_OLD and packages(groups)==PACKAGES_OLD and canonical(groups)==PRIOR_CANONICAL
  row=r['profiles'][profile];assert (row['passed'],row['failed'],row['ignored'],row['groups'])==COUNT_OLD and row['canonical_full_named_sha256']==PRIOR_CANONICAL and row['sha256']==H(raw) and row['packages']==PACKAGES_OLD
  prior[profile]=groups
 assert sorted(prior['debug'],key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(prior['release'],key=lambda g:(g['package'],g['source'],g['subgroup']))
 return prior,dict(PRIOR,package_qualified_named_sha256=PRIOR_CANONICAL,downloaded_members_exact=True,manifest_files=16,prior_exits_all_actual_zero=True)
def map_doc(n,repo,product,maps,shifts):
 m=re.fullmatch(r'(.+?[.]rs)( - .*?[(]line )([0-9]+)([)].*)',n)
 if not m:return n
 path=m[1];line=int(m[3])
 if path=='crates/tria/src/lib.rs' and ' - AgentsGuide (line ' in n:
  # rustdoc reports line offsets into an included AGENTS.md (far beyond
  # lib.rs's physical lines). Both the include and the source anchor are
  # exact from prior actual accepted source; no generic unmapped exception.
  old=git(repo,'show',BASE+':'+path).decode().splitlines();new=git(repo,'show',product+':'+path).decode().splitlines()
  anchor=['#[doc = include_str!("../../../AGENTS.md")]','struct AgentsGuide;']
  for token in anchor:assert old.count(token)==new.count(token)==1
  old_anchor=old.index(anchor[0])+1;new_anchor=new.index(anchor[0])+1
  assert old_anchor==127 and old.index(anchor[1])==old.index(anchor[0])+1 and new.index(anchor[1])==new.index(anchor[0])+1
  previous=line-(new_anchor-old_anchor)
  assert previous in (236,297),('included AGENTS doctest anchor',line,previous)
  old_doc=git(repo,'show',BASE+':AGENTS.md');new_doc=git(repo,'show',product+':AGENTS.md')
  assert old_doc==new_doc and H(old_doc)=='80f180ed5819bf3381266069a235de75da287f1b11c939e8c7dc65a004aae1af'
  if previous!=line:shifts.append({'source':path,'current_line':line,'prior_line':previous})
  return m[1]+m[2]+str(previous)+m[4]
 if path not in maps:
  old=git(repo,'show',BASE+':'+path).decode().splitlines();new=git(repo,'show',product+':'+path).decode().splitlines()
  maps[path]={j+k+1:i+k+1 for i,j,count in difflib.SequenceMatcher(a=old,b=new,autojunk=False).get_matching_blocks() for k in range(count)}
 assert line in maps[path],('unverified prior doc source anchor',n)
 previous=maps[path][line]
 if previous!=line:shifts.append({'source':path,'current_line':line,'prior_line':previous})
 return m[1]+m[2]+str(previous)+m[4]
def retained(groups,repo,product,prior):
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
 assert sorted(out,key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(prior,key=lambda g:(g['package'],g['source'],g['subgroup']))
 return {'retained_canonical_sha256':canonical(out),'new_groups':[{'package':p,'source':s,'names':v} for (p,s),v in sorted(added.items())],'verified_doc_anchor_shifts':shifts}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('prior','bind','inputs','joined'),required=True);p.add_argument('--repo',type=pathlib.Path);p.add_argument('--prior',type=pathlib.Path);p.add_argument('--evidence',type=pathlib.Path);p.add_argument('--helper');p.add_argument('--product');p.add_argument('--pins',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 r=a.repo;e=a.evidence
 if a.phase=='bind':
  assert a.repo and a.product and not a.helper and not a.pins and e is None and a.prior is None
  a.out.write_text(json.dumps(bind(r,a.product),sort_keys=True,indent=2)+'\n');return
 assert a.prior
 prior,history=historical(a.prior)
 if a.phase=='prior':
  assert not a.repo and not a.helper and not a.pins and not a.product and e is None
  a.out.write_text(json.dumps(history,sort_keys=True,indent=2)+'\n');return
 assert a.repo and e is not None and a.helper and a.pins and not a.product
 identity=source_pin(r,a.helper,json.loads(a.pins.read_bytes()));product=identity['product']
 if a.phase=='inputs':
  a.out.write_text(json.dumps(identity,sort_keys=True,indent=2)+'\n');return
 assert json.loads((e/'lineage.json').read_bytes())==identity
 assert (e/'lineage.exit').read_bytes()==b'0\n' and (e/'versions.exit').read_bytes()==b'0\n'
 v=(e/'versions.log').read_text();assert 'rustc 1.101.0 (4fe83d837 2026-12-22)' in v and 'cargo 1.101.0 (6b5fa4792 2026-12-16)' in v and 'rustfmt 1.' in v and 'clippy 0.1.101' in v
 profiles={}
 for profile in ('debug','release'):
  assert (e/f'{profile}.exit').read_bytes()==b'0\n';raw=(e/f'{profile}.log').read_bytes();groups=parse(raw);assert totals(groups)==COUNT_NEW
  per=packages(groups);assert per==PACKAGES,(per,PACKAGES)
  record=retained(groups,r,product,prior[profile])
  profiles[profile]={'passed':COUNT_NEW[0],'failed':COUNT_NEW[1],'ignored':COUNT_NEW[2],'groups':COUNT_NEW[3],'filtered':0,'logBytes':len(raw),'sha256':H(raw),'canonical_full_named_sha256':canonical(groups),'packages':per,**record}
 assert profiles['debug']['canonical_full_named_sha256']==profiles['release']['canonical_full_named_sha256']
 strict={n:{'exit':int((e/f'{n}.exit').read_text()),'bytes':(e/f'{n}.log').stat().st_size,'sha256':H((e/f'{n}.log').read_bytes())} for n in ('fmt','clippy')};good=all(row['exit']==0 for row in strict.values())
 result={'classification':'R77_actual_full_workspace_strict_pass' if good else 'R77_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':history,'profiles':profiles,'strict':strict,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles; separate GPU/WASM/Studio/game workspaces excluded. Every retained package-qualified named status exact to immutable R76 downloaded actual logs after precisely four new groups (six tests and one zero-test compile-only target) removed and exact unchanged doc source line mapping. No broad performance claim.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
