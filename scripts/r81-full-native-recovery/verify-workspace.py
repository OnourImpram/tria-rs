#!/usr/bin/env python3
"""R81 exact native workspace guard: actual admitted R80 V3 and complete retained inventory."""
import argparse,collections,difflib,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='32835f0edf17eb1a71c06105e9f91d9aaa6988f6';BASE_TREE='aa8c62c586e302ab0bf677187e331edd0d0d49ce'
TEST='3c6b96eb204e0041b2ae92e89238d4cfae2fe370';TEST_TREE='a4bc06de49527b4c6703930db4d67ff8a77d046b'
PRE_FORMAT='78c03de006801007fd8378047c15c28550dc6dbe';PRE_FORMAT_TREE='9e98fcf779d551fc98b8bb85cc436b2de536c00b'
NORMALIZED='1fe374a18ba13f3590b6e0ca8857a9f15de38d47';NORMALIZED_TREE='44bf13489d9e15454b459cf1d1894efe545d73d0'
FORMAT_ORIGINAL_SHA='e1209d844bf7669a8ae49309255c2ea7ef044a767e265e3d7d2c5d3e82525b31';FORMAT_ROWS_SHA='7990b2fb95c3f282a64f98e50648a2bce6c79084053dcffb862f8f80ebaa4a32'
PRE_NATIVE_SHA='128504db9ce113f17abdf6fc3fc6a0936752cebbc27087d94929b3ca560eaf25';CURRENT_NATIVE_SHA='093627848fb2ce3ad2be7c0c028ca4de4c6c7a3557658de323565745814abf69'
PRE_NATIVE_COUNT=611;CURRENT_NATIVE_COUNT=611
PRIOR_NATIVE_TREE_SHA='6935f75cbf3fe91acfb8182a78858387cbc756117f65751faa987a1c67499e9d';TEST_NATIVE_TREE_SHA='d3d230c072eaef9b8beb294bba10c546fb0d0aff700d1589a01e66168e68dfcb'
NATIVE_ROOTS=['Cargo.toml', 'Cargo.lock', 'crates/tria', 'crates/tria-animation', 'crates/tria-assets', 'crates/tria-audio', 'crates/tria-camera', 'crates/tria-extras', 'crates/tria-geometry', 'crates/tria-lod', 'crates/tria-math', 'crates/tria-particles', 'crates/tria-physics', 'crates/tria-render', 'crates/tria-scene', 'crates/tria-shader', 'crates/tria-shadows', 'crates/tria-splats', 'crates/tria-text']
PRIOR={'artifact': 17977781069, 'run': 52111658281, 'job': 161135849976, 'bytes': 105305, 'sha256': '435d140227df19b2c5435d3ff9dbd2a89e99ebb936ff9df9723acd4156864d31', 'actual_product': '7ce4c3bf4e1c1e64fd8261885da424d79980ddb9', 'actual_tree': 'ffbd9be25838434bc8c2e2af69a0c83daaaf3a88', 'actual_helper': '11eb552973db639b2801a98c816b6cca51a65f87', 'actual_helper_tree': '451280212d86f2abdf06ab3df15576d733dfdaaf', 'debug_sha256': '70671ed4df465005463d04e9ad19ff773efbef0374e65a2589329665549b75f5', 'release_sha256': 'bcd01b42c3bf6ced44bdbc7df72e9ad0727ee4a520e502010508826901948cf6', 'receipt_sha256': '6dd991b058f396c9ce72dd4daf428a8b392bf2f6cfbb8f2e757886fc1ac7558e', 'manifest_sha256': 'dc0f51cc64cdd74037862353e177a555805272b2b07fd50f7fb433d2d8bdecc8', 'lineage_sha256': '36c7409b9a7ee70d9435c6489c7deae4b27be123109d4b3fe05d6af620a431ce', 'clippy_sha256': '01bc9d53544c3b72ccbfe8337956e58c579119d0e3164bb44f8654a06f0ea029', 'independent_actual_receipt_sha256': 'd5feb2979b0f08cb8867c3e6aee2713f1e18004028e18f1baffbe6d1d8818a89'}
PRIOR_CANONICAL='e278b35d9febc7afaf6d5dfa5d99f6c657a2aa5c3b9efa5240682cfb809580a8'
NEW_GROUPS={
 ('tria-geometry', 'tests/r81_world_ray_point.rs'):{'r81_desired_anisotropic_negative','r81_desired_identity_negative','r81_desired_identity_positive','r81_desired_reflected','r81_desired_scaled','r81_desired_translated','r81_prior_misses_and_invalid_transforms','r81_prior_non_dyadic_exact_local_parameter','r81_prior_object_space_nearest_and_all','r81_prior_world_ties_and_resolvable_layers'},
 ('tria-render', 'tests/r81_environment_yaw_legacy.rs'):{'r81_legacy_independent_environment_authoring_controls'},
 ('tria-render', 'tests/r81_environment_yaw_desired.rs'):{'r81_desired_independent_yaw_and_atomic_admission'},
 ('tria-render', 'tests/r81_environment_yaw_api.rs'):set(),
}
SUPPORT_FILES={'crates/tria-render/tests/r81_environment_yaw_support/mod.rs'}
PRODUCT_ADDED={'crates/tria-render/src/environment_yaw.rs'}
COUNT_OLD=(1663,0,13,357)
# Forecast, not actual until both complete current profiles pass.
COUNT_NEW=(1675,0,13,361)
PACKAGES_OLD={'tria': [370, 0, 1, 69], 'tria-animation': [50, 0, 0, 17], 'tria-assets': [215, 0, 0, 30], 'tria-audio': [4, 0, 0, 2], 'tria-camera': [42, 0, 0, 9], 'tria-extras': [9, 0, 0, 2], 'tria-geometry': [229, 0, 0, 41], 'tria-lod': [4, 0, 0, 2], 'tria-math': [21, 0, 0, 3], 'tria-particles': [5, 0, 0, 2], 'tria-physics': [301, 0, 5, 64], 'tria-render': [345, 0, 7, 98], 'tria-scene': [32, 0, 0, 7], 'tria-shader': [7, 0, 0, 2], 'tria-shadows': [3, 0, 0, 2], 'tria-splats': [23, 0, 0, 5], 'tria-text': [3, 0, 0, 2]}
PACKAGES={'tria': [370, 0, 1, 69], 'tria-animation': [50, 0, 0, 17], 'tria-assets': [215, 0, 0, 30], 'tria-audio': [4, 0, 0, 2], 'tria-camera': [42, 0, 0, 9], 'tria-extras': [9, 0, 0, 2], 'tria-geometry': [239, 0, 0, 42], 'tria-lod': [4, 0, 0, 2], 'tria-math': [21, 0, 0, 3], 'tria-particles': [5, 0, 0, 2], 'tria-physics': [301, 0, 5, 64], 'tria-render': [347, 0, 7, 101], 'tria-scene': [32, 0, 0, 7], 'tria-shader': [7, 0, 0, 2], 'tria-shadows': [3, 0, 0, 2], 'tria-splats': [23, 0, 0, 5], 'tria-text': [3, 0, 0, 2]}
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
 assert all(re.fullmatch('[0-9a-f]{40}',x or '') for x in (PRE_FORMAT,PRE_FORMAT_TREE,NORMALIZED,NORMALIZED_TREE))
 assert all(re.fullmatch('[0-9a-f]{64}',x or '') for x in (FORMAT_ORIGINAL_SHA,FORMAT_ROWS_SHA,PRE_NATIVE_SHA,CURRENT_NATIVE_SHA))
 assert product==NORMALIZED and git(repo,'rev-parse',BASE+'^{tree}',TEST+'^{tree}',PRE_FORMAT+'^{tree}',product+'^{tree}').decode().splitlines()==[BASE_TREE,TEST_TREE,PRE_FORMAT_TREE,NORMALIZED_TREE]
 assert parents(repo,TEST)==[BASE] and parents(repo,PRE_FORMAT)==[TEST] and parents(repo,product)==[PRE_FORMAT]
 assert parents(repo,BASE)==['aee7c37ea6ec578dee799097fe0ab5b569d3ded1','f67ed5d07ccdd48ddd05ff20739476b0cc6cc5f8']
 chain=[]
 for c,t,n,sha in [(BASE,BASE_TREE,605,PRIOR_NATIVE_TREE_SHA),(TEST,TEST_TREE,610,TEST_NATIVE_TREE_SHA),(PRE_FORMAT,PRE_FORMAT_TREE,PRE_NATIVE_COUNT,PRE_NATIVE_SHA),(product,NORMALIZED_TREE,CURRENT_NATIVE_COUNT,CURRENT_NATIVE_SHA)]:
  b=git(repo,'ls-tree','-r',c,'--',*NATIVE_ROOTS);assert len(b.splitlines())==n and H(b)==sha
  chain.append(dict(commit=c,tree=t,native_inventory_entries=n,native_inventory_sha256=sha))
 additions={f'crates/{pkg}/{test}' for pkg,test in NEW_GROUPS}|SUPPORT_FILES
 assert len(additions)==5 and set(git(repo,'diff','--name-only','--diff-filter=A',BASE,TEST,'--',*NATIVE_ROOTS).decode().splitlines())==additions
 assert not git(repo,'diff','--name-only','--diff-filter=DMR',BASE,TEST,'--',*NATIVE_ROOTS)
 assert set(git(repo,'diff','--name-only','--diff-filter=A',TEST,PRE_FORMAT,'--',*NATIVE_ROOTS).decode().splitlines())==PRODUCT_ADDED
 assert set(git(repo,'diff','--name-only','--diff-filter=A',BASE,product,'--',*NATIVE_ROOTS).decode().splitlines())==additions|PRODUCT_ADDED
 assert not git(repo,'diff','--name-only','--diff-filter=ADR',PRE_FORMAT,product,'--',*NATIVE_ROOTS)
 if subprocess.run(['git','-C',str(repo),'cat-file','-e',PRIOR['actual_product']+'^{commit}'],capture_output=True).returncode==0:
  assert git(repo,'ls-tree','-r',PRIOR['actual_product'],'--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',BASE,'--',*NATIVE_ROOTS)
 # The accepted base and exact admitted historical receipt both independently
 # bind the same full native inventory SHA even if the prior proof branch was retired.
 return {'product':product,'product_tree':NORMALIZED_TREE,'preformat_product':PRE_FORMAT,'preformat_tree':PRE_FORMAT_TREE,'actual_formatter_original_sha256':FORMAT_ORIGINAL_SHA,'actual_formatter_rows_sha256':FORMAT_ROWS_SHA,'test_only':TEST,'test_only_tree':TEST_TREE,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'source_chain':chain,'prior_native_inventory_entries':605,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA,'test_native_inventory_entries':610,'test_native_inventory_sha256':TEST_NATIVE_TREE_SHA,'current_native_inventory_entries':CURRENT_NATIVE_COUNT,'current_native_inventory_sha256':CURRENT_NATIVE_SHA}

