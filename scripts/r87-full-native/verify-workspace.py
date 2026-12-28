#!/usr/bin/env python3
"""R87 exact native workspace guard: actual independently admitted R86 and complete retained inventory."""
import argparse,collections,difflib,hashlib,io,json,pathlib,re,stat,subprocess,zipfile
if not __debug__: raise RuntimeError("strict native verifier assertions required")
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:{"bytes":len(b),"sha256":H(b)}

BASE='92d12cbbfe4c77533b3a1467ae7dcac908418f69';BASE_TREE='713be7e1139f384a3cbd9c2cfbd5a901301d721b'
TEST='29de6b10a490806515af308d08c1f45a199c6707';TEST_TREE='b8ec40f58e573b6f1b6355322b6727271290923e'
PRE_FORMAT='5cdc3cf1ace39147ec1f59d4e9f1fa9665a170c6';PRE_FORMAT_TREE='9b163aee1fb1d7e9a5399af7c0ddde6c9c80f68f'
NORMALIZED='b47e94abbf371909fa4b31fbca0af4d77284ee20';NORMALIZED_TREE='e139be0191c3f5f675a4f04228cb0d5d604c436a'
FORMAT_ORIGINAL_SHA='6aa5326413231d54345c9bb5a7cf8dbdc4079e61ede4fe79fe190ac13566da62';FORMAT_ROWS_SHA='972602a88ecf584bdb86ae3bd4505be714dde1014f006fcf7de3c2d3e4f8c39a';FORMAT_SCOPE_ROWS_SHA='ddc72f566864c122899484099e4512896dd3e9419a1685aaefc5987bd452844d'
PRE_NATIVE_SHA='33934bae5a6f0e580676d48a6db3ec264699831c289bc2b20de68ab16cf98bb5';CURRENT_NATIVE_SHA='74cacfc553f0ee6fa7d6eb7ee974dca2d9a9778ade4418369234b7df2c77befc'
PRE_NATIVE_COUNT=650;CURRENT_NATIVE_COUNT=650
PRIOR_NATIVE_TREE_SHA='921eadf93463d8df3264801fef402b6ec05de5a5f50091102f6b630394702732';TEST_NATIVE_TREE_SHA='de777967726de55442bd93420bf5e756f9495d78e70e349dd1cc981e3dee5614'
NATIVE_ROOTS=['Cargo.toml', 'Cargo.lock', 'crates/tria', 'crates/tria-animation', 'crates/tria-assets', 'crates/tria-audio', 'crates/tria-camera', 'crates/tria-extras', 'crates/tria-geometry', 'crates/tria-lod', 'crates/tria-math', 'crates/tria-particles', 'crates/tria-physics', 'crates/tria-render', 'crates/tria-scene', 'crates/tria-shader', 'crates/tria-shadows', 'crates/tria-splats', 'crates/tria-text']
PRIOR={'artifact':18053128308,'run':52303935266,'job':161757419867,'name':'r86-full-native-corrected-proof','bytes':110408,'sha256':'98324adeeca25e4f80cb172a8dc3b64b5644921e1b819463c80bc98f4a7cec53','actual_product':'bc802e78a9ed8dee4db80cac616c31d847eb4355','actual_tree':'abecdbf5c032a81491cd16e432d6b3d6de65e1ce','actual_helper':'29b906427cafdbadddf203823f1cca3564ca1c6e','actual_helper_tree':'c19d65f017b452aadfea589e0bf9e10443c1c8e9','independent_actual_receipt_bytes':33801,'independent_actual_receipt_sha256':'26c5a54cbb506eb51ea74634fb3a4315945703f9c5b808b5faa372996fedd401','provider_log':{'bytes':90215,'sha256':'34df0e7507a24434c972fd711ceb1269f0c7f016c6d430403ae562e4e4fb89f8'},'strict_original_provider_conclusion':'success'}
PRIOR_CANONICAL='e4f6dd455bb9cfe183141d12310939b04227da087235ec78c80f315de2cc75f9'
NEW_GROUPS={('tria-geometry', 'tests/r87_area_normal_residual.rs'): {'r87_desired_lost_axis_positive','r87_desired_lost_axis_negative','r87_desired_lost_tilt','r87_desired_lost_tilt_tiny','r87_desired_lost_tilt_huge','r87_prior_reordered_and_nonzero_retention','r87_prior_true_zero_and_uncertain_secondary_retention','r87_prior_dependent_stream_and_nontriangle_denials','r87_prior_empty_and_constructor_denials'}, ('tria', 'tests/r87_bmp24.rs'): {'r87_bmp24_legacy_controls','r87_bmp24_valid_owned_pixels','r87_bmp24_malformed_and_caps','r87_bmp24_mtl_stage_and_glb'}, ('tria-render', 'tests/r87_anisotropy_map_legacy.rs'): {'r87_legacy_anisotropy_scalar_and_baked_controls'}, ('tria-render', 'tests/r87_anisotropy_map_desired.rs'): {'r87_desired_anisotropy_maps_and_atomic_admission'}, ('tria-render', 'tests/r87_anisotropy_map_api.rs'): set()}
SUPPORT_FILES={'crates/tria-render/tests/r87_anisotropy_map_support/mod.rs'}
PRODUCT_ADDED={'crates/tria-render/src/anisotropy_map.rs'}
COUNT_OLD=(1743,0,13,383)
# Forecast only until both actual complete current profiles.
COUNT_NEW=(1758,0,13,388)
PACKAGES_OLD={'tria':[381,0,1,71],'tria-animation':[50,0,0,17],'tria-assets':[215,0,0,30],'tria-audio':[4,0,0,2],'tria-camera':[42,0,0,9],'tria-extras':[9,0,0,2],'tria-geometry':[275,0,0,46],'tria-lod':[4,0,0,2],'tria-math':[21,0,0,3],'tria-particles':[5,0,0,2],'tria-physics':[312,0,5,65],'tria-render':[357,0,7,116],'tria-scene':[32,0,0,7],'tria-shader':[7,0,0,2],'tria-shadows':[3,0,0,2],'tria-splats':[23,0,0,5],'tria-text':[3,0,0,2]}
PACKAGES={'tria':[385,0,1,72],'tria-animation':[50,0,0,17],'tria-assets':[215,0,0,30],'tria-audio':[4,0,0,2],'tria-camera':[42,0,0,9],'tria-extras':[9,0,0,2],'tria-geometry':[284,0,0,47],'tria-lod':[4,0,0,2],'tria-math':[21,0,0,3],'tria-particles':[5,0,0,2],'tria-physics':[312,0,5,65],'tria-render':[359,0,7,119],'tria-scene':[32,0,0,7],'tria-shader':[7,0,0,2],'tria-shadows':[3,0,0,2],'tria-splats':[23,0,0,5],'tria-text':[3,0,0,2]}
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
 assert product==NORMALIZED and git(repo,'rev-parse',BASE+'^{tree}',TEST+'^{tree}',PRE_FORMAT+'^{tree}',product+'^{tree}').decode().splitlines()==[BASE_TREE,TEST_TREE,PRE_FORMAT_TREE,NORMALIZED_TREE]
 assert parents(repo,TEST)==[BASE] and parents(repo,PRE_FORMAT)==[TEST] and parents(repo,product)==[PRE_FORMAT]
 assert parents(repo,BASE)==['3f928c115d7b200ce60cceada805025ab216a18b','dbd7a29f7722ca16372fae38300ad6821f827c73']
 chain=[]
 for c,t,n,sha in [(BASE,BASE_TREE,643,PRIOR_NATIVE_TREE_SHA),(TEST,TEST_TREE,649,TEST_NATIVE_TREE_SHA),(PRE_FORMAT,PRE_FORMAT_TREE,PRE_NATIVE_COUNT,PRE_NATIVE_SHA),(product,NORMALIZED_TREE,CURRENT_NATIVE_COUNT,CURRENT_NATIVE_SHA)]:
  b=git(repo,'ls-tree','-r',c,'--',*NATIVE_ROOTS);assert len(b.splitlines())==n and H(b)==sha
  chain.append(dict(commit=c,tree=t,native_inventory_entries=n,native_inventory_sha256=sha))
 additions={f'crates/{pkg}/{test}' for pkg,test in NEW_GROUPS}|SUPPORT_FILES
 assert len(additions)==6 and set(git(repo,'diff','--name-only','--diff-filter=A',BASE,TEST,'--',*NATIVE_ROOTS).decode().splitlines())==additions
 assert not git(repo,'diff','--name-only','--diff-filter=DMR',BASE,TEST,'--',*NATIVE_ROOTS)
 assert set(git(repo,'diff','--name-only','--diff-filter=A',TEST,PRE_FORMAT,'--',*NATIVE_ROOTS).decode().splitlines())==PRODUCT_ADDED
 assert not git(repo,'diff','--name-only','--diff-filter=DR',TEST,PRE_FORMAT,'--',*NATIVE_ROOTS)
 assert set(git(repo,'diff','--name-only','--diff-filter=A',BASE,product,'--',*NATIVE_ROOTS).decode().splitlines())==additions|PRODUCT_ADDED
 assert not git(repo,'diff','--name-only','--diff-filter=ADR',PRE_FORMAT,product,'--',*NATIVE_ROOTS)
 assert git(repo,'rev-parse',PRIOR['actual_helper']+'^{tree}',PRIOR['actual_product']+'^{tree}').decode().splitlines()==[PRIOR['actual_helper_tree'],PRIOR['actual_tree']]
 assert parents(repo,PRIOR['actual_helper'])==[PRIOR['actual_product']]
 assert git(repo,'ls-tree','-r',PRIOR['actual_product'],'--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',BASE,'--',*NATIVE_ROOTS)
 return {'product':product,'product_tree':NORMALIZED_TREE,'preformat_product':PRE_FORMAT,'preformat_tree':PRE_FORMAT_TREE,'actual_formatter_original_sha256':FORMAT_ORIGINAL_SHA,'actual_formatter_rows_sha256':FORMAT_ROWS_SHA,'actual_formatter_scope_rows_sha256':FORMAT_SCOPE_ROWS_SHA,'test_only':TEST,'test_only_tree':TEST_TREE,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'source_chain':chain,'prior_native_inventory_entries':643,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA,'test_native_inventory_entries':649,'test_native_inventory_sha256':TEST_NATIVE_TREE_SHA,'current_native_inventory_entries':CURRENT_NATIVE_COUNT,'current_native_inventory_sha256':CURRENT_NATIVE_SHA,'prior_actual_product_and_accepted_main_native_source_exact':True}

