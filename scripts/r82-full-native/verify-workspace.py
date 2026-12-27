#!/usr/bin/env python3
"""R82 exact native workspace guard: actual admitted R81 hosted recovery and complete retained inventory."""
import argparse,collections,difflib,hashlib,io,json,pathlib,re,stat,subprocess,zipfile
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='a837d11f73cedea0d6efe2c257f95d4c05bf04f6';BASE_TREE='94c52e26b9260dcc0d850b0f1d0b11f0f404cee7'
TEST='55e59fff3ba7f4875c1a10048be969ee763255d1';TEST_TREE='89282801b5747fc7c334eddbef9bb63418647cf2'
PRE_FORMAT='7a0fe8723a74f066ed576b34a7f74f1d6804ad7d';PRE_FORMAT_TREE='ca6b51c19b653d0a3310e60db9d67b34aff6587a'
NORMALIZED='d8e98d87e031aa6bda0dd77aeb5b15f3f170039d';NORMALIZED_TREE='7f6740e95f4bd45ee7795214e17cfb7eaaf7a7fc'
FORMAT_ORIGINAL_SHA='ed384029ac78bfa7e48a21cd99c3e2617bffcf6df7125f97dd07193e5d12d7e4';FORMAT_ROWS_SHA='60a8a436984aa074dcb7d912a9adfb4fd083fcc97f53e7ce3678981c32c6ea60'
PRE_NATIVE_SHA='a67d18225caea8926a6f1c33c8fb804a5ff0cad394223ba1a85991a78bd187e2';CURRENT_NATIVE_SHA='2e8294a8de895049cfdad55063dce71a063856031d84c4b95f075bea0794c98e'
PRE_NATIVE_COUNT=617;CURRENT_NATIVE_COUNT=617
PRIOR_NATIVE_TREE_SHA='093627848fb2ce3ad2be7c0c028ca4de4c6c7a3557658de323565745814abf69';TEST_NATIVE_TREE_SHA='794998e084d264cede79cef9b706d40dca91a7074c4d9ea18bcd58b7dc24c46f'
NATIVE_ROOTS=['Cargo.toml', 'Cargo.lock', 'crates/tria', 'crates/tria-animation', 'crates/tria-assets', 'crates/tria-audio', 'crates/tria-camera', 'crates/tria-extras', 'crates/tria-geometry', 'crates/tria-lod', 'crates/tria-math', 'crates/tria-particles', 'crates/tria-physics', 'crates/tria-render', 'crates/tria-scene', 'crates/tria-shader', 'crates/tria-shadows', 'crates/tria-splats', 'crates/tria-text']
PRIOR={'artifact':17985509720,'run':52135356316,'job':161211552881,'name':'r81-full-native-verifier-recovery-proof','bytes':217597,'sha256':'61f0fe437d4f71ee5f9d91a77b0690c5ef2dcec1cbea2e5c1468e79cc8cd74a2','actual_product':'1fe374a18ba13f3590b6e0ca8857a9f15de38d47','actual_tree':'44bf13489d9e15454b459cf1d1894efe545d73d0','actual_helper':'1325fe5434097309dd5d214e5c2cf7c6b26ca5f8','actual_helper_tree':'43fd0bdd0d853b42e1cab9af859c4637e5874649','recovery_helper':'04f9c809dd58680741fda4e3c32a6788f32273e0','recovery_helper_tree':'adc1a8eab5cb880a4fb9cedd06f7ecf3f54b980b','manifest_sha256':'12029fe149311b1421085dd44a3d46f620d5ee2dd46d817c4f41095313676dbd','recovery_receipt_sha256':'5e428cdf484b7a51a5d5f3845d6a3c11f4d9819ef075850c682f8118d3bf62b1','repaired_guard_receipt_sha256':'9be5f7fb355573799be75ff5f3c920b62844c920b4b17f795c00fb6941e64c13','independent_actual_receipt_sha256':'d460883a00f4ae24a1ec8f9b21ea54e34ec74001de71d9850e0ddde38e36884e','original_failed_artifact':17985562227,'original_failed_run':52132763265,'original_failed_job':161203248183,'original_failed_bytes':100420,'original_failed_sha256':'7e6ecbfba1de63037633a79e3cf707be614c43f54f90cc2ab8027193bf016580','original_failed_manifest_sha256':'727fb9dbdf491bc4576181cb8854403e9d6066b57191980a4532f6747955a130','original_failed_lineage_sha256':'793cb3668c9939fbfbf2b021db30c44bc43a9ecf745ee240b91dad0817024f93','original_failed_guard_log_sha256':'d3ffc33352b0efe6f0e4e4c616654627f382c5fc0d3ffb578fc947b3bf913b97','debug_sha256':'42285b6a807a7aa0728d77521cc7938beb7daba51c5b9d1a27f77642c9dfe2ec','release_sha256':'1f06e11c4e5ed6f88060d2d4da71db0681ce969df85eac020e2cefc0d13488fa','clippy_sha256':'4513509022bd84bdf0fc5e6c396401a48491408926dbee496c77bb1d91557c18'}
PRIOR_CANONICAL='4f04e8baa6b3cc3cd7f25fad7decb1ef85813127e3bd6901d0407b9e5e25e216'
NEW_GROUPS={
 ('tria-geometry','tests/r82_path_extrusion_transport.rs'):{'r82_prior_cardinal_and_antipodal_sections','r82_prior_initial_vertical_and_zero_tangent','r82_prior_ordinary_acute_spatial_section','r82_prior_typed_denials','r82_desired_negative_quarter_section_phase','r82_desired_near_antipodal_section_phase'},
 ('tria-render','tests/r82_object_normal_legacy.rs'):{'r82_legacy_object_normal_authoring_and_ordinary_controls'},
 ('tria-render','tests/r82_object_normal_desired.rs'):{'r82_desired_object_normal_maps_and_atomic_admission'},
 ('tria-render','tests/r82_object_normal_api.rs'):set(),
}
SUPPORT_FILES={'crates/tria-render/tests/r82_object_normal_support/mod.rs'}
PRODUCT_ADDED={'crates/tria-render/src/object_normal_map.rs'}
COUNT_OLD=(1675,0,13,361)
# Forecast, not actual until both complete current profiles pass.
COUNT_NEW=(1683,0,13,365)
PACKAGES_OLD={'tria': [370, 0, 1, 69], 'tria-animation': [50, 0, 0, 17], 'tria-assets': [215, 0, 0, 30], 'tria-audio': [4, 0, 0, 2], 'tria-camera': [42, 0, 0, 9], 'tria-extras': [9, 0, 0, 2], 'tria-geometry': [239, 0, 0, 42], 'tria-lod': [4, 0, 0, 2], 'tria-math': [21, 0, 0, 3], 'tria-particles': [5, 0, 0, 2], 'tria-physics': [301, 0, 5, 64], 'tria-render': [347, 0, 7, 101], 'tria-scene': [32, 0, 0, 7], 'tria-shader': [7, 0, 0, 2], 'tria-shadows': [3, 0, 0, 2], 'tria-splats': [23, 0, 0, 5], 'tria-text': [3, 0, 0, 2]}
PACKAGES={'tria': [370, 0, 1, 69], 'tria-animation': [50, 0, 0, 17], 'tria-assets': [215, 0, 0, 30], 'tria-audio': [4, 0, 0, 2], 'tria-camera': [42, 0, 0, 9], 'tria-extras': [9, 0, 0, 2], 'tria-geometry': [245, 0, 0, 43], 'tria-lod': [4, 0, 0, 2], 'tria-math': [21, 0, 0, 3], 'tria-particles': [5, 0, 0, 2], 'tria-physics': [301, 0, 5, 64], 'tria-render': [349, 0, 7, 104], 'tria-scene': [32, 0, 0, 7], 'tria-shader': [7, 0, 0, 2], 'tria-shadows': [3, 0, 0, 2], 'tria-splats': [23, 0, 0, 5], 'tria-text': [3, 0, 0, 2]}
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
 header=git(repo,'cat-file','-p',commit).split(b'\n\n',1)[0].decode().splitlines()
 return [row[7:] for row in header if row.startswith('parent ')]
