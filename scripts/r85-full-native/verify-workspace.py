#!/usr/bin/env python3
"""R85 exact native workspace guard: actual independently admitted R84 and complete retained inventory."""
import argparse,collections,difflib,hashlib,io,json,pathlib,re,stat,subprocess,zipfile
if not __debug__: raise RuntimeError("strict native verifier assertions required")
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:{"bytes":len(b),"sha256":H(b)}
BASE='457442ffcc8a72b912d4af3f8e7e06dae65bce15';BASE_TREE='1655d5948d62fb8326de259f311009637efb0588'
OLD_TEST='d4a97a71d3aaa5f911c4e623ef005029332725a1';OLD_TEST_TREE='3bc3f66da7b0ac0abd646fcc685ae059e9917091'
TEST='e00dd0023de51a1d83e3312cd6192a28834837be';TEST_TREE='417aad37655f39eddec0a234da9860e6936208c7'
PRE_FORMAT='e9b6f91d554ab22b00fb6ad5c50f388f8f7a118c';PRE_FORMAT_TREE='e707d4afac9db2af8e5086febde669b8e310994c'
NORMALIZED='80863cc3e589a73a95315fab0b5e708a4095ed23';NORMALIZED_TREE='a7bc42b0de77e129a7faee25ae201b96f87d50ab'
FORMAT_ORIGINAL_SHA='53e67c7247ec5b5edeff57623ddd53ec072bc16518c5b26512ffa289cf53be35';FORMAT_ROWS_SHA='0ee79283bd2a0d7317805867b913c4a65d202a11a9a216fa2d9e1f6bbd2ad776';FORMAT_SCOPE_ROWS_SHA='add8aa52dcd7a61a26fa62f53b8cee5cbf17c5a618c51ad7dd97424a5fe64a7e'
PRE_NATIVE_SHA='131f01fa65ba92593380abb3ee33579a7f1b54c21cb8ade247535aef74c9f253';CURRENT_NATIVE_SHA='3dbc3373cdca54cf579a80afdfccb2e45d1e878658648a3b974ce29d0f44a802'
PRE_NATIVE_COUNT=636;CURRENT_NATIVE_COUNT=636
PRIOR_NATIVE_TREE_SHA='488f6e3e0e18729a3a60ad47212142dad95faa5e77b19c011ed7b18ddfad65fd';OLD_TEST_NATIVE_TREE_SHA='990f1f05420da5c916e33e5496a76a52145f8b3e12a17c53b161397834ed0875';TEST_NATIVE_TREE_SHA='d49e44a57cabaf71df0aa43d0109a5190b873d68ef5e9d228e25fa6437deee40'
NATIVE_ROOTS=['Cargo.toml', 'Cargo.lock', 'crates/tria', 'crates/tria-animation', 'crates/tria-assets', 'crates/tria-audio', 'crates/tria-camera', 'crates/tria-extras', 'crates/tria-geometry', 'crates/tria-lod', 'crates/tria-math', 'crates/tria-particles', 'crates/tria-physics', 'crates/tria-render', 'crates/tria-scene', 'crates/tria-shader', 'crates/tria-shadows', 'crates/tria-splats', 'crates/tria-text']
PRIOR={'artifact':18032631476,'run':52250456216,'job':161580292670,'name':'r84-full-native-corrected-proof','bytes':107687,'sha256':'11be71d6065f7c7fc436ad356d426ac8c02e1f293594265694cba788782b069e','actual_product':'482d53d408cb14264d4c13002472ff3fbb190a06','actual_tree':'e81ebc4cdd71357f87b2dcc2f0272f2741d2d6d3','actual_helper':'e5bec7c513a3902d3ecabe4c21dc0f1f93d247de','actual_helper_tree':'b188f2b33fbaaf918b017c0da92a058902c4fb8d','independent_actual_receipt_bytes':26794,'independent_actual_receipt_sha256':'a65727756783b995a46232732f8a0ca338b0c7bb3bd878288b9f36ca5fab0b44','provider_log':{'bytes':86556,'sha256':'348c2ed331a95675b5304040f76459c7a4c935a9ea07df18b072643dbc8d71e3'},'strict_original_provider_conclusion':'success'}
PRIOR_CANONICAL='33286eb8f3d8a12d4aacb57ff8273f046a6bb7f67740a507a7a3cfe037372070'
NEW_GROUPS={
 ('tria-geometry','tests/r85_convex_hull_grid_translation.rs'):{'r85_desired_cube_shift_x_2p22','r85_desired_cube_shift_x_2p23','r85_desired_cube_shift_negative_x_2p23','r85_desired_cube_shift_all_2p22','r85_desired_tiny_cube_shift_exact','r85_desired_huge_cube_shift_exact','r85_desired_tetra_shift_x_2p23','r85_desired_exact_shift_with_duplicates_and_interior','r85_prior_ordinary_and_far_admitted_solids','r85_prior_nonexact_grid_still_admitted_on_ordinary_path','r85_prior_lossy_grid_and_subtraction_stay_rejected','r85_prior_relative_degeneracy_and_invalid_geometry'},
 ('tria','tests/r85_obj_proper_crossing.rs'):{'r85_obj_crossing_axes_and_reversed_winding','r85_obj_crossing_late_continued_negative_references','r85_obj_crossing_facade_import','r85_obj_healthy_simple_collinear_and_endpoint_contact','r85_obj_healthy_sidecar_topology_and_wire','r85_obj_healthy_limits_finite_and_legacy_degeneracy'},
 ('tria-render','tests/r85_specular_map_legacy.rs'):{'r85_legacy_specular_scalar_and_baked_controls'},
 ('tria-render','tests/r85_specular_map_desired.rs'):{'r85_desired_specular_maps_and_atomic_admission'},
 ('tria-render','tests/r85_specular_map_api.rs'):set(),
}
SUPPORT_FILES={'crates/tria-render/tests/r85_specular_map_support/mod.rs'}
PRODUCT_ADDED={'crates/tria-render/src/specular_map.rs'}
COUNT_OLD=(1707,0,13,373)
# Forecast only until both actual complete current profiles.
COUNT_NEW=(1727,0,13,378)
PACKAGES_OLD={'tria': [370, 0, 1, 69], 'tria-animation': [50, 0, 0, 17], 'tria-assets': [215, 0, 0, 30], 'tria-audio': [4, 0, 0, 2], 'tria-camera': [42, 0, 0, 9], 'tria-extras': [9, 0, 0, 2], 'tria-geometry': [254, 0, 0, 44], 'tria-lod': [4, 0, 0, 2], 'tria-math': [21, 0, 0, 3], 'tria-particles': [5, 0, 0, 2], 'tria-physics': [312, 0, 5, 65], 'tria-render': [353, 0, 7, 110], 'tria-scene': [32, 0, 0, 7], 'tria-shader': [7, 0, 0, 2], 'tria-shadows': [3, 0, 0, 2], 'tria-splats': [23, 0, 0, 5], 'tria-text': [3, 0, 0, 2]}
PACKAGES={**PACKAGES_OLD,'tria':[376,0,1,70],'tria-geometry':[266,0,0,45],'tria-render':[355,0,7,113]}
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
 assert parents(repo,BASE)==['d47f6d9bacf63c297c522d0e72d538dd67d7a82f','aba61f1f56c8ffeb65a89cac0c5e45213e8f90fd']
 hull='crates/tria-geometry/tests/r85_convex_hull_grid_translation.rs';sdk='crates/tria-wasm/src/graph/r85_draw_surface_tests.rs'
 assert git(repo,'diff','--name-status',OLD_TEST,TEST).decode().splitlines()==['M\t'+hull,'M\t'+sdk]
 # Only the actual missing-doc warning plus the SDK qualification motivated
 # V2. Neither is a product or a new geometry-runtime admission.
 a=git(repo,'show',OLD_TEST+':'+hull);b=git(repo,'show',TEST+':'+hull)
 assert R(a)=={'bytes':13298,'sha256':'c2baf6345564232abdba3a9b23a84998d3d99b1aeaa4567b913530c75deb4af5'}
 assert R(b)=={'bytes':13301,'sha256':'fad593d9c62e116e8393762f9aa33ad5c9b405247eb7db89cca52c2a9c22065c'}
 a=a.splitlines(True);b=b.splitlines(True)
 assert len(a)==len(b)==328 and a[3:]==b[3:] and all(b[i]==b"//! "+a[i][3:] for i in range(3))
 assert H(b''.join(a[3:]))=='a5dc4755d73ee8c4618adb452fd1e0daf38c5ce078f030689b5b2dff77951a25'
 a=git(repo,'show',OLD_TEST+':'+sdk).splitlines(True);b=git(repo,'show',TEST+':'+sdk).splitlines(True)
 assert len(a)==len(b) and a[:33]==b[:33] and a[34:]==b[34:] and a[33].count(b'posed()')==1 and b[33]==a[33].replace(b'posed()',b'super::r85_draw_surface_controls::posed()')
 chain=[]
 for c,t,n,sha in [(BASE,BASE_TREE,629,PRIOR_NATIVE_TREE_SHA),(OLD_TEST,OLD_TEST_TREE,635,OLD_TEST_NATIVE_TREE_SHA),(TEST,TEST_TREE,635,TEST_NATIVE_TREE_SHA),(PRE_FORMAT,PRE_FORMAT_TREE,PRE_NATIVE_COUNT,PRE_NATIVE_SHA),(product,NORMALIZED_TREE,CURRENT_NATIVE_COUNT,CURRENT_NATIVE_SHA)]:
  b=git(repo,'ls-tree','-r',c,'--',*NATIVE_ROOTS);assert len(b.splitlines())==n and H(b)==sha
  chain.append(dict(commit=c,tree=t,native_inventory_entries=n,native_inventory_sha256=sha))
 additions={f'crates/{pkg}/{test}' for pkg,test in NEW_GROUPS}|SUPPORT_FILES
 assert len(additions)==6 and set(git(repo,'diff','--name-only','--diff-filter=A',BASE,TEST,'--',*NATIVE_ROOTS).decode().splitlines())==additions
 assert not git(repo,'diff','--name-only','--diff-filter=DMR',BASE,TEST,'--',*NATIVE_ROOTS)
 assert set(git(repo,'diff','--name-only','--diff-filter=A',TEST,PRE_FORMAT,'--',*NATIVE_ROOTS).decode().splitlines())==PRODUCT_ADDED
 assert set(git(repo,'diff','--name-only','--diff-filter=A',BASE,product,'--',*NATIVE_ROOTS).decode().splitlines())==additions|PRODUCT_ADDED
 assert not git(repo,'diff','--name-only','--diff-filter=ADR',PRE_FORMAT,product,'--',*NATIVE_ROOTS)
 assert git(repo,'ls-tree','-r',PRIOR['actual_product'],'--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',BASE,'--',*NATIVE_ROOTS)
 return {'product':product,'product_tree':NORMALIZED_TREE,'preformat_product':PRE_FORMAT,'preformat_tree':PRE_FORMAT_TREE,'actual_formatter_original_sha256':FORMAT_ORIGINAL_SHA,'actual_formatter_rows_sha256':FORMAT_ROWS_SHA,'actual_formatter_scope_rows_sha256':FORMAT_SCOPE_ROWS_SHA,'test_only':TEST,'test_only_tree':TEST_TREE,'prior_test_only':OLD_TEST,'prior_test_only_tree':OLD_TEST_TREE,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'source_chain':chain,'prior_native_inventory_entries':629,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA,'test_native_inventory_entries':635,'test_native_inventory_sha256':TEST_NATIVE_TREE_SHA,'current_native_inventory_entries':CURRENT_NATIVE_COUNT,'current_native_inventory_sha256':CURRENT_NATIVE_SHA,'v1_v2_two_exact_fixture_repairs':True}

