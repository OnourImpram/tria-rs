#!/usr/bin/env python3
"""R81 verifier-only recovery. Replays two immutable hosted originals, never native runtime."""
import argparse,hashlib,importlib.util,json,pathlib,re,subprocess,tempfile,traceback,zipfile
from pathlib import Path,PurePosixPath
H=lambda b:hashlib.sha256(b).hexdigest()
rec=lambda b:{'bytes':len(b),'sha256':H(b)}
OLD_HELPER='1325fe5434097309dd5d214e5c2cf7c6b26ca5f8';OLD_TREE='43fd0bdd0d853b42e1cab9af859c4637e5874649'
NORMALIZED='1fe374a18ba13f3590b6e0ca8857a9f15de38d47';NORMALIZED_TREE='44bf13489d9e15454b459cf1d1894efe545d73d0'
ORIG_VERIFIER='d66cb148abe5738c8f33a50a0fd7f57a695f6578a6706dbd9d836fd709eca74f';FIXED_VERIFIER='cf2a7e6caa833a058374c2f71da34ff272bee068ec9ff06d2c15326671f32f53'
ORIG_HELPER_PINS='60e719413f8b348dbfd656ba9cf474c160708d9696732fa068a49f9f5fc0abaa';ORIG_SOURCE_PINS='a6be178336bb25d45f91b5340800b9a0b15ac5acdac6e66226b6ee24b2a4b48d'
CURRENT={'run':52132763265,'job':161203248183,'artifact':17985562227,'name':'r81-full-native-corrected-proof','bytes':100420,'sha256':'7e6ecbfba1de63037633a79e3cf707be614c43f54f90cc2ab8027193bf016580','provider_job_conclusion':'failure','decoded_job_log_bytes':92682,'decoded_job_log_sha256':'3d408a8461cad6dce13542e147d2cc0077172effa4b13a25d15f6a868b6d5882'}
PRIOR={'run':52111658281,'job':161135849976,'artifact':17977781069,'name':'r80-full-native-v3-corrected-proof','bytes':105305,'sha256':'435d140227df19b2c5435d3ff9dbd2a89e99ebb936ff9df9723acd4156864d31','provider_job_conclusion':'success'}
NAMES={'manifest.json','receipt.json','lineage.json'}|{f'{n}.{x}' for n in ('clippy','debug','fmt','guard','lineage','release','versions') for x in ('exit','log')}
STATUSES={'clippy':0,'debug':0,'fmt':0,'guard':1,'lineage':0,'release':0,'versions':0}
CANON='4f04e8baa6b3cc3cd7f25fad7decb1ef85813127e3bd6901d0407b9e5e25e216';PRIOR_CANON='e278b35d9febc7afaf6d5dfa5d99f6c657a2aa5c3b9efa5240682cfb809580a8'
RAW_SHA={'debug':'42285b6a807a7aa0728d77521cc7938beb7daba51c5b9d1a27f77642c9dfe2ec','release':'1f06e11c4e5ed6f88060d2d4da71db0681ce969df85eac020e2cefc0d13488fa'}
HERE=Path(__file__).resolve().parent
HELPER_PATH='scripts/r81-full-native-recovery'
HELPER_MEMBERS={'verify-workspace.py','recover.py','run-recovery.sh','helper-pins.sha256'}

def git(repo,*a):return subprocess.check_output(['git','-C',str(repo),*a])
def identity(repo,c):
 raw=git(repo,'cat-file','-p',c).split(b'\n\n',1)[0].decode().splitlines()
 return [git(repo,'rev-parse',c).decode().strip(),next(s[5:] for s in raw if s.startswith('tree ')),*[s[7:] for s in raw if s.startswith('parent ')]]
def pin(path,sha):
 b=path.read_bytes();assert H(b)==sha,(str(path),H(b),sha);return b
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