def bind(repo,product):
 assert all(re.fullmatch('[0-9a-f]{40}',x or '') for x in (PRE_FORMAT,PRE_FORMAT_TREE,NORMALIZED,NORMALIZED_TREE))
 assert all(re.fullmatch('[0-9a-f]{64}',x or '') for x in (FORMAT_ORIGINAL_SHA,FORMAT_ROWS_SHA,PRE_NATIVE_SHA,CURRENT_NATIVE_SHA))
 assert product==NORMALIZED and git(repo,'rev-parse',BASE+'^{tree}',TEST+'^{tree}',PRE_FORMAT+'^{tree}',product+'^{tree}').decode().splitlines()==[BASE_TREE,TEST_TREE,PRE_FORMAT_TREE,NORMALIZED_TREE]
 assert parents(repo,TEST)==[BASE] and parents(repo,PRE_FORMAT)==[TEST] and parents(repo,product)==[PRE_FORMAT]
 assert parents(repo,BASE)==['32835f0edf17eb1a71c06105e9f91d9aaa6988f6','5cbd78eb8f1348d98f447cb5c7f405a474c045e8']
 chain=[]
 for c,t,n,sha in [(BASE,BASE_TREE,611,PRIOR_NATIVE_TREE_SHA),(TEST,TEST_TREE,616,TEST_NATIVE_TREE_SHA),(PRE_FORMAT,PRE_FORMAT_TREE,PRE_NATIVE_COUNT,PRE_NATIVE_SHA),(product,NORMALIZED_TREE,CURRENT_NATIVE_COUNT,CURRENT_NATIVE_SHA)]:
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
 return {'product':product,'product_tree':NORMALIZED_TREE,'preformat_product':PRE_FORMAT,'preformat_tree':PRE_FORMAT_TREE,'actual_formatter_original_sha256':FORMAT_ORIGINAL_SHA,'actual_formatter_rows_sha256':FORMAT_ROWS_SHA,'test_only':TEST,'test_only_tree':TEST_TREE,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'source_chain':chain,'prior_native_inventory_entries':611,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA,'test_native_inventory_entries':616,'test_native_inventory_sha256':TEST_NATIVE_TREE_SHA,'current_native_inventory_entries':CURRENT_NATIVE_COUNT,'current_native_inventory_sha256':CURRENT_NATIVE_SHA}

