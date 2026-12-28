#!/usr/bin/env python3
"""R89 exact native workspace guard: actual independently admitted R88 and complete retained inventory."""
import argparse,collections,difflib,hashlib,io,json,os,pathlib,re,stat,subprocess,zipfile
if not __debug__: raise RuntimeError("strict native verifier assertions required")
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:{"bytes":len(b),"sha256":H(b)}

BASE='6ed7ff8397fcfb49ac061867947e83d28545a8fa';BASE_TREE='44542958b40ee8b7e568b28ce1d5b079bb2ef201'
TEST='d29ea6c8cb4e7d0fa2fc081531acb4771236a4a8';TEST_TREE='a138bd11f7e29c1367d6334f38cf85deaedae2f7'
PRE_FORMAT='6b340d4ee74f9d0097dcd62edd864ec7e601d2c7';PRE_FORMAT_TREE='3300cbbf66c3a91f10fef434c15ce70a05235cc8'
NORMALIZED='9daa6348d09721a5ddeb38f68c4fcae11f565c62';NORMALIZED_TREE='5c453b746fa07a1f0628af83652980dfc6c01550'
FORMAT_ORIGINAL_SHA='9a5ce94a58303ad4b2e736f61c4429ca00d861d564619d76bb981bf8f4f5f0e4';FORMAT_ROWS_SHA='87c3bab7998b65c0578de07bd76f4233a02dafbeb68a3c272b66542dbb553e37';FORMAT_SCOPE_ROWS_SHA='cb3a40b674b08ee5a2b0e1947aca726cfcfdd602b887fed39239b0a8ac8c263e'
FORMAT_SCOPE_COUNT='32';FORMAT_CHANGED='23';FORMAT_COMMAND_COUNT='15'
PRE_NATIVE_SHA='ad8299c1b36940782435a600c8f6bf84031ab2702007a851ce196a68762df742';CURRENT_NATIVE_SHA='49cb15c91594c005bfe7d4de65a59d33ee1b2d19dbcf048f09508e83313599d9'
PRE_NATIVE_COUNT=666;CURRENT_NATIVE_COUNT=666
PRIOR_NATIVE_TREE_SHA='95d9d253b75e0719669945b833253ae9fb263299ae75a69988d3311dff8adc3f';TEST_NATIVE_TREE_SHA='e8b9b524edc1eb5d6b338608e212f1de3ad848e071f204d9bfd7dc3fdc446470'
NATIVE_ROOTS=['Cargo.toml', 'Cargo.lock', 'crates/tria', 'crates/tria-animation', 'crates/tria-assets', 'crates/tria-audio', 'crates/tria-camera', 'crates/tria-extras', 'crates/tria-geometry', 'crates/tria-lod', 'crates/tria-math', 'crates/tria-particles', 'crates/tria-physics', 'crates/tria-render', 'crates/tria-scene', 'crates/tria-shader', 'crates/tria-shadows', 'crates/tria-splats', 'crates/tria-text']
PRIOR={'artifact': 18086185227, 'run': 52377253073, 'job': 162008341477, 'name': 'r88-full-native-corrected-proof', 'bytes': 112456, 'sha256': '5e25496598005c28d3e781c4b57707805cb1d261cb7422292cdcd15dda80bade', 'actual_product': 'e2c06144ba5352bed430f815bce0973006345aa9', 'actual_tree': '36abc6cbb59cd410586a1f6a809098649fa220cb', 'actual_helper': '44e23bd721e1e9dd9578a0c2d0895a7533cb1622', 'actual_helper_tree': '031474fa085d806eedce17b42dcce85c9126361a', 'independent_actual_receipt_bytes': 1244654, 'independent_actual_receipt_sha256': '10dc8ce36755169cd33c0ee65f12f1baf9fdc09c83bb5e5c86e74ed4f33b22cb', 'compact_independent_receipt': {'bytes': 40987, 'sha256': '26a103a08d942b3ad651ca7f90a918476af7fa343ad25bb166e103da3f35e0e7'}, 'provider_log': {'bytes': 95493, 'sha256': 'fa67539d7dec01995238869354e8df88088fcb35c399f6c9245566c0b4b787cd'}, 'strict_original_provider_conclusion': 'success', 'whole_run_failure_preserved': 'fresh-Web GPU docs only; separate V2 fresh-Web recovery. Native actual success, no waiver.'}
PRIOR_CANONICAL='9bc53c643891dc846c5b9156ebcdeacf81f4782cb834274194d47c5086045f6e'
NEW_GROUPS={('tria', 'tests/r89_quaternion_rotation.rs'): {'r89_cycle', 'r89_negative_scaled_cycle', 'r89_negative_subnormal_y_half', 'r89_quarterish_x', 'r89_quarterish_z', 'r89_retained_finite_rotation_words', 'r89_retained_overflow_unresolved_and_invalid_denials', 'r89_x_half', 'r89_z_half'}, ('tria-geometry', 'tests/r89_pcd_export.rs'): {'r89_pcd_export_native_exact_250000_boundary', 'r89_pcd_export_native_typed_loss_and_caps', 'r89_pcd_export_native_wire_roundtrip_and_lattice'}, ('tria-geometry', 'tests/r89_pcd_export_controls.rs'): {'r89_pcd_export_native_existing_import_wire', 'r89_pcd_export_native_existing_mesh_exports'}, ('tria-render', 'tests/r89_iridescence_map_api.rs'): set(), ('tria-render', 'tests/r89_iridescence_map_legacy.rs'): {'r89_legacy_iridescence_scalar_and_baked_controls'}, ('tria-render', 'tests/r89_iridescence_map_desired.rs'): {'r89_desired_iridescence_maps_and_atomic_admission'}}
SUPPORT_FILES={'crates/tria-geometry/tests/r89_pcd_export_support/mod.rs', 'crates/tria-render/tests/r89_iridescence_map_support/mod.rs'}
PRODUCT_ADDED={'crates/tria-render/src/iridescence_map.rs'}
COUNT_OLD=(1772,0,13,393)
# Derived from six exact frozen integration targets and their literal names.
COUNT_NEW=(COUNT_OLD[0]+sum(map(len,NEW_GROUPS.values())),0,COUNT_OLD[2],COUNT_OLD[3]+len(NEW_GROUPS))
PACKAGES_OLD={'tria': [397, 0, 1, 74], 'tria-animation': [50, 0, 0, 17], 'tria-assets': [215, 0, 0, 30], 'tria-audio': [4, 0, 0, 2], 'tria-camera': [42, 0, 0, 9], 'tria-extras': [9, 0, 0, 2], 'tria-geometry': [284, 0, 0, 47], 'tria-lod': [4, 0, 0, 2], 'tria-math': [21, 0, 0, 3], 'tria-particles': [5, 0, 0, 2], 'tria-physics': [312, 0, 5, 65], 'tria-render': [361, 0, 7, 122], 'tria-scene': [32, 0, 0, 7], 'tria-shader': [7, 0, 0, 2], 'tria-shadows': [3, 0, 0, 2], 'tria-splats': [23, 0, 0, 5], 'tria-text': [3, 0, 0, 2]}
PACKAGES={n:list(v)for n,v in PACKAGES_OLD.items()}
for (package,_),names in NEW_GROUPS.items():
 PACKAGES[package][0]+=len(names);PACKAGES[package][3]+=1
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
 return subprocess.check_output(['git','-C',str(repo),*args],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def parents(repo,commit):
 header=git(repo,'cat-file','-p',commit).split(b'\n\n',1)[0].decode().splitlines()
 return [row[7:] for row in header if row.startswith('parent ')]
def bind(repo,product):
 assert all(re.fullmatch('[0-9a-f]{40}',x or '') for x in (TEST,TEST_TREE,PRE_FORMAT,PRE_FORMAT_TREE,NORMALIZED,NORMALIZED_TREE))
 assert all(re.fullmatch('[0-9a-f]{64}',x or '') for x in (FORMAT_ORIGINAL_SHA,FORMAT_ROWS_SHA,FORMAT_SCOPE_ROWS_SHA,PRE_NATIVE_SHA,CURRENT_NATIVE_SHA))
 assert product==NORMALIZED and git(repo,'rev-parse',BASE+'^{tree}',TEST+'^{tree}',PRE_FORMAT+'^{tree}',product+'^{tree}').decode().splitlines()==[BASE_TREE,TEST_TREE,PRE_FORMAT_TREE,NORMALIZED_TREE]
 assert parents(repo,TEST)==[BASE] and parents(repo,PRE_FORMAT)==[TEST] and parents(repo,product)==[PRE_FORMAT]
 assert parents(repo,BASE)==['e5ab42d05b891e39f356ba754d6b190f7b034cad','aff6149f15696ff7de9cc491631e2f5c52589843']
 chain=[]
 for c,t,n,sha in [(BASE,BASE_TREE,657,PRIOR_NATIVE_TREE_SHA),(TEST,TEST_TREE,665,TEST_NATIVE_TREE_SHA),(PRE_FORMAT,PRE_FORMAT_TREE,PRE_NATIVE_COUNT,PRE_NATIVE_SHA),(product,NORMALIZED_TREE,CURRENT_NATIVE_COUNT,CURRENT_NATIVE_SHA)]:
  b=git(repo,'ls-tree','-r',c,'--',*NATIVE_ROOTS);assert len(b.splitlines())==n and H(b)==sha
  chain.append(dict(commit=c,tree=t,native_inventory_entries=n,native_inventory_sha256=sha))
 additions={f'crates/{pkg}/{test}' for pkg,test in NEW_GROUPS}|SUPPORT_FILES
 assert len(additions)==8 and set(git(repo,'diff','--name-only','--diff-filter=A',BASE,TEST,'--',*NATIVE_ROOTS).decode().splitlines())==additions
 assert not git(repo,'diff','--name-only','--diff-filter=DMR',BASE,TEST,'--',*NATIVE_ROOTS)
 for (pkg,test),names in NEW_GROUPS.items():
  source=git(repo,'show',TEST+':crates/'+pkg+'/'+test).decode()
  assert set(re.findall(r'(?m)^#\[test\]\s*\nfn (\w+)\s*\(',source))==names and source.count('#[test]')==len(names) and '#[ignore' not in source
 assert set(git(repo,'diff','--name-only','--diff-filter=A',TEST,PRE_FORMAT,'--',*NATIVE_ROOTS).decode().splitlines())==PRODUCT_ADDED
 assert not git(repo,'diff','--name-only','--diff-filter=DR',TEST,PRE_FORMAT,'--',*NATIVE_ROOTS)
 assert set(git(repo,'diff','--name-only','--diff-filter=A',BASE,product,'--',*NATIVE_ROOTS).decode().splitlines())==additions|PRODUCT_ADDED
 assert not git(repo,'diff','--name-only','--diff-filter=ADR',PRE_FORMAT,product,'--',*NATIVE_ROOTS)
 assert git(repo,'rev-parse',PRIOR['actual_helper']+'^{tree}',PRIOR['actual_product']+'^{tree}').decode().splitlines()==[PRIOR['actual_helper_tree'],PRIOR['actual_tree']]
 assert parents(repo,PRIOR['actual_helper'])==[PRIOR['actual_product']]
 assert git(repo,'ls-tree','-r',PRIOR['actual_product'],'--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',BASE,'--',*NATIVE_ROOTS)
 return {'product':product,'product_tree':NORMALIZED_TREE,'preformat_product':PRE_FORMAT,'preformat_tree':PRE_FORMAT_TREE,'actual_formatter_original_sha256':FORMAT_ORIGINAL_SHA,'actual_formatter_rows_sha256':FORMAT_ROWS_SHA,'actual_formatter_scope_rows_sha256':FORMAT_SCOPE_ROWS_SHA,'test_only':TEST,'test_only_tree':TEST_TREE,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'source_chain':chain,'prior_native_inventory_entries':657,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA,'test_native_inventory_entries':665,'test_native_inventory_sha256':TEST_NATIVE_TREE_SHA,'current_native_inventory_entries':CURRENT_NATIVE_COUNT,'current_native_inventory_sha256':CURRENT_NATIVE_SHA,'prior_actual_product_and_accepted_main_native_source_exact':True}

def source_pin(repo,expected_helper,pins):
 identity=bind(repo,pins['product']);assert identity==pins;product=identity['product']
 # bind() verifies the complete raw immutable parent chain and every tree.
 # Use the helper's raw parent too; shallow-restored direct Git objects may
 # hide ancestry from shorthand HEAD~N even when each exact object is present.
 assert git(repo,'rev-parse','HEAD').decode().strip()==expected_helper
 assert parents(repo,expected_helper)==[product]
 assert parents(repo,'HEAD')==[product] and not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 diff=git(repo,'diff','--name-status',product,'HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r89-','scripts/r89-','scripts/verify-r88-'))) for x in diff)
 assert git(repo,'show','HEAD:AGENTS.md')==git(repo,'show',product+':AGENTS.md')
 fmt_raw=(repo/'scripts/r89-full-native/formatter-receipt.json').read_bytes()
 rows_raw=(repo/'scripts/r89-corrected-root/formatter-rows.json').read_bytes()
 assert H(fmt_raw)==FORMAT_ROWS_SHA and H(rows_raw)==FORMAT_SCOPE_ROWS_SHA
 actual=json.loads(fmt_raw);rows=json.loads(rows_raw)
 assert actual['preformat']==PRE_FORMAT and actual['tree']==PRE_FORMAT_TREE and actual['base']==BASE
 assert actual['changed']==int(FORMAT_CHANGED) and len(actual['rows'])==len(rows)==int(FORMAT_SCOPE_COUNT) and len(actual['commands'])==int(FORMAT_COMMAND_COUNT)
 assert all(x['status']==0 for x in actual['commands'])
 actual_rows={x['path']:x for x in actual['rows']};assert len(actual_rows)==int(FORMAT_SCOPE_COUNT)
 for row in rows:
  assert {k:v for k,v in row.items() if k not in ('before_blob','after_blob')}==actual_rows[row['path']]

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
def ignored_reasons(raw,groups):
 names={n:(g['package'],g['source'],g['subgroup'],n)for g in groups for n,status in g['named']if status=='ignored'}
 lines=re.findall(r'(?m)^test (.+?) \.\.\. ignored([^\n]*)$',raw.decode())
 assert len(lines)==len(names)==13 and set(n for n,_ in lines)==set(names)
 return [{'key':list(names[n]),'reason':reason}for n,reason in sorted(lines)]

