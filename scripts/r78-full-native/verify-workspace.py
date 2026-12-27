#!/usr/bin/env python3
"""R78 exact actual workspace guard, immutable admitted R77 and six new groups."""
import argparse,collections,difflib,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='860977d59977eb43b973dde5b2b6e5995aa0b95c';BASE_TREE='fd949c44a2362553485cae86de718d832626a163'
TEST='23be97ba7bf73a95b1c237712fbca968f81b9129';TEST_TREE='3fcac4697ad0be97afe9bbaa6ceca51f7786c8fa'
TEST_V1='a7a4923eb165f427b27b9c55055a26b60f91ec64';TEST_V1_TREE='2afcc2ff2b523959bb059eafebf3351a3fc7ac91'
PRE_FORMAT='e403ee71bb84074e0be9cdc7a53a1937520e26aa';PRE_FORMAT_TREE='174b9c3d692a9625befd116214b84792417cc4e0';NORMALIZED='ca01ede01161b7949b21c2042e667687a916ae67';NORMALIZED_TREE='9a8198cc405fcd0783657d3a115e530511329fdd'
FORMAT_ORIGINAL_SHA='0f814c970a5b71e6fecceb38f535449f69ca2da83c1a3be799873cfa63fa6a2c';FORMAT_ROWS_SHA='94000a1f34f58c0f12cfd10191e163a8be605286d0149dcab9649b89cb706ed1';PRE_NATIVE_SHA='e4075874d33338b64206189b7c53abfcf124a2f1d17971db61924cf4b1fc65dc';CURRENT_NATIVE_SHA='bf39bf389d896e0b15ee2edfce88de090df2be52ac4c7a17a1b50ea847904e8d'
PRIOR_NATIVE_TREE_SHA='aef91cfdf22217716c91c87092b03a6e2498012df46d88a401299e952c91fad2'
TEST_NATIVE_TREE_SHA='861871ed83170bdc20aadafd894f09b349738a8af16c0236e58398aebff6f188'
NATIVE_ROOTS=['Cargo.toml','Cargo.lock']+['crates/'+x for x in ('tria','tria-animation','tria-assets','tria-audio','tria-camera','tria-extras','tria-geometry','tria-lod','tria-math','tria-particles','tria-physics','tria-render','tria-scene','tria-shader','tria-shadows','tria-splats','tria-text')]
PRIOR={'artifact':17954904664,'run':52057971884,'job':160964122182,'bytes':102657,'sha256':'881b68168371955565f63def0a3eb5a6ef37f7d3bad7d0ead8a6ad4427e9b40d','actual_product':'88a99205b50cc00d1e4b1e67aa6510b03574ce84','actual_tree':'e6757a6cc2fa4f46369653482e0a66fbb64c17d2','actual_helper':'bd7ddec12a007d585fa6d7c014f9241ce5d2e298','debug_sha256':'a4a5d146a7de3dfd877c611d7ab9d3e3fc08e4c12ebdef0e067ccbe98f4f3916','release_sha256':'0501cbf6e35e17734a461db8ca69673ea33c0f3b22e84398b8c4d9a362fd110d','receipt_sha256':'102d3b8b431371e46d304a4534748a527029cc348b38d9086447fa3e8daf8e9b','manifest_sha256':'4785f141583cc9f1c4add3b1204fd31c937e2541607f83c12689ad09dde99695','lineage_sha256':'bd8e438e77d7b86bf30956b608d2a090190a3eddc1fd8d7b1f982aa32c0ab816'}
PRIOR_CANONICAL='99383de208d66c57d11e3ab5e2d11209267670a3ce497eeecf86b326c3d8134e'
NEW_GROUPS={
 ('tria-geometry','tests/r78_uv_chart_tangents.rs'):{'r78_prior_ordinary_charts_and_legacy_fallbacks','r78_desired_atlas_positive','r78_desired_atlas_mirrored','r78_desired_atlas_swapped','r78_desired_large_uv_positive','r78_desired_large_uv_mirrored','r78_desired_anisotropic_uv','r78_desired_offset_atlas_mirrored','r78_desired_shared_atlas_quad','r78_desired_mixed_incident_charts'},
 ('tria-render','tests/r78_additive_mesh_legacy.rs'):{'r78_legacy_ordinary_mesh_blending'},
 ('tria-render','tests/r78_additive_mesh_desired.rs'):{'r78_desired_additive_blended_draws_and_atomic_admission'},
 ('tria-render','tests/r78_additive_mesh_api.rs'):set(),
 ('tria','tests/r78_pcd_legacy.rs'):{'r78_pcd_legacy_point_geometry_and_existing_formats'},
 ('tria','tests/r78_pcd_desired.rs'):{'r78_pcd_desired_ordered_ascii_binary_and_native_exchange','r78_pcd_desired_rejects_lossy_malformed_and_bounds'},
}
SUPPORT_FILES={'crates/tria-render/tests/r78_additive_mesh_support/mod.rs','crates/tria/tests/r78_pcd_support/mod.rs'}|{'crates/tria/fixtures/r78-pcd/'+name for name in ('plain-ascii.pcd','plain-binary.pcd','rgb-f-ascii.pcd','rgb-f-binary.pcd','rgb-u-ascii.pcd','rgb-u-binary.pcd')}
PRODUCT_ADDED={'crates/tria-render/src/additive_blend.rs','crates/tria-geometry/src/pcd.rs'}
COUNT_OLD=(1612,0,13,341)
# Expected, not actual, until the complete new profile logs pass.
COUNT_NEW=(1627,0,13,347)
PACKAGES_OLD={'tria':[356,0,1,65],'tria-animation':[50,0,0,17],'tria-assets':[215,0,0,30],'tria-audio':[4,0,0,2],'tria-camera':[42,0,0,9],'tria-extras':[9,0,0,2],'tria-geometry':[198,0,0,38],'tria-lod':[4,0,0,2],'tria-math':[21,0,0,3],'tria-particles':[5,0,0,2],'tria-physics':[301,0,5,64],'tria-render':[339,0,7,89],'tria-scene':[32,0,0,7],'tria-shader':[7,0,0,2],'tria-shadows':[3,0,0,2],'tria-splats':[23,0,0,5],'tria-text':[3,0,0,2]}
PACKAGES=dict(PACKAGES_OLD,**{'tria':[359,0,1,67],'tria-geometry':[208,0,0,39],'tria-render':[341,0,7,92]})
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
 assert all(re.fullmatch('[0-9a-f]{40}',x or '') for x in (PRE_FORMAT,PRE_FORMAT_TREE,NORMALIZED,NORMALIZED_TREE)), 'unbound R78 helper cannot verify runtime'
 assert all(re.fullmatch('[0-9a-f]{64}',x or '') for x in (FORMAT_ORIGINAL_SHA,FORMAT_ROWS_SHA,PRE_NATIVE_SHA,CURRENT_NATIVE_SHA))
 assert product==NORMALIZED and git(repo,'rev-parse',BASE+'^{tree}',TEST_V1+'^{tree}',TEST+'^{tree}',PRE_FORMAT+'^{tree}',product+'^{tree}').decode().splitlines()==[BASE_TREE,TEST_V1_TREE,TEST_TREE,PRE_FORMAT_TREE,NORMALIZED_TREE]
 assert parents(repo,TEST_V1)==parents(repo,TEST)==[BASE] and parents(repo,PRE_FORMAT)==[TEST] and parents(repo,product)==[PRE_FORMAT]
 assert git(repo,'ls-tree','-r',TEST_V1,'--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',TEST,'--',*NATIVE_ROOTS)
 chain=[]
 for c,t,n,sha in [(BASE,BASE_TREE,560,PRIOR_NATIVE_TREE_SHA),(TEST_V1,TEST_V1_TREE,574,TEST_NATIVE_TREE_SHA),(TEST,TEST_TREE,574,TEST_NATIVE_TREE_SHA),(PRE_FORMAT,PRE_FORMAT_TREE,576,PRE_NATIVE_SHA),(product,NORMALIZED_TREE,576,CURRENT_NATIVE_SHA)]:
  b=git(repo,'ls-tree','-r',c,'--',*NATIVE_ROOTS);assert len(b.splitlines())==n and H(b)==sha
  chain.append(dict(commit=c,tree=t,native_inventory_entries=n,native_inventory_sha256=sha))
 additions={f'crates/{pkg}/{test}' for pkg,test in NEW_GROUPS}|SUPPORT_FILES
 assert len(additions)==14 and set(git(repo,'diff','--name-only','--diff-filter=A',BASE,TEST,'--',*NATIVE_ROOTS).decode().splitlines())==additions
 assert not git(repo,'diff','--name-only',TEST_V1,TEST,'--',*NATIVE_ROOTS)
 assert set(git(repo,'diff','--name-only','--diff-filter=A',TEST,PRE_FORMAT,'--',*NATIVE_ROOTS).decode().splitlines())==PRODUCT_ADDED
 assert set(git(repo,'diff','--name-only','--diff-filter=A',BASE,product,'--',*NATIVE_ROOTS).decode().splitlines())==additions|PRODUCT_ADDED
 assert not git(repo,'diff','--name-only','--diff-filter=ADR',PRE_FORMAT,product,'--',*NATIVE_ROOTS)
 if subprocess.run(['git','-C',str(repo),'cat-file','-e',PRIOR['actual_product']+'^{commit}'],capture_output=True).returncode==0:
  assert git(repo,'ls-tree','-r',PRIOR['actual_product'],'--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',BASE,'--',*NATIVE_ROOTS)
 return {'product':product,'product_tree':NORMALIZED_TREE,'preformat_product':PRE_FORMAT,'preformat_tree':PRE_FORMAT_TREE,'actual_formatter_original_sha256':FORMAT_ORIGINAL_SHA,'actual_formatter_rows_sha256':FORMAT_ROWS_SHA,'test_only':TEST,'test_only_tree':TEST_TREE,'test_only_v1':TEST_V1,'test_only_v1_tree':TEST_V1_TREE,'test_v1_v2_native_exact':True,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'source_chain':chain,'prior_native_inventory_entries':560,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA,'test_native_inventory_entries':574,'test_native_inventory_sha256':TEST_NATIVE_TREE_SHA,'current_native_inventory_entries':576,'current_native_inventory_sha256':CURRENT_NATIVE_SHA}