def source_pin(repo,expected_helper,pins):
 identity=bind(repo,pins['product']);assert identity==pins;product=identity['product']
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}','HEAD~4','HEAD~4^{tree}').decode().splitlines()==[expected_helper,product,NORMALIZED_TREE,PRE_FORMAT,PRE_FORMAT_TREE,TEST,TEST_TREE,BASE,BASE_TREE]
 assert parents(repo,'HEAD')==[product] and not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r82-','scripts/r82-','scripts/verify-r82-'))) for x in diff)
 assert git(repo,'show','HEAD:AGENTS.md')==git(repo,'show',product+':AGENTS.md')
 return dict(identity,actual_helper=expected_helper,actual_helper_tree=git(repo,'rev-parse','HEAD^{tree}').decode().strip(),helper_only_delta=diff)

def verified_manifest(files,sha,count):
 assert 'manifest.json' in files and H(files['manifest.json'])==sha
 m=json.loads(files['manifest.json']);assert len(m)==count and m=={k:{'bytes':len(v),'sha256':H(v)} for k,v in files.items() if k!='manifest.json'}
 return m
def nested_zip(raw,size,sha,count,manifest_sha):
 assert len(raw)==size and H(raw)==sha
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  info=z.infolist();assert len(info)==count and len({i.filename for i in info})==count
  assert all(i.filename==pathlib.PurePosixPath(i.filename).name and not i.is_dir() and stat.S_IFMT(i.external_attr>>16) in (0,stat.S_IFREG) and i.file_size<=8*1024*1024 for i in info)
  assert z.testzip() is None;members={i.filename:z.read(i) for i in info}
 verified_manifest(members,manifest_sha,count-1);return members