def historical(root):
 # Compact exact projection of the fully independently admitted R88 raw receipt.
 # The complete original is independently joined against every member below;
 # no prior engine execution or failure relabeling.
 b=(pathlib.Path(__file__).resolve().parent/'prior-r88-independent.json').read_bytes()
 assert R(b)==PRIOR['compact_independent_receipt']
 old=json.loads(b);assert old['schema']=='tria-r89-prior-r88-full-native-compact-v1'
 assert old['full_independent_receipt']=={'bytes':PRIOR['independent_actual_receipt_bytes'],'sha256':PRIOR['independent_actual_receipt_sha256']}
 assert old['provider']=={'archive':{'bytes':PRIOR['bytes'],'sha256':PRIOR['sha256']},'artifact':PRIOR['artifact'],'job':PRIOR['job'],'decoded_log':PRIOR['provider_log'],'run':PRIOR['run'],'terminal':'success'}
 assert all(old[k] is True for k in ('provider_log_exact_checkout_and_artifact','archive_crc_all_pass','full_independent_raw_named_join','independent_profile_equality','complete_prior_status_retention','no_provider_or_runtime'))
 assert old['strict_log_exits']=={n:0 for n in ('lineage','versions','fmt','clippy','debug','release','guard')}
 rows=sorted(root.iterdir());assert len(rows)==17 and all(p.is_file() and not p.is_symlink() for p in rows)
 files={p.name:p.read_bytes() for p in rows}
 assert {n:R(v) for n,v in files.items()}==old['archive_members']
 verified_manifest(files,old['archive_members']['manifest.json']['sha256'],16)
 for n in ('lineage','versions','fmt','clippy','debug','release','guard'):assert files[n+'.exit']==b'0\n',n
 assert files['fmt.log']==files['lineage.log']==files['guard.log']==b''
 assert files['versions.log'].decode()==old['versions']
 assert not any(n.startswith('clippy-keep-going') for n in files)
 lineage=json.loads(files['lineage.json']);assert lineage==old['lineage']
 assert (lineage['product'],lineage['product_tree'],lineage['actual_helper'],lineage['actual_helper_tree'])==(PRIOR['actual_product'],PRIOR['actual_tree'],PRIOR['actual_helper'],PRIOR['actual_helper_tree'])
 assert lineage['current_native_inventory_entries']==657 and lineage['current_native_inventory_sha256']==PRIOR_NATIVE_TREE_SHA
 assert R(files['receipt.json'])==old['current_strict_receipt']
 r=json.loads(files['receipt.json']);assert r['classification']=='R88_actual_full_workspace_strict_pass' and r['strict_all_actual_pass'] is True and r['conditional_clippy_diagnostic'] is None
 assert r['source']==lineage and r['historical_actual']==old['historical_actual'] and r['strict']==old['strict']
 for n in ('fmt','clippy'):assert r['strict'][n]=={'exit':0,**R(files[n+'.log'])}
 h=old['historical_actual']
 for artifact in (18069265593,18053128308,18042715696,18032631476,18002632744,17994841841):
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
  assert ignored_reasons(raw,groups)==old['ignoredReasons'][profile]
  profiles[profile]=groups
 assert old['ignoredReasons']['debug']==old['ignoredReasons']['release']
 assert sorted(profiles['debug'],key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(profiles['release'],key=lambda g:(g['package'],g['source'],g['subgroup']))
 return profiles,dict(PRIOR,package_qualified_named_sha256=PRIOR_CANONICAL,downloaded_members_exact=True,prior_exits_all_actual_zero=True,archive_crc_members_independently_admitted=17,prior_historical_actual=old['historical_actual'],no_engine_rerun=True,prior_ignored_reasons=old['ignoredReasons'])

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
  assert old_anchor==137 and old.index(anchor[1])==old.index(anchor[0])+1 and new.index(anchor[1])==new.index(anchor[0])+1
  previous=line-(new_anchor-old_anchor)
  assert previous in (246,307),('included AGENTS doctest anchor',line,previous)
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
  record=retained(groups,r,product,prior[profile]);assert ignored_reasons(raw,groups)==history['prior_ignored_reasons'][profile]
  profiles[profile]={'passed':COUNT_NEW[0],'failed':COUNT_NEW[1],'ignored':COUNT_NEW[2],'groups':COUNT_NEW[3],'filtered':0,'logBytes':len(raw),'sha256':H(raw),'canonical_full_named_sha256':canonical(groups),'packages':per,**record}
 assert profiles['debug']['canonical_full_named_sha256']==profiles['release']['canonical_full_named_sha256']
 strict={n:{'exit':int((e/f'{n}.exit').read_text()),'bytes':(e/f'{n}.log').stat().st_size,'sha256':H((e/f'{n}.log').read_bytes())} for n in ('fmt','clippy')};good=all(row['exit']==0 for row in strict.values())
 if strict['fmt']['exit']==0:assert strict['fmt']['bytes']==0
 diagnostic=None
 if strict['clippy']['exit']!=0:
  q=e/'clippy-keep-going.log';ex=e/'clippy-keep-going.exit';assert q.is_file() and ex.is_file()
  diagnostic={'command':'cargo clippy --locked --workspace --all-features --all-targets --keep-going -- -D warnings','exit':int(ex.read_text()),'bytes':q.stat().st_size,'sha256':H(q.read_bytes()),'not_used_to_determine_strict_success':True}
 else:assert not (e/'clippy-keep-going.log').exists() and not (e/'clippy-keep-going.exit').exists()
 result={'classification':'R89_actual_full_workspace_strict_pass' if good else 'R89_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':history,'profiles':profiles,'strict':strict,'conditional_clippy_diagnostic':diagnostic,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles. Separate GPU/WASM/Studio/game workspaces excluded. Each prior package-qualified name/status and 13 ignore reasons retained exactly; only six exact new integration targets (16 regular tests and one zero-test API compile target), and unchanged doc anchors mapped. R88 original corrected whole-run fresh-Web failure and separate recovery, native actual scoped success, prior R87/R86/R85/R84/R83/R82 and R81/R80 exact failure/recovery chain preserved. No old engine rerun or waiver.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
