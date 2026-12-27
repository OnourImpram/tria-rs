#!/usr/bin/env python3
"""R83 exact native workspace guard: actual independently admitted R82 and complete retained inventory."""
import argparse,collections,difflib,hashlib,io,json,pathlib,re,stat,subprocess,zipfile
if not __debug__: raise RuntimeError("strict native verifier assertions required")
H=lambda b:hashlib.sha256(b).hexdigest()
R=lambda b:{"bytes":len(b),"sha256":H(b)}
BASE='db331d60c9483d7e58698197f5a393886e9b0063';BASE_TREE='29486d0027e82ad7bc3ec615d67f7d008941165d'
TEST='058af78723d7b598d5ed876f7de982ce379d6c7d';TEST_TREE='564061d55ce91c1477032f71eb716df5b9a01478'
PRE_FORMAT='f3bffa8812890556fa6767a7c21c59142d52a4ad';PRE_FORMAT_TREE='b80e9ff970b28fef8b74b79becd35b1ca447558f'
NORMALIZED='624705c0e96131b8117d25a51feb50e0daea99e0';NORMALIZED_TREE='b26290c5dead8919cee55ffe2a260fe6dbe3e156'
FORMAT_ORIGINAL_SHA='6a865bee22d1532c48f12615411d9205f23a90bd5e6a9a1ac29689f94d94c2d3';FORMAT_ROWS_SHA='056945fc9c78b136480c84f9a90505b2e73322378e9927f884a0286fa90b415f';FORMAT_SCOPE_ROWS_SHA='200945320db8b6c6afd0ff8e618ca1c4bcc683448b39becc487bc8d3176a7552'
PRE_NATIVE_SHA='63eae6dd7445e40f11081151f502e96127fa59b3d7e8b65228e15c2468a0f415';CURRENT_NATIVE_SHA='1e6c3846e7e98ce9dbba6a4ef68eded6f61eb919f4f45d3c80fdaac0fafae7e8'
PRE_NATIVE_COUNT=623;CURRENT_NATIVE_COUNT=623
PRIOR_NATIVE_TREE_SHA='2e8294a8de895049cfdad55063dce71a063856031d84c4b95f075bea0794c98e';TEST_NATIVE_TREE_SHA='1d20fb85f94e310c8b4810d1cfa8f60ae4893164714068796de15de126136b62'
NATIVE_ROOTS=['Cargo.toml', 'Cargo.lock', 'crates/tria', 'crates/tria-animation', 'crates/tria-assets', 'crates/tria-audio', 'crates/tria-camera', 'crates/tria-extras', 'crates/tria-geometry', 'crates/tria-lod', 'crates/tria-math', 'crates/tria-particles', 'crates/tria-physics', 'crates/tria-render', 'crates/tria-scene', 'crates/tria-shader', 'crates/tria-shadows', 'crates/tria-splats', 'crates/tria-text']
PRIOR={'artifact': 17994841841, 'run': 52156228436, 'job': 161278459466, 'name': 'r82-full-native-corrected-proof', 'bytes': 105532, 'sha256': 'd777819eff1707c5867865adfaf64e20ef10b55b6d5ac530d54f61edf7b0be82', 'actual_product': 'd8e98d87e031aa6bda0dd77aeb5b15f3f170039d', 'actual_tree': '7f6740e95f4bd45ee7795214e17cfb7eaaf7a7fc', 'actual_helper': 'f6778dce6a4d25df8c2e97c5cf4af5181e184fbe', 'actual_helper_tree': '09f61ab1c45afdaa780908aaab31f0d09d64ddab', 'independent_actual_receipt_bytes': 16350, 'independent_actual_receipt_sha256': '398859013763587fc2112b86e81fe4c27af79e76de81585574d471cd91e865dd', 'provider_log': {'bytes': 83621, 'sha256': 'd706349729a68ad5b49b63394df18a8b2412ad873eb80fbd1a2e31fe275a447b'}, 'strict_original_provider_conclusion': 'success'}
PRIOR_CANONICAL='a95d2239627666ccd8f705c7dd271153540db023ac31207a85e87115d465bbcd'
NEW_GROUPS={
 ('tria-geometry','tests/r83_ray_hit_face_normal.rs'):{'r83_desired_huge_forward','r83_desired_huge_reverse','r83_desired_sliver_forward','r83_desired_sliver_reverse','r83_desired_tilted_huge_forward','r83_desired_tilted_huge_reverse','r83_prior_face_fallback_and_winding','r83_prior_shading_precedes_fallback','r83_prior_shared_ties_and_denials'},
 ('tria-render','tests/r83_toon_gradient_legacy.rs'):{'r83_legacy_toon_gradient_authoring_and_ordinary_controls'},
 ('tria-render','tests/r83_toon_gradient_desired.rs'):{'r83_desired_toon_gradients_and_atomic_admission'},
 ('tria-render','tests/r83_toon_gradient_api.rs'):set(),
}
SUPPORT_FILES={'crates/tria-render/tests/r83_toon_gradient_support/mod.rs'}
PRODUCT_ADDED={'crates/tria-render/src/toon_gradient.rs'}
COUNT_OLD=(1683,0,13,365)
# Forecast only until actual current both complete profiles.
COUNT_NEW=(1694,0,13,369)
PACKAGES_OLD={'tria': [370, 0, 1, 69], 'tria-animation': [50, 0, 0, 17], 'tria-assets': [215, 0, 0, 30], 'tria-audio': [4, 0, 0, 2], 'tria-camera': [42, 0, 0, 9], 'tria-extras': [9, 0, 0, 2], 'tria-geometry': [245, 0, 0, 43], 'tria-lod': [4, 0, 0, 2], 'tria-math': [21, 0, 0, 3], 'tria-particles': [5, 0, 0, 2], 'tria-physics': [301, 0, 5, 64], 'tria-render': [349, 0, 7, 104], 'tria-scene': [32, 0, 0, 7], 'tria-shader': [7, 0, 0, 2], 'tria-shadows': [3, 0, 0, 2], 'tria-splats': [23, 0, 0, 5], 'tria-text': [3, 0, 0, 2]}
PACKAGES={'tria': [370, 0, 1, 69], 'tria-animation': [50, 0, 0, 17], 'tria-assets': [215, 0, 0, 30], 'tria-audio': [4, 0, 0, 2], 'tria-camera': [42, 0, 0, 9], 'tria-extras': [9, 0, 0, 2], 'tria-geometry': [254, 0, 0, 44], 'tria-lod': [4, 0, 0, 2], 'tria-math': [21, 0, 0, 3], 'tria-particles': [5, 0, 0, 2], 'tria-physics': [301, 0, 5, 64], 'tria-render': [351, 0, 7, 107], 'tria-scene': [32, 0, 0, 7], 'tria-shader': [7, 0, 0, 2], 'tria-shadows': [3, 0, 0, 2], 'tria-splats': [23, 0, 0, 5], 'tria-text': [3, 0, 0, 2]}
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
 assert parents(repo,BASE)==['a837d11f73cedea0d6efe2c257f95d4c05bf04f6','77d04aa654e35cb733afb3a7c5b55fb8a8035bc4']
 chain=[]
 for c,t,n,sha in [(BASE,BASE_TREE,617,PRIOR_NATIVE_TREE_SHA),(TEST,TEST_TREE,622,TEST_NATIVE_TREE_SHA),(PRE_FORMAT,PRE_FORMAT_TREE,PRE_NATIVE_COUNT,PRE_NATIVE_SHA),(product,NORMALIZED_TREE,CURRENT_NATIVE_COUNT,CURRENT_NATIVE_SHA)]:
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
 return {'product':product,'product_tree':NORMALIZED_TREE,'preformat_product':PRE_FORMAT,'preformat_tree':PRE_FORMAT_TREE,'actual_formatter_original_sha256':FORMAT_ORIGINAL_SHA,'actual_formatter_rows_sha256':FORMAT_ROWS_SHA,'actual_formatter_scope_rows_sha256':FORMAT_SCOPE_ROWS_SHA,'test_only':TEST,'test_only_tree':TEST_TREE,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'source_chain':chain,'prior_native_inventory_entries':617,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA,'test_native_inventory_entries':622,'test_native_inventory_sha256':TEST_NATIVE_TREE_SHA,'current_native_inventory_entries':CURRENT_NATIVE_COUNT,'current_native_inventory_sha256':CURRENT_NATIVE_SHA}