def historical(root):
 files={p.name:p.read_bytes() for p in root.iterdir() if p.is_file()}
 assert all(p.is_file() and not p.is_symlink() for p in root.iterdir()) and len(files)==13
 verified_manifest(files,PRIOR['manifest_sha256'],12)
 assert files['original-guard-replay.exit']==b'1\n' and files['repaired-guard-replay.exit']==files['recovery.exit']==b'0\n' and files['repaired-guard-replay.log']==b''
 assert H(files['recovery.json'])==PRIOR['recovery_receipt_sha256'] and H(files['repaired-guard-receipt.json'])==PRIOR['repaired_guard_receipt_sha256']
 recovery=json.loads(files['recovery.json']);r=json.loads(files['repaired-guard-receipt.json'])
 assert recovery['classification']=='R81_original_provider_failure_preserved_repaired_verifier_pure_replay_pass'
 assert recovery['hosted_recovery_guard_completed'] is recovery['original_provider_failure_unchanged'] is recovery['no_gate_waiver'] is recovery['original_joined_receipt_absent'] is True
 assert recovery['native_runtime_replayed'] is recovery['strict_commands_rerun'] is False
 assert recovery['original_guard_replay_exit']==1 and recovery['repaired_guard_replay_exit']==0
 assert recovery['exact_repairs']==[{'before':'old_anchor==128','after':'old_anchor==129'},{'before':'previous in (237,298)','after':'previous in (238,299)'}]
 assert recovery['actual_doc_anchors']=={'prior_include':129,'prior_doctest_lines':[238,299],'current_include':130,'current_doctest_lines':[239,300],'included_doc_sha256':'80f180ed5819bf3381266069a235de75da287f1b11c939e8c7dc65a004aae1af'}
 assert recovery['repaired_guard_receipt']=={'bytes':len(files['repaired-guard-receipt.json']),'sha256':H(files['repaired-guard-receipt.json'])}
 h=recovery['recovery_helper_source'];assert (h['helper'],h['helper_tree'],h['sole_parent'],h['normalized_tree'],h['native_inventory_entries'],h['native_inventory_sha256'])==(PRIOR['recovery_helper'],PRIOR['recovery_helper_tree'],PRIOR['actual_product'],PRIOR['actual_tree'],611,PRIOR_NATIVE_TREE_SHA)
 original=recovery['original_provider'];assert (original['artifact'],original['run'],original['job'],original['bytes'],original['sha256'],original['provider_job_conclusion'])==(PRIOR['original_failed_artifact'],PRIOR['original_failed_run'],PRIOR['original_failed_job'],PRIOR['original_failed_bytes'],PRIOR['original_failed_sha256'],'failure')
 exits={n:1 if n=='guard' else 0 for n in ('clippy','debug','fmt','guard','lineage','release','versions')};assert recovery['original_actual_exits']==exits
 raw=nested_zip(files['r81-failed-native-original.zip'],PRIOR['original_failed_bytes'],PRIOR['original_failed_sha256'],16,PRIOR['original_failed_manifest_sha256'])
 assert 'receipt.json' not in raw
 for n,rc in exits.items():assert raw[n+'.exit']==(str(rc)+'\n').encode()
 assert raw['fmt.log']==raw['lineage.log']==b'' and H(raw['guard.log'])==PRIOR['original_failed_guard_log_sha256'] and H(raw['lineage.json'])==PRIOR['original_failed_lineage_sha256'] and H(raw['clippy.log'])==PRIOR['clippy_sha256']
 lineage=json.loads(raw['lineage.json']);assert lineage==r['source']==recovery['original_actual_source']
 assert lineage['product']==PRIOR['actual_product'] and lineage['product_tree']==PRIOR['actual_tree'] and lineage['actual_helper']==PRIOR['actual_helper'] and lineage['actual_helper_tree']==PRIOR['actual_helper_tree']
 assert lineage['current_native_inventory_entries']==611 and lineage['current_native_inventory_sha256']==PRIOR_NATIVE_TREE_SHA
 assert r['classification']=='R81_actual_full_workspace_strict_pass' and r['strict_all_actual_pass'] is True and r['conditional_clippy_diagnostic'] is None
 for n in ('fmt','clippy'):
  assert r['strict'][n]=={'exit':0,'bytes':len(raw[n+'.log']),'sha256':H(raw[n+'.log'])}
 # The nested R80 admitted actual is retained too, not replaced by the replay.
 old=recovery['prior_historical_actual'];assert r['historical_actual']==old and old['prior_exits_all_actual_zero'] is True
 older=nested_zip(files['r80-accepted-native-original.zip'],105305,'435d140227df19b2c5435d3ff9dbd2a89e99ebb936ff9df9723acd4156864d31',17,'dc0f51cc64cdd74037862353e177a555805272b2b07fd50f7fb433d2d8bdecc8')
 for n in exits:assert older[n+'.exit']==b'0\n'
 assert H(older['receipt.json'])==old['receipt_sha256'] and H(older['lineage.json'])==old['lineage_sha256'] and H(older['clippy.log'])==old['clippy_sha256']
 for v in ('historical_failed_strict_V1','historical_failed_strict_V2'):assert old[v]['strict_clippy_exit']==101 and old[v]['strict_pass'] is False
 prior={}
 for profile in ('debug','release'):
  g80=parse(older[profile+'.log']);assert H(older[profile+'.log'])==old[profile+'_sha256'] and totals(g80)==(1663,0,13,357) and canonical(g80)=='e278b35d9febc7afaf6d5dfa5d99f6c657a2aa5c3b9efa5240682cfb809580a8'
  b=raw[profile+'.log'];groups=parse(b)
  assert H(b)==PRIOR[profile+'_sha256'] and totals(groups)==COUNT_OLD and packages(groups)==PACKAGES_OLD and canonical(groups)==PRIOR_CANONICAL
  row=r['profiles'][profile];assert (row['passed'],row['failed'],row['ignored'],row['groups'])==COUNT_OLD and row['canonical_full_named_sha256']==PRIOR_CANONICAL and row['sha256']==H(b) and row['packages']==PACKAGES_OLD
  assert recovery['profiles'][profile]['actual_counts']==list(COUNT_OLD) and recovery['profiles'][profile]['actual_raw']=={'bytes':len(b),'sha256':H(b)} and recovery['profiles'][profile]['canonical_full_named_sha256']==PRIOR_CANONICAL
  prior[profile]=groups
 assert sorted(prior['debug'],key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(prior['release'],key=lambda g:(g['package'],g['source'],g['subgroup']))
 return prior,dict(PRIOR,package_qualified_named_sha256=PRIOR_CANONICAL,downloaded_members_exact=True,recovery_outer_members=13,original_failed_nested_members=16,accepted_r80_nested_members=17,original_runtime_and_fmt_clippy_actual_zero=True,original_provider_guard_exit=1,repaired_hosted_guard_exit=0,original_provider_failure_preserved=True,no_gate_waiver=True,historical_failed_strict_V1=old['historical_failed_strict_V1'],historical_failed_strict_V2=old['historical_failed_strict_V2'])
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
  assert old_anchor==130 and old.index(anchor[1])==old.index(anchor[0])+1 and new.index(anchor[1])==new.index(anchor[0])+1
  previous=line-(new_anchor-old_anchor)
  assert previous in (239,300),('included AGENTS doctest anchor',line,previous)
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
 result={'classification':'R82_actual_full_workspace_strict_pass' if good else 'R82_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':history,'profiles':profiles,'strict':strict,'conditional_clippy_diagnostic':diagnostic,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles. Separate GPU/WASM/Studio/game workspaces excluded. Each previous package-qualified named status retained exactly to admitted immutable R81 prior actual logs after four exact new integration targets (8 regular tests and one zero-test API compile target) removed and exact unchanged doc source anchor mapping. R81 original provider guard failure and successful hosted recovery retained, including R80 historical strict failures; no rerun or waiver.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