def open_original(path,info,names):
 b=path.read_bytes();assert rec(b)=={'bytes':info['bytes'],'sha256':info['sha256']}
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None;ns=z.namelist();assert len(ns)==len(set(ns)) and set(ns)==names
  assert all(not i.is_dir() and not PurePosixPath(i.filename).is_absolute() and '..' not in PurePosixPath(i.filename).parts and i.file_size<32*1024*1024 for i in z.infolist())
  data={n:z.read(n) for n in ns}
 assert json.loads(data['manifest.json'])=={n:rec(raw) for n,raw in data.items() if n!='manifest.json'}
 return data

def provider_metadata(path,info):
 j=json.loads(path.read_bytes())
 assert (j['id'],j['name'],j['size_in_bytes'],j['digest'],j['workflow_run']['id'],j['expired'])==(info['artifact'],info['name'],info['bytes'],'sha256:'+info['sha256'],info['run'],False)
 return {'archive_metadata':rec(path.read_bytes()),'workflow_run':j['workflow_run']['id'],'artifact':j['id'],'digest':j['digest'],'size':j['size_in_bytes'],'name':j['name']}

def write(root,d):
 for n,b in d.items():(root/n).write_bytes(b)
def actual_source(old):
 assert identity(old,'HEAD')==[OLD_HELPER,OLD_TREE,NORMALIZED] and not git(old,'status','--porcelain','--untracked-files=no')
 r=old/'scripts/r81-full-native';o=pin(r/'verify-workspace.py',ORIG_VERIFIER);f=pin(HERE/'verify-workspace.py',FIXED_VERIFIER)
 assert o.count(b'old_anchor==128')==o.count(b'previous in (237,298)')==1
 assert o.replace(b'old_anchor==128',b'old_anchor==129').replace(b'previous in (237,298)',b'previous in (238,299)')==f and len(o)==len(f)
 assert pin(r/'helper-pins.sha256',ORIG_HELPER_PINS)==git(old,'show',OLD_HELPER+':scripts/r81-full-native/helper-pins.sha256')
 for line in (r/'helper-pins.sha256').read_text().splitlines():
  sha,n=line.split('  ');assert pin(r/n,sha)==git(old,'show',OLD_HELPER+':scripts/r81-full-native/'+n)
 pins=json.loads(pin(r/'current-pins.json',ORIG_SOURCE_PINS));v=load('r81_original_exact',r/'verify-workspace.py');fixed=load('r81_fixed_exact',HERE/'verify-workspace.py')
 expected=v.source_pin(old,OLD_HELPER,pins)
 assert expected==fixed.source_pin(old,OLD_HELPER,pins)
 return v,fixed,expected,r/'current-pins.json'

def current_source(repo,sha,old,v,expected):
 assert identity(repo,'HEAD')==[sha,git(repo,'rev-parse','HEAD^{tree}').decode().strip(),NORMALIZED]
 assert identity(repo,NORMALIZED)[:2]==[NORMALIZED,NORMALIZED_TREE] and not git(repo,'status','--porcelain','--untracked-files=no')
 changes=git(repo,'diff','--name-status',NORMALIZED,'HEAD').decode().splitlines()
 assert set(changes)=={'M\t.github/workflows/ci.yml'}|{f'A\t{HELPER_PATH}/{n}' for n in HELPER_MEMBERS}
 assert git(repo,'ls-tree','-r','HEAD','--',*v.NATIVE_ROOTS)==git(old,'ls-tree','-r',OLD_HELPER,'--',*v.NATIVE_ROOTS)
 assert git(repo,'show','HEAD:AGENTS.md')==git(old,'show',OLD_HELPER+':AGENTS.md')
 assert v.bind(repo,NORMALIZED)=={k:x for k,x in expected.items() if k not in ('actual_helper','actual_helper_tree','helper_only_delta')}
 assert set(n.name for n in HERE.iterdir() if n.is_file())==HELPER_MEMBERS
 for n in HELPER_MEMBERS:assert (HERE/n).read_bytes()==git(repo,'show',sha+':'+HELPER_PATH+'/'+n)
 return {'helper':sha,'helper_tree':identity(repo,'HEAD')[1],'sole_parent':NORMALIZED,'normalized_tree':NORMALIZED_TREE,'only_delta':sorted(changes),'native_inventory_entries':expected['current_native_inventory_entries'],'native_inventory_sha256':expected['current_native_inventory_sha256']}

