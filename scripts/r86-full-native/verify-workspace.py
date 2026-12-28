#!/usr/bin/env python3
"""R86 exact native workspace guard: actual independently admitted R85 and complete retained inventory."""
import argparse,collections,difflib,hashlib,io,json,pathlib,re,stat,subprocess,zipfile
if not __debug__: raise RuntimeError("strict native verifier assertions required")
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:{"bytes":len(b),"sha256":H(b)}
BASE='3f928c115d7b200ce60cceada805025ab216a18b';BASE_TREE='e3b972e1166dc280f12ffde8afb1cb370a3fd9de'
OLD_TEST='fcd97a0697c7ab134dd668456ab0715a26687915';OLD_TEST_TREE='32c810e002afdd05c056697ace9c76b45eb68275'
TEST='d8573f7b834a13e6554901a1245949b29e8a1321';TEST_TREE='becb30780ec7e5c486c7fef65b3529b1d1ad405d'
PRE_FORMAT='cd582de0d97fb8ed2efcf78179603b5876836671';PRE_FORMAT_TREE='be21b23230b4f159e2d31ef2e67f74517d1a2f8d'
NORMALIZED='bc802e78a9ed8dee4db80cac616c31d847eb4355';NORMALIZED_TREE='abecdbf5c032a81491cd16e432d6b3d6de65e1ce'
FORMAT_ORIGINAL_SHA='b43de9aa78eb5fdd1e061380ec11468cdeea4fbb51c9313a6349129f94aa7252';FORMAT_ROWS_SHA='b5d203a8042f927a6c7d1837dbb14fd421c5981169d58dba39bf105eba511ea5';FORMAT_SCOPE_ROWS_SHA='fb128f18c73a56163f54f14c160d09776209940c3c16c4931c90255ab7479eff'
PRE_NATIVE_SHA='90f3915a08223ff711f23c977678bfcc6f09252fbe7d2b7382474b8c33ecc5e1';CURRENT_NATIVE_SHA='921eadf93463d8df3264801fef402b6ec05de5a5f50091102f6b630394702732'
PRE_NATIVE_COUNT=643;CURRENT_NATIVE_COUNT=643
PRIOR_NATIVE_TREE_SHA='3dbc3373cdca54cf579a80afdfccb2e45d1e878658648a3b974ce29d0f44a802';OLD_TEST_NATIVE_TREE_SHA='f0e8d4e84bdffc5ce6306821316e55e6583cde1977010acca7c8d0414604769a';TEST_NATIVE_TREE_SHA=OLD_TEST_NATIVE_TREE_SHA
NATIVE_ROOTS=['Cargo.toml', 'Cargo.lock', 'crates/tria', 'crates/tria-animation', 'crates/tria-assets', 'crates/tria-audio', 'crates/tria-camera', 'crates/tria-extras', 'crates/tria-geometry', 'crates/tria-lod', 'crates/tria-math', 'crates/tria-particles', 'crates/tria-physics', 'crates/tria-render', 'crates/tria-scene', 'crates/tria-shader', 'crates/tria-shadows', 'crates/tria-splats', 'crates/tria-text']
PRIOR={'artifact': 18042715696, 'run': 52274251819, 'job': 161658476149, 'name': 'r85-full-native-corrected-proof', 'bytes': 109618, 'sha256': 'abaffedfef764e91553b2da2f50ef387cbec47e6e742d22bd4acf5c4f3f13547', 'actual_product': '80863cc3e589a73a95315fab0b5e708a4095ed23', 'actual_tree': 'a7bc42b0de77e129a7faee25ae201b96f87d50ab', 'actual_helper': '9878a8997279cee9593f4663e9783f78e168c03b', 'actual_helper_tree': '948edc62270d535ae8c04b643b1c96f41ef66e51', 'independent_actual_receipt_bytes': 32347, 'independent_actual_receipt_sha256': '3d5e404e39c0776e7966d1591ac6e7f486ea71a98b408aa41c3ef7fba29b410d', 'provider_log': {'bytes': 87506, 'sha256': '554306c2fd94f829e9740ee823a222ae75b882a83072590d5ef5505060ccc8f9'}, 'strict_original_provider_conclusion': 'success', 'whole_workflow_failure_preserved_scope': 'Studio only (root verified provider status; not independent evidence from this scoped job)'}
PRIOR_CANONICAL='ea42cde3ca77018cd423294b263948b3c05da830ccc3e61db1c2a40dbf462bb3'
NEW_GROUPS={('tria-geometry', 'tests/r86_closest_surface_exact_zero.rs'): {'r86_desired_exact_extreme_tilted_face', 'r86_desired_exact_tilted_face_and_bvh_tie', 'r86_prior_ambiguous_outside_certificates', 'r86_desired_exact_diagonal_degenerate_segment', 'r86_prior_ordinary_zero_and_positive_cutoff', 'r86_desired_exact_diagonal_face', 'r86_desired_exact_horizontal_face', 'r86_prior_invalid_query_topology_and_world_preflight', 'r86_desired_exact_axis_edge'}, ('tria', 'tests/r86_tga_gray_alpha.rs'): {'r86_tga_gray_alpha_unselected_domain', 'r86_tga_gray_alpha_legacy_controls', 'r86_tga_gray_alpha_valid_owned_pixels', 'r86_tga_gray_alpha_mtl_stage_and_glb', 'r86_tga_gray_alpha_selected_content_and_caps'}, ('tria-render', 'tests/r86_sheen_map_legacy.rs'): {'r86_legacy_sheen_scalar_and_baked_controls'}, ('tria-render', 'tests/r86_sheen_map_desired.rs'): {'r86_desired_sheen_maps_and_atomic_admission'}, ('tria-render', 'tests/r86_sheen_map_api.rs'): set()}
SUPPORT_FILES={'crates/tria-render/tests/r86_sheen_map_support/mod.rs'}
PRODUCT_ADDED={'crates/tria-render/src/sheen_map.rs'}
COUNT_OLD=(1727,0,13,378)
# Forecast only until both actual complete current profiles.
COUNT_NEW=(1743,0,13,383)
PACKAGES_OLD={'tria': [376, 0, 1, 70], 'tria-animation': [50, 0, 0, 17], 'tria-assets': [215, 0, 0, 30], 'tria-audio': [4, 0, 0, 2], 'tria-camera': [42, 0, 0, 9], 'tria-extras': [9, 0, 0, 2], 'tria-geometry': [266, 0, 0, 45], 'tria-lod': [4, 0, 0, 2], 'tria-math': [21, 0, 0, 3], 'tria-particles': [5, 0, 0, 2], 'tria-physics': [312, 0, 5, 65], 'tria-render': [355, 0, 7, 113], 'tria-scene': [32, 0, 0, 7], 'tria-shader': [7, 0, 0, 2], 'tria-shadows': [3, 0, 0, 2], 'tria-splats': [23, 0, 0, 5], 'tria-text': [3, 0, 0, 2]}
PACKAGES={'tria': [381, 0, 1, 71], 'tria-animation': [50, 0, 0, 17], 'tria-assets': [215, 0, 0, 30], 'tria-audio': [4, 0, 0, 2], 'tria-camera': [42, 0, 0, 9], 'tria-extras': [9, 0, 0, 2], 'tria-geometry': [275, 0, 0, 46], 'tria-lod': [4, 0, 0, 2], 'tria-math': [21, 0, 0, 3], 'tria-particles': [5, 0, 0, 2], 'tria-physics': [312, 0, 5, 65], 'tria-render': [357, 0, 7, 116], 'tria-scene': [32, 0, 0, 7], 'tria-shader': [7, 0, 0, 2], 'tria-shadows': [3, 0, 0, 2], 'tria-splats': [23, 0, 0, 5], 'tria-text': [3, 0, 0, 2]}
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
 assert all(re.fullmatch('[0-9a-f]{64}',x or '') for x in (FORMAT_ORIGINAL_SHA,FORMAT_ROWS_SHA,FORMAT_SCOPE_ROWS_SHA,PRE_NATIVE_SHA,CURRENT_NATIVE_SHA))
 assert product==NORMALIZED and git(repo,'rev-parse',BASE+'^{tree}',OLD_TEST+'^{tree}',TEST+'^{tree}',PRE_FORMAT+'^{tree}',product+'^{tree}').decode().splitlines()==[BASE_TREE,OLD_TEST_TREE,TEST_TREE,PRE_FORMAT_TREE,NORMALIZED_TREE]
 assert parents(repo,OLD_TEST)==[BASE] and parents(repo,TEST)==[BASE] and parents(repo,PRE_FORMAT)==[TEST] and parents(repo,product)==[PRE_FORMAT]
 assert parents(repo,BASE)==['457442ffcc8a72b912d4af3f8e7e06dae65bce15','c2d42d4e6e871c82bc74562dc7c72578aa0501f8']
 studio='apps/studio/src/r86_local_ibl_tests.rs'
 assert git(repo,'diff','--name-status',OLD_TEST,TEST).decode().splitlines()==['M	'+studio]
 assert R(git(repo,'show',OLD_TEST+':'+studio))=={'bytes':11375,'sha256':'b4d7f7bf39ff1b769f0d6494ee0b4ecd6fc93fd38dab3ff33cb16303fd934bc9'}
 assert R(git(repo,'show',TEST+':'+studio))=={'bytes':11638,'sha256':'18c919cc2e258536f180b00fff774dbeaf1474fcf86b5e90ea3aad9e7dd39a34'}
 assert git(repo,'ls-tree','-r',OLD_TEST,'--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',TEST,'--',*NATIVE_ROOTS)
 chain=[]
 for c,t,n,sha in [(BASE,BASE_TREE,636,PRIOR_NATIVE_TREE_SHA),(OLD_TEST,OLD_TEST_TREE,642,OLD_TEST_NATIVE_TREE_SHA),(TEST,TEST_TREE,642,TEST_NATIVE_TREE_SHA),(PRE_FORMAT,PRE_FORMAT_TREE,PRE_NATIVE_COUNT,PRE_NATIVE_SHA),(product,NORMALIZED_TREE,CURRENT_NATIVE_COUNT,CURRENT_NATIVE_SHA)]:
  b=git(repo,'ls-tree','-r',c,'--',*NATIVE_ROOTS);assert len(b.splitlines())==n and H(b)==sha
  chain.append(dict(commit=c,tree=t,native_inventory_entries=n,native_inventory_sha256=sha))
 additions={f'crates/{pkg}/{test}' for pkg,test in NEW_GROUPS}|SUPPORT_FILES
 assert len(additions)==6 and set(git(repo,'diff','--name-only','--diff-filter=A',BASE,TEST,'--',*NATIVE_ROOTS).decode().splitlines())==additions
 assert not git(repo,'diff','--name-only','--diff-filter=DMR',BASE,TEST,'--',*NATIVE_ROOTS)
 assert set(git(repo,'diff','--name-only','--diff-filter=A',TEST,PRE_FORMAT,'--',*NATIVE_ROOTS).decode().splitlines())==PRODUCT_ADDED
 assert set(git(repo,'diff','--name-only','--diff-filter=A',BASE,product,'--',*NATIVE_ROOTS).decode().splitlines())==additions|PRODUCT_ADDED
 assert not git(repo,'diff','--name-only','--diff-filter=ADR',PRE_FORMAT,product,'--',*NATIVE_ROOTS)
 assert git(repo,'rev-parse',PRIOR['actual_helper']+'^{tree}',PRIOR['actual_product']+'^{tree}').decode().splitlines()==[PRIOR['actual_helper_tree'],PRIOR['actual_tree']]
 assert parents(repo,PRIOR['actual_helper'])==[PRIOR['actual_product']]
 assert git(repo,'ls-tree','-r',PRIOR['actual_product'],'--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',BASE,'--',*NATIVE_ROOTS)
 return {'product':product,'product_tree':NORMALIZED_TREE,'preformat_product':PRE_FORMAT,'preformat_tree':PRE_FORMAT_TREE,'actual_formatter_original_sha256':FORMAT_ORIGINAL_SHA,'actual_formatter_rows_sha256':FORMAT_ROWS_SHA,'actual_formatter_scope_rows_sha256':FORMAT_SCOPE_ROWS_SHA,'test_only':TEST,'test_only_tree':TEST_TREE,'prior_test_only':OLD_TEST,'prior_test_only_tree':OLD_TEST_TREE,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'source_chain':chain,'prior_native_inventory_entries':636,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA,'test_native_inventory_entries':642,'test_native_inventory_sha256':TEST_NATIVE_TREE_SHA,'current_native_inventory_entries':CURRENT_NATIVE_COUNT,'current_native_inventory_sha256':CURRENT_NATIVE_SHA,'v1_v2_only_unrelated_studio_fixture_repair':True}