def source_pin(repo,expected_helper,pins):
 identity=bind(repo,pins['product']);assert identity==pins;product=identity['product']
 # bind() verifies the complete raw immutable parent chain and every tree.
 # Use the helper's raw parent too; shallow-restored direct Git objects may
 # hide ancestry from shorthand HEAD~N even when each exact object is present.
 assert git(repo,'rev-parse','HEAD').decode().strip()==expected_helper
 assert parents(repo,expected_helper)==[product]
 assert parents(repo,'HEAD')==[product] and not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r87-','scripts/r87-','scripts/verify-r86-'))) for x in diff)
 assert git(repo,'show','HEAD:AGENTS.md')==git(repo,'show',product+':AGENTS.md')
 fmt_raw=(repo/'scripts/r87-full-native/formatter-receipt.json').read_bytes()
 rows_raw=(repo/'scripts/r87-corrected-root/formatter-rows.json').read_bytes()
 assert H(fmt_raw)==FORMAT_ROWS_SHA and H(rows_raw)==FORMAT_SCOPE_ROWS_SHA
 actual=json.loads(fmt_raw);rows=json.loads(rows_raw)
 assert actual['preformat']==PRE_FORMAT and actual['tree']==PRE_FORMAT_TREE and actual['base']==BASE
 assert actual['changed']==16 and len(actual['rows'])==len(rows)==22 and len(actual['commands'])==15
 assert all(x['status']==0 for x in actual['commands'])
 actual_rows={x['path']:x for x in actual['rows']};assert len(actual_rows)==22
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
def historical(root):
 # Independently admitted actual R86 native scope. The distinct historical
 # recovery receipts remain literal, not rerun or relabeled in this proof.
 b=(pathlib.Path(__file__).resolve().parent/'prior-r86-independent.json').read_bytes()
 assert R(b)=={'bytes':PRIOR['independent_actual_receipt_bytes'],'sha256':PRIOR['independent_actual_receipt_sha256']}
 old=json.loads(b);assert old['classification']=='R86_independent_exact_actual_full_native_PASS'
 assert old['provider']=={'archive':{'bytes':PRIOR['bytes'],'sha256':PRIOR['sha256']},'artifact':PRIOR['artifact'],'conclusion':'success','job':PRIOR['job'],'log':PRIOR['provider_log'],'run':PRIOR['run']}
 assert old['no_native_runtime_rerun'] and old['no_provider_retrieval'] and old['actual_error_lines']==[]
 assert old['actual_runner_strict_exits']=={n:'0' for n in ('lineage','versions','fmt','clippy','debug','release','guard')}
 assert any('Artifact ID 18053128308' in k for k in old['provider_log_join']) and any('git checkout --progress --force '+PRIOR['actual_helper'] in k for k in old['provider_log_join'])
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
 assert lineage['current_native_inventory_entries']==643 and lineage['current_native_inventory_sha256']==PRIOR_NATIVE_TREE_SHA
 assert R(files['receipt.json'])==old['actual_current_receipt_replay']
 r=json.loads(files['receipt.json']);assert r['classification']=='R86_actual_full_workspace_strict_pass' and r['strict_all_actual_pass'] is True and r['conditional_clippy_diagnostic'] is old['conditional_clippy_diagnostic'] is None
 assert r['source']==lineage and r['historical_actual']==old['prior_exact_origin'] and r['strict']==old['strict']
 for n in ('fmt','clippy'):assert r['strict'][n]=={'exit':0,**R(files[n+'.log'])}
 h=old['prior_exact_origin']
 for artifact in (18042715696,18032631476,18002632744,17994841841):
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
  assert old_anchor==135 and old.index(anchor[1])==old.index(anchor[0])+1 and new.index(anchor[1])==new.index(anchor[0])+1
  previous=line-(new_anchor-old_anchor)
  assert previous in (244,305),('included AGENTS doctest anchor',line,previous)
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
 result={'classification':'R87_actual_full_workspace_strict_pass' if good else 'R87_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':history,'profiles':profiles,'strict':strict,'conditional_clippy_diagnostic':diagnostic,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles. Separate GPU/WASM/Studio/game workspaces excluded. Each previous package-qualified named status retained exactly to admitted immutable R86 prior actual logs after five exact new integration targets (15 regular tests and one zero-test API compile target) removed and exact unchanged doc source anchor mapping. R86 actual scoped success, R85 distinct historical Studio failure, R84/R83/R82 actual, R81 original/recovery and R80 historical strict failures retained; no rerun or waiver.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