def replay(old,current,prior,out):
 """All actual bytes, original failed guard and corrected pure verifier; no build."""
 v,fixed,expected,pin_path=actual_source(old)
 now=open_original(current,CURRENT,NAMES-{'receipt.json'});hist=open_original(prior,PRIOR,NAMES)
 assert json.loads(now['lineage.json'])==expected and {n:int(now[n+'.exit']) for n in STATUSES}==STATUSES
 assert now['fmt.log']==now['lineage.log']==b'' and b'old_anchor==128' in now['guard.log'] and b'line 136, in map_doc' in now['guard.log'] and now['guard.log'].endswith(b'AssertionError\n')
 assert 'rustc 1.101.0 (4fe83d837 2026-12-22)' in now['versions.log'].decode() and 'cargo 1.101.0 (6b5fa4792 2026-12-16)' in now['versions.log'].decode()
 old_text=git(old,'show',v.BASE+':crates/tria/src/lib.rs').decode().splitlines();new_text=git(old,'show',NORMALIZED+':crates/tria/src/lib.rs').decode().splitlines();token='#[doc = include_str!("../../../AGENTS.md")]'
 assert old_text.count(token)==new_text.count(token)==1 and old_text.index(token)+1==129 and new_text.index(token)+1==130
 assert old_text[129]==new_text[130]=='struct AgentsGuide;'
 assert H(git(old,'show',v.BASE+':AGENTS.md'))==H(git(old,'show',NORMALIZED+':AGENTS.md'))=='80f180ed5819bf3381266069a235de75da287f1b11c939e8c7dc65a004aae1af'
 with tempfile.TemporaryDirectory(prefix='r81-native-actual-replay-') as td:
  t=Path(td);p=t/'prior';p.mkdir();e=t/'original';e.mkdir();write(p,hist);write(e,now)
  historical,history=v.historical(p);profiles={}
  for profile in ('debug','release'):
   raw=now[profile+'.log'];groups=v.parse(raw);assert H(raw)==RAW_SHA[profile] and v.totals(groups)==(1675,0,13,361) and v.packages(groups)==v.PACKAGES and v.canonical(groups)==CANON
   prev=[n for g in historical[profile] for n,status in g['named'] if ' - AgentsGuide (line ' in n];cur=[n for g in groups for n,status in g['named'] if ' - AgentsGuide (line ' in n]
   assert sorted(int(re.search(r'line (\d+)',n)[1]) for n in prev)==[238,299] and sorted(int(re.search(r'line (\d+)',n)[1]) for n in cur)==[239,300]
   try:v.retained(groups,old,NORMALIZED,historical[profile])
   except AssertionError as exc:
    last=traceback.extract_tb(exc.__traceback__)[-1];assert last.name=='map_doc' and last.lineno==136 and 'old_anchor==128' in last.line
   else:raise AssertionError('historical failed guard unexpectedly passed')
   r=fixed.retained(groups,old,NORMALIZED,historical[profile]);assert r['retained_canonical_sha256']==PRIOR_CANON
   profiles[profile]={'actual_raw':rec(raw),'actual_counts':list(v.totals(groups)),'canonical_full_named_sha256':v.canonical(groups),'packages':v.packages(groups),**r}
  args=['--phase','joined','--repo',str(old),'--prior',str(p),'--evidence',str(e),'--helper',OLD_HELPER,'--pins',str(pin_path)]
  old_out=t/'old-replay.json';before=subprocess.run(['python3','-B',str(old/'scripts/r81-full-native/verify-workspace.py'),*args,'--out',str(old_out)],capture_output=True)
  assert before.returncode==1 and before.stdout==b'' and b'line 136, in map_doc' in before.stderr and b'old_anchor==128' in before.stderr and not old_out.exists()
  out.joinpath('original-guard-replay.log').write_bytes(before.stderr);out.joinpath('original-guard-replay.exit').write_text('1\n')
  repaired=out/'repaired-guard-receipt.json';after=subprocess.run(['python3','-B',str(HERE/'verify-workspace.py'),*args,'--out',str(repaired)],capture_output=True)
  out.joinpath('repaired-guard-replay.log').write_bytes(after.stdout+after.stderr);out.joinpath('repaired-guard-replay.exit').write_text(str(after.returncode)+'\n')
  assert after.returncode==0 and after.stdout==after.stderr==b'' and repaired.is_file()
  result=json.loads(repaired.read_bytes());assert result['source']==expected and result['historical_actual']==history and result['strict_all_actual_pass'] is True and result['conditional_clippy_diagnostic'] is None
  for profile,row in profiles.items():
   actual=result['profiles'][profile];assert [actual[k] for k in ('passed','failed','ignored','groups')]==row['actual_counts'] and actual['canonical_full_named_sha256']==CANON and actual['retained_canonical_sha256']==PRIOR_CANON and actual['sha256']==row['actual_raw']['sha256'] and actual['packages']==row['packages'] and actual['verified_doc_anchor_shifts']==row['verified_doc_anchor_shifts'] and actual['new_groups']==row['new_groups']
  # Verify that no archived input was rewritten by either replay.
  assert {q.name:q.read_bytes() for q in e.iterdir()}==now and {q.name:q.read_bytes() for q in p.iterdir()}==hist
 assert rec(current.read_bytes())=={k:CURRENT[k] for k in ('bytes','sha256')} and rec(prior.read_bytes())=={k:PRIOR[k] for k in ('bytes','sha256')}
 return {'classification':'R81_original_provider_failure_preserved_repaired_verifier_pure_replay_pass','original_provider':CURRENT,'prior_provider':PRIOR,'original_crc_members':len(now),'original_manifest_members':len(now)-1,'original_member_inventory':{n:rec(raw) for n,raw in sorted(now.items())},'prior_crc_members':len(hist),'prior_manifest_members':len(hist)-1,'original_actual_exits':STATUSES,'original_joined_receipt_absent':True,'original_actual_source':expected,'original_verifier_sha256':ORIG_VERIFIER,'corrected_verifier_sha256':FIXED_VERIFIER,'exact_repairs':[{'before':'old_anchor==128','after':'old_anchor==129'},{'before':'previous in (237,298)','after':'previous in (238,299)'}],'actual_doc_anchors':{'prior_include':129,'current_include':130,'prior_doctest_lines':[238,299],'current_doctest_lines':[239,300],'included_doc_sha256':'80f180ed5819bf3381266069a235de75da287f1b11c939e8c7dc65a004aae1af'},'profiles':profiles,'prior_historical_actual':history,'original_guard_replay_exit':1,'repaired_guard_replay_exit':0,'repaired_guard_receipt':rec(repaired.read_bytes()),'native_runtime_replayed':False,'strict_commands_rerun':False,'original_provider_failure_unchanged':True,'no_gate_waiver':True}

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for n in ('repo','old','current','prior','current-metadata','prior-metadata','out'):p.add_argument('--'+n,type=Path,required=True)
 p.add_argument('--helper',required=True);a=p.parse_args()
 old=a.old.resolve();repo=a.repo.resolve();out=a.out.resolve();assert out.is_dir() and not (out/'recovery.json').exists()
 v,_,expected,_=actual_source(old);source=current_source(repo,a.helper,old,v,expected)
 meta={'original':provider_metadata(a.current_metadata,CURRENT),'prior':provider_metadata(a.prior_metadata,PRIOR)}
 result=replay(old,a.current.resolve(),a.prior.resolve(),out);result.update(recovery_helper_source=source,provider_artifact_metadata=meta,hosted_recovery_guard_completed=True)
 receipt=out/'recovery.json';receipt.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 print(json.dumps({'original_provider_failure_preserved':True,'repaired_guard_exit':0,'actual_debug_release':[1675,0,13,361],'canonical':CANON,'retained':PRIOR_CANON,'receipt':rec(receipt.read_bytes()),'native_runtime_replayed':False},sort_keys=True))
if __name__=='__main__':main()