def source_pin(repo,expected_helper,pins):
 identity=bind(repo,pins['product']);assert identity==pins;product=identity['product']
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}','HEAD~4','HEAD~4^{tree}').decode().splitlines()==[expected_helper,product,NORMALIZED_TREE,PRE_FORMAT,PRE_FORMAT_TREE,TEST,TEST_TREE,BASE,BASE_TREE]
 assert parents(repo,'HEAD')==[product] and not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r78-','scripts/r78-','scripts/verify-r78-'))) for x in diff),diff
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
 assert r['classification']=='R77_actual_full_workspace_strict_pass' and r['strict_all_actual_pass'] is True
 assert lineage['product']==PRIOR['actual_product'] and lineage['product_tree']==PRIOR['actual_tree'] and lineage['actual_helper']==PRIOR['actual_helper']
 assert lineage['current_native_inventory_entries']==560 and lineage['current_native_inventory_sha256']==PRIOR_NATIVE_TREE_SHA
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
  assert old_anchor==128 and old.index(anchor[1])==old.index(anchor[0])+1 and new.index(anchor[1])==new.index(anchor[0])+1
  previous=line-(new_anchor-old_anchor)
  assert previous in (237,298),('included AGENTS doctest anchor',line,previous)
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
 result={'classification':'R78_actual_full_workspace_strict_pass' if good else 'R78_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':history,'profiles':profiles,'strict':strict,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles; separate GPU/WASM/Studio/game workspaces excluded. Every retained package-qualified named status exact to immutable R77 downloaded actual logs after precisely six new groups (fifteen tests and one zero-test compile-only target) removed and exact unchanged doc source line mapping. No broad performance claim.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