def source_pin(repo,expected_helper,pins):
 identity=bind(repo,pins['product']);assert identity==pins;product=identity['product']
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}','HEAD~4','HEAD~4^{tree}').decode().splitlines()==[expected_helper,product,NORMALIZED_TREE,PRE_FORMAT,PRE_FORMAT_TREE,TEST,TEST_TREE,BASE,BASE_TREE]
 assert parents(repo,'HEAD')==[product] and not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r86-','scripts/r86-','scripts/verify-r86-'))) for x in diff)
 assert git(repo,'show','HEAD:AGENTS.md')==git(repo,'show',product+':AGENTS.md')
 assert H((repo/'scripts/r86-root-corrected/rows.json').read_bytes())==FORMAT_ROWS_SHA
 assert H((repo/'scripts/r86-root-corrected/scope-rows.json').read_bytes())==FORMAT_SCOPE_ROWS_SHA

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
 # Independently admitted actual prior R85 workspace scope (the distinct
 # Studio failure in that overall run is not relabeled). Preserve the exact
 # complete historical receipt and every original member without old runtime.
 b=(pathlib.Path(__file__).resolve().parent/'prior-r85-independent.json').read_bytes()
 assert R(b)=={'bytes':PRIOR['independent_actual_receipt_bytes'],'sha256':PRIOR['independent_actual_receipt_sha256']}
 old=json.loads(b);assert old['classification']=='R85_independent_exact_actual_full_native_PASS'
 assert old['provider']=={'archive':{'bytes':PRIOR['bytes'],'sha256':PRIOR['sha256']},'artifact':PRIOR['artifact'],'conclusion':'success','job':PRIOR['job'],'log':PRIOR['provider_log'],'run':PRIOR['run'],'whole_workflow_failure_preserved_scope':PRIOR['whole_workflow_failure_preserved_scope']}
 assert old['no_native_runtime_rerun'] and old['no_provider_retrieval'] and old['actual_error_lines']==[]
 assert old['actual_runner_strict_exits']=={n:'0' for n in ('lineage','versions','fmt','clippy','debug','release','guard')}
 assert any('Artifact ID 18042715696' in k for k in old['provider_log_join']) and any('git checkout --progress --force '+PRIOR['actual_helper'] in k for k in old['provider_log_join'])
 rows=sorted(root.iterdir());assert len(rows)==17 and all(p.is_file() and not p.is_symlink() for p in rows)
 files={p.name:p.read_bytes() for p in rows}
 am=old['archive_manifest'];assert am['members']==17 and am['manifest_entries']==16 and am['crc_all_pass'] and {n:R(v) for n,v in files.items()}==am['all_member_pins']
 verified_manifest(files,am['all_member_pins']['manifest.json']['sha256'],16)
 for n in ('lineage','versions','fmt','clippy','debug','release','guard'):assert files[n+'.exit']==b'0\n',n
 assert files['fmt.log']==files['lineage.log']==files['guard.log']==b''
 assert files['versions.log'].decode()==old['actual_versions']
 assert not any(n.startswith('clippy-keep-going') for n in files)
 lineage=json.loads(files['lineage.json']);assert lineage==old['source']
 assert (lineage['product'],lineage['product_tree'],lineage['actual_helper'],lineage['actual_helper_tree'])==(PRIOR['actual_product'],PRIOR['actual_tree'],PRIOR['actual_helper'],PRIOR['actual_helper_tree'])
 assert lineage['current_native_inventory_entries']==636 and lineage['current_native_inventory_sha256']==PRIOR_NATIVE_TREE_SHA
 assert R(files['receipt.json'])==old['actual_current_receipt_replay']
 r=json.loads(files['receipt.json']);assert r['classification']=='R85_actual_full_workspace_strict_pass' and r['strict_all_actual_pass'] is True and r['conditional_clippy_diagnostic'] is old['conditional_clippy_diagnostic'] is None
 assert r['source']==lineage and r['historical_actual']==old['prior_exact_origin'] and r['strict']==old['strict']
 for n in ('fmt','clippy'):assert r['strict'][n]=={'exit':0,**R(files[n+'.log'])}
 h=old['prior_exact_origin']
 for artifact in (18032631476,18002632744,17994841841):
  assert h['artifact']==artifact and h['downloaded_members_exact'] and h['prior_exits_all_actual_zero']
  h=h['prior_historical_actual']
 assert h['artifact']==17985509720 and h['original_provider_failure_preserved'] and h['original_provider_guard_exit']==1 and h['repaired_hosted_guard_exit']==0 and h['no_gate_waiver']
 for n in ('historical_failed_strict_V1','historical_failed_strict_V2'):
  assert h[n]['strict_clippy_exit']==101 and h[n]['strict_pass'] is False
 profiles={}
 for profile in ('debug','release'):
  raw=files[profile+'.log'];groups=parse(raw);assert totals(groups)==COUNT_OLD and canonical(groups)==PRIOR_CANONICAL and packages(groups)==PACKAGES_OLD
  expected=old['profiles'][profile];record=r['profiles'][profile]
  assert expected==record
  assert (record['passed'],record['failed'],record['ignored'],record['groups'])==COUNT_OLD and record['sha256']==H(raw) and record['logBytes']==len(raw) and record['canonical_full_named_sha256']==PRIOR_CANONICAL and record['packages']==PACKAGES_OLD
  profiles[profile]=groups
 assert sorted(profiles['debug'],key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(profiles['release'],key=lambda g:(g['package'],g['source'],g['subgroup']))
 return profiles,dict(PRIOR,package_qualified_named_sha256=PRIOR_CANONICAL,downloaded_members_exact=True,prior_exits_all_actual_zero=True,archive_crc_members_independently_admitted=17,prior_historical_actual=old['prior_exact_origin'],no_engine_rerun=True)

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
  assert old_anchor==134 and old.index(anchor[1])==old.index(anchor[0])+1 and new.index(anchor[1])==new.index(anchor[0])+1
  previous=line-(new_anchor-old_anchor)
  assert previous in (243,304),('included AGENTS doctest anchor',line,previous)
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
 result={'classification':'R86_actual_full_workspace_strict_pass' if good else 'R86_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':history,'profiles':profiles,'strict':strict,'conditional_clippy_diagnostic':diagnostic,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles. Separate GPU/WASM/Studio/game workspaces excluded. Each previous package-qualified named status retained exactly to admitted immutable R85 prior actual logs after five exact new integration targets (16 regular tests and one zero-test API compile target) removed and exact unchanged doc source anchor mapping. R85 actual scoped success and distinct overall Studio failure, R84/R83/R82 actual, R81 original/recovery and R80 historical strict failures retained; no rerun or waiver.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