def source_pin(repo,expected_helper,pins):
 identity=bind(repo,pins['product']);assert identity==pins;product=identity['product']
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}','HEAD~4','HEAD~4^{tree}').decode().splitlines()==[expected_helper,product,NORMALIZED_TREE,PRE_FORMAT,PRE_FORMAT_TREE,TEST,TEST_TREE,BASE,BASE_TREE]
 assert parents(repo,'HEAD')==[product] and not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r85-','scripts/r85-','scripts/verify-r85-'))) for x in diff)
 assert git(repo,'show','HEAD:AGENTS.md')==git(repo,'show',product+':AGENTS.md')
 assert H((repo/'scripts/r85-root-corrected/rows.json').read_bytes())==FORMAT_ROWS_SHA
 assert H((repo/'scripts/r85-root-corrected/scope-rows.json').read_bytes())==FORMAT_SCOPE_ROWS_SHA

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
 # Exact R84 actual independent receipt pins every original member and all
 # nested R83/R82/R81 recovery and R80 V1/V2 strict failures, without replaying
 # any historical native engine or silently relabeling a failed gate.
 b=(pathlib.Path(__file__).resolve().parent/'prior-r84-independent.json').read_bytes()
 assert R(b)=={'bytes':PRIOR['independent_actual_receipt_bytes'],'sha256':PRIOR['independent_actual_receipt_sha256']}
 old=json.loads(b);assert old['classification']=='R84_independent_exact_actual_full_native_PASS'
 assert old['provider']=={'archive':{'bytes':PRIOR['bytes'],'sha256':PRIOR['sha256']},'artifact':PRIOR['artifact'],'conclusion':'success','job':PRIOR['job'],'log':PRIOR['provider_log'],'run':PRIOR['run']}
 assert old['no_native_runtime_rerun'] and old['no_provider_retrieval']
 assert old['provider_log']['actual_full_runner_and_artifact_upload_visible'] and old['provider_log']['exact_checkout_and_root_guard'] and old['provider_log']['final_outer_zip_upload_exact'] and old['provider_log']['prior_immutable_artifact_download_verified'] and not old['provider_log']['actual_error_lines']
 rows=sorted(root.iterdir());assert len(rows)==17 and all(p.is_file() and not p.is_symlink() for p in rows)
 files={p.name:p.read_bytes() for p in rows}
 am=old['archive_manifest'];assert am['members']==17 and am['manifest_entries']==16 and am['crc_all_pass'] and {n:R(v) for n,v in files.items()}==am['all_member_pins']
 verified_manifest(files,am['all_member_pins']['manifest.json']['sha256'],16)
 for n in ('lineage','versions','fmt','clippy','debug','release','guard'):assert files[n+'.exit']==b'0\n',n
 assert files['fmt.log']==files['lineage.log']==files['guard.log']==b''
 assert not any(n.startswith('clippy-keep-going') for n in files)
 lineage=json.loads(files['lineage.json']);assert lineage==old['source']
 assert (lineage['product'],lineage['product_tree'],lineage['actual_helper'],lineage['actual_helper_tree'])==(PRIOR['actual_product'],PRIOR['actual_tree'],PRIOR['actual_helper'],PRIOR['actual_helper_tree'])
 assert lineage['current_native_inventory_entries']==629 and lineage['current_native_inventory_sha256']==PRIOR_NATIVE_TREE_SHA
 assert R(files['receipt.json'])==old['actual_current_receipt_replay']
 r=json.loads(files['receipt.json']);assert r['classification']=='R84_actual_full_workspace_strict_pass' and r['strict_all_actual_pass'] is True and r['conditional_clippy_diagnostic'] is old['conditional_clippy_diagnostic'] is None
 assert r['source']==lineage and r['historical_actual']==old['prior_exact_origin']
 assert r['strict']==old['strict']
 for n in ('fmt','clippy'):assert r['strict'][n]=={'exit':0,**R(files[n+'.log'])}
 h=old['prior_exact_origin'];assert h['artifact']==18002632744 and h['downloaded_members_exact'] and h['prior_exits_all_actual_zero']
 linked=h['prior_historical_actual'];assert linked['artifact']==17994841841 and linked['downloaded_members_exact'] and linked['prior_exits_all_actual_zero']
 linked=linked['prior_historical_actual'];assert linked['artifact']==17985509720 and linked['original_provider_failure_preserved'] and linked['original_provider_guard_exit']==1 and linked['repaired_hosted_guard_exit']==0 and linked['no_gate_waiver']
 for n in ('historical_failed_strict_V1','historical_failed_strict_V2'):
  assert linked[n]['strict_clippy_exit']==101 and linked[n]['strict_pass'] is False
 profiles={}
 for profile in ('debug','release'):
  raw=files[profile+'.log'];groups=parse(raw);assert totals(groups)==COUNT_OLD and canonical(groups)==PRIOR_CANONICAL and packages(groups)==PACKAGES_OLD
  expected=old['profiles'][profile];assert expected['actual_raw']==R(raw) and expected['actual_counts']==list(COUNT_OLD) and expected['actual_canonical']==PRIOR_CANONICAL and expected['packages']==PACKAGES_OLD
  record=r['profiles'][profile];assert (record['passed'],record['failed'],record['ignored'],record['groups'])==COUNT_OLD and record['sha256']==H(raw) and record['canonical_full_named_sha256']==PRIOR_CANONICAL and record['packages']==PACKAGES_OLD
  assert expected['retention']=={k:record[k] for k in ('new_groups','retained_canonical_sha256','verified_doc_anchor_shifts')}
  profiles[profile]=groups
 assert sorted(profiles['debug'],key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(profiles['release'],key=lambda g:(g['package'],g['source'],g['subgroup']))
 return profiles,dict(PRIOR,package_qualified_named_sha256=PRIOR_CANONICAL,downloaded_members_exact=True,prior_exits_all_actual_zero=True,archive_crc_members_independently_admitted=17,prior_historical_actual=h,no_engine_rerun=True)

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
  assert old_anchor==132 and old.index(anchor[1])==old.index(anchor[0])+1 and new.index(anchor[1])==new.index(anchor[0])+1
  previous=line-(new_anchor-old_anchor)
  assert previous in (241,302),('included AGENTS doctest anchor',line,previous)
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
 result={'classification':'R85_actual_full_workspace_strict_pass' if good else 'R85_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':history,'profiles':profiles,'strict':strict,'conditional_clippy_diagnostic':diagnostic,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles. Separate GPU/WASM/Studio/game workspaces excluded. Each previous package-qualified named status retained exactly to admitted immutable R83 prior actual logs after five exact new integration targets (20 regular tests and one zero-test API compile target) removed and exact unchanged doc source anchor mapping. R84 and R83 strict actual, their R82 actual and R81 original/recovery chain and R80 historical strict failures retained; no rerun or waiver.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