def source_pin(repo,expected_helper,pins):
 identity=bind(repo,pins['product']);assert identity==pins;product=identity['product']
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}','HEAD~4','HEAD~4^{tree}').decode().splitlines()==[expected_helper,product,NORMALIZED_TREE,PRE_FORMAT,PRE_FORMAT_TREE,TEST,TEST_TREE,BASE,BASE_TREE]
 assert parents(repo,'HEAD')==[product] and not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r81-','scripts/r81-','scripts/verify-r81-'))) for x in diff)
 assert git(repo,'show','HEAD:AGENTS.md')==git(repo,'show',product+':AGENTS.md')
 return dict(identity,actual_helper=expected_helper,actual_helper_tree=git(repo,'rev-parse','HEAD^{tree}').decode().strip(),helper_only_delta=diff)

def historical(root):
 b=(root/'manifest.json').read_bytes();assert H(b)==PRIOR['manifest_sha256'];m=json.loads(b)
 actual={p.name:dict(bytes=p.stat().st_size,sha256=H(p.read_bytes())) for p in root.iterdir() if p.is_file() and p.name!='manifest.json'}
 assert all(p.is_file() and not p.is_symlink() for p in root.iterdir()) and actual==m and len(m)==16
 for n in ('clippy','debug','fmt','guard','lineage','release','versions'):assert (root/(n+'.exit')).read_bytes()==b'0\n'
 for n in ('fmt','guard','lineage'):assert (root/(n+'.log')).read_bytes()==b''
 assert H((root/'receipt.json').read_bytes())==PRIOR['receipt_sha256'] and H((root/'lineage.json').read_bytes())==PRIOR['lineage_sha256']
 assert H((root/'clippy.log').read_bytes())==PRIOR['clippy_sha256']
 r=json.loads((root/'receipt.json').read_bytes());lineage=json.loads((root/'lineage.json').read_bytes());assert r['source']==lineage
 assert r['classification']=='R80_V3_actual_full_workspace_strict_pass' and r['strict_all_actual_pass'] is True
 assert r['V1_named_runtime_exact'] is True and r['V2_named_runtime_exact'] is True and r['conditional_clippy_diagnostic'] is None
 assert r['historical_failed_strict_V1']['strict_clippy_exit']==101 and r['historical_failed_strict_V2']['strict_clippy_exit']==101
 assert r['historical_failed_strict_V1']['strict_pass'] is False and r['historical_failed_strict_V2']['strict_pass'] is False
 assert lineage['product']==PRIOR['actual_product'] and lineage['product_tree']==PRIOR['actual_tree'] and lineage['actual_helper']==PRIOR['actual_helper'] and lineage['actual_helper_tree']==PRIOR['actual_helper_tree']
 assert lineage['current_native_inventory_entries']==605 and lineage['current_native_inventory_sha256']==PRIOR_NATIVE_TREE_SHA
 prior={}
 for profile in ('debug','release'):
  raw=(root/(profile+'.log')).read_bytes();groups=parse(raw)
  assert H(raw)==PRIOR[profile+'_sha256'] and totals(groups)==COUNT_OLD and packages(groups)==PACKAGES_OLD and canonical(groups)==PRIOR_CANONICAL
  row=r['profiles'][profile];assert (row['passed'],row['failed'],row['ignored'],row['groups'])==COUNT_OLD and row['canonical_full_named_sha256']==PRIOR_CANONICAL and row['sha256']==H(raw) and row['packages']==PACKAGES_OLD
  prior[profile]=groups
 assert sorted(prior['debug'],key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(prior['release'],key=lambda g:(g['package'],g['source'],g['subgroup']))
 return prior,dict(PRIOR,package_qualified_named_sha256=PRIOR_CANONICAL,downloaded_members_exact=True,manifest_files=16,prior_exits_all_actual_zero=True,historical_failed_strict_V1=r['historical_failed_strict_V1'],historical_failed_strict_V2=r['historical_failed_strict_V2'])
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
  assert old_anchor==129 and old.index(anchor[1])==old.index(anchor[0])+1 and new.index(anchor[1])==new.index(anchor[0])+1
  previous=line-(new_anchor-old_anchor)
  assert previous in (238,299),('included AGENTS doctest anchor',line,previous)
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
 if strict['fmt']['exit']==0:assert strict['fmt']['bytes']==0
 diagnostic=None
 if strict['clippy']['exit']!=0:
  q=e/'clippy-keep-going.log';ex=e/'clippy-keep-going.exit';assert q.is_file() and ex.is_file()
  diagnostic={'command':'cargo clippy --locked --workspace --all-features --all-targets --keep-going -- -D warnings','exit':int(ex.read_text()),'bytes':q.stat().st_size,'sha256':H(q.read_bytes()),'not_used_to_determine_strict_success':True}
 else:assert not (e/'clippy-keep-going.log').exists() and not (e/'clippy-keep-going.exit').exists()
 result={'classification':'R81_actual_full_workspace_strict_pass' if good else 'R81_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':history,'profiles':profiles,'strict':strict,'conditional_clippy_diagnostic':diagnostic,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles. Separate GPU/WASM/Studio/game workspaces excluded. Each previous package-qualified named status retained exactly to admitted immutable R80 V3 actual logs after four exact new integration targets (12 regular tests and one zero-test API compile target) removed and exact unchanged doc source anchor mapping. R80 historic failures retained via actual V3 receipt, not rerun or waived.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