def source_pin(repo,expected_helper,pins):
 identity=bind(repo,pins['product']);assert identity==pins;product=identity['product']
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}','HEAD~4','HEAD~4^{tree}').decode().splitlines()==[expected_helper,product,NORMALIZED_TREE,PRE_FORMAT,PRE_FORMAT_TREE,TEST,TEST_TREE,BASE,BASE_TREE]
 assert parents(repo,'HEAD')==[product] and not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r83-','scripts/r83-','scripts/verify-r83-'))) for x in diff)
 assert git(repo,'show','HEAD:AGENTS.md')==git(repo,'show',product+':AGENTS.md')
 assert H((repo/'scripts/r83-root-corrected/rows.json').read_bytes())==FORMAT_ROWS_SHA
 assert H((repo/'scripts/r83-root-corrected/scope-rows.json').read_bytes())==FORMAT_SCOPE_ROWS_SHA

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
 # Exact already independently admitted R82 outer artifact member pins.
 # Its hosted strict receipt also preserves the immutable R81 recovery chain
 # and earlier true R80 strict failures. No older runtime or provider rerun.
 b=(pathlib.Path(__file__).resolve().parent/'prior-r82-independent.json').read_bytes()
 assert R(b)=={'bytes':PRIOR['independent_actual_receipt_bytes'],'sha256':PRIOR['independent_actual_receipt_sha256']}
 old=json.loads(b);assert old['classification']=='R82_independent_full_native_actual_PASS'
 assert old['archive']=={'bytes':PRIOR['bytes'],'sha256':PRIOR['sha256']}
 assert old['actual_provider_log']==PRIOR['provider_log']
 rows=sorted(root.iterdir());assert len(rows)==17 and all(p.is_file() and not p.is_symlink() for p in rows)
 files={p.name:p.read_bytes() for p in rows}
 assert {n:R(v) for n,v in files.items()}==old['members']
 verified_manifest(files,old['members']['manifest.json']['sha256'],16)
 for n in ('lineage','versions','fmt','clippy','debug','release','guard'):assert files[n+'.exit']==b'0\n',n
 assert files['fmt.log']==files['lineage.log']==b''
 assert not any(n.startswith('clippy-keep-going') for n in files)
 lineage=json.loads(files['lineage.json']);assert [lineage[k] for k in ('actual_helper','actual_helper_tree','product')]==old['source']
 assert (lineage['product'],lineage['product_tree'],lineage['actual_helper'],lineage['actual_helper_tree'])==(PRIOR['actual_product'],PRIOR['actual_tree'],PRIOR['actual_helper'],PRIOR['actual_helper_tree'])
 assert lineage['current_native_inventory_entries']==617 and lineage['current_native_inventory_sha256']==PRIOR_NATIVE_TREE_SHA
 assert R(files['receipt.json'])==old['current_receipt_byte_exact_replay']
 r=json.loads(files['receipt.json']);assert r['classification']=='R82_actual_full_workspace_strict_pass' and r['strict_all_actual_pass'] is True and r['conditional_clippy_diagnostic'] is None
 assert r['source']==lineage and r['historical_actual']==old['historical_actual']
 assert r['strict']==old['strict']
 for n in ('fmt','clippy'):assert r['strict'][n]=={'exit':0,**R(files[n+'.log'])}
 assert old['historical_actual']['original_provider_failure_preserved'] and old['historical_actual']['no_gate_waiver']
 for n in ('historical_failed_strict_V1','historical_failed_strict_V2'):
  assert old['historical_actual'][n]['strict_clippy_exit']==101 and old['historical_actual'][n]['strict_pass'] is False
 profiles={}
 for profile in ('debug','release'):
  raw=files[profile+'.log'];groups=parse(raw);assert totals(groups)==COUNT_OLD and canonical(groups)==PRIOR_CANONICAL and packages(groups)==PACKAGES_OLD
  expected=old['actual_profiles'][profile];assert expected['actual_raw']==R(raw) and expected['counts']==list(COUNT_OLD) and expected['canonical']==PRIOR_CANONICAL and expected['packages']==PACKAGES_OLD
  record=r['profiles'][profile];assert (record['passed'],record['failed'],record['ignored'],record['groups'])==COUNT_OLD and record['sha256']==H(raw) and record['canonical_full_named_sha256']==PRIOR_CANONICAL and record['packages']==PACKAGES_OLD
  assert expected['retention']=={k:record[k] for k in ('new_groups','retained_canonical_sha256','verified_doc_anchor_shifts')}
  profiles[profile]=groups
 assert sorted(profiles['debug'],key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(profiles['release'],key=lambda g:(g['package'],g['source'],g['subgroup']))
 return profiles,dict(PRIOR,package_qualified_named_sha256=PRIOR_CANONICAL,downloaded_members_exact=True,prior_exits_all_actual_zero=True,archive_crc_members_independently_admitted=17,prior_historical_actual=old['historical_actual'],no_engine_rerun=True)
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
 result={'classification':'R83_actual_full_workspace_strict_pass' if good else 'R83_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':history,'profiles':profiles,'strict':strict,'conditional_clippy_diagnostic':diagnostic,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles. Separate GPU/WASM/Studio/game workspaces excluded. Each previous package-qualified named status retained exactly to admitted immutable R82 prior actual logs after four exact new integration targets (11 regular tests and one zero-test API compile target) removed and exact unchanged doc source anchor mapping. R82 strict actual and its R81 original/recovery chain and R80 historical strict failures retained; no rerun or waiver.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
