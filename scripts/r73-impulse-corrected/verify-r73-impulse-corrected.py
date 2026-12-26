#!/usr/bin/env python3
"""Exact R73 corrected primary+supplement, old raw replay and retained full physics."""
import argparse,difflib,hashlib,importlib.util,json,pathlib,re,subprocess,zipfile
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='35883656d2d52ea254f0543942811adbe2f772d0';BASE_TREE='d7e97a46b1fe3a4027ec49dd830ad59256a9b29a'
OLD_PRIMARY='11ffb3cf010526aed8d8756fc5d8e0be417267c8';OLD_PRIMARY_TREE='0e4795d75001fac6842a68f314dd4bbfd1b3a3b5';OLD_TEST='3c2da034bcfe6bc2ac4752ecb0ccb05f0ad1e360';OLD_TEST_TREE='99541e6edfc2f82621150884c1874a64f652520c'
OLD_PRIMARY_SHA='e32ccbee8e4bab27475860becf847ea2da228e42bc4cf9205cbdaec617374e34';OLD_PRIMARY_GUARD='a1a406dcc9fcd0d12b0c6075f9a5dcdc502574a1575a4eae05e05d6a556c3442'
OLD_SUPPLEMENT_SHA='905647583f6f6a24ba91b1ef9cf94ad0499fa3c212edc5b449869da6eac0aab7';OLD_SUPPLEMENT_GUARD='36a9cf6b57f4fc0bb09cc47ca87d58af1404c441f1263a4fe9013bc2130e321b'
PRIMARY_LEGACY='fe98c1059b8918b0b125dbbba56bcc3ae781b755ea89465d981bbc4fe77c65eb';PRIMARY_OLD='915af23fa24736e918f73b00c58675f5d3b9bf510886960cb68324abc900a474';PRIMARY_NEW='eac65acdc215a0dd44701db0298eccb2b3a850fd9105d1cd6de7370ab8e5f4f7'
SUPPLEMENT_OLD='a1f891453bffa060b0f2d7ef82705f00482d33f4717e3ab4db6ce0796db3f3eb';SUPPLEMENT_NEW='1dcefea29769c631d9477a96a464597242e4403b961a2bd0f918c8bc01f9f7f8'
PRIOR_SHA='f3e1621aae51f2cce11f0b489d18904dc952f576e245ede7e80fb932660715de';PRIOR_NAMED='75014b6c517e510fd87d6d501fa655a5fe83fabc5417595323a6c2d34b8a24d1'
PRIMARY_ORACLE='3a8c57389c8fe79183bd7e7b52d35abc511ee921e470dc25ba642a058f62bbba';SUPPLEMENT_ORACLE='841c6bcce74c17bacb88013b4fab55b6b5fb50cb8ccb6b69afc5803136e133fe'
CLOSURE=('Cargo.toml','Cargo.lock','crates/tria-physics','crates/tria-math','crates/tria-scene','crates/tria-geometry')
FILES=('crates/tria-physics/src/lib.rs','docs/OFF_CENTER_IMPULSE_RELIABILITY.md','crates/tria-physics/tests/r73_impulse_support/mod.rs','crates/tria-physics/tests/r73_offcenter_impulse_desired.rs','crates/tria-physics/tests/r73_offcenter_impulse_legacy.rs','crates/tria-physics/tests/r73_impulse_linear_supplement.rs')
HELPERS={'impulse-oracle.py':'15a3ef082369ff0ac6b3211d3a83267698846c1cd497963ff262e4ca4d3320ac','verify-r73-impulse.py':'98256cf5253d256d60f43ee7ca2c19b09cecc11500b7d3ca3aacb28e87c34b33','run-r73-impulse.sh':'f459cc08f7d9f4d47300fe08e9a1ecc709113364380bbc9f8bc666044d7f62ef','verify-r73-impulse-linear.py':'a87fb5f8f2e057f566347920f4e059daf4757980a16bf2113f8408f1a424d9c6','run-r73-impulse-linear.sh':'d54d222d377f3209eda5a2cca449a597459dede132feda5173fc5146f221853e','physics-inventory.py':'77b71c7e1956ff52e276f59031c9038807ef675e0a68a53c2a9eec8ca7567b78'}
NEW={
 'tests/r73_offcenter_impulse_legacy.rs':{'r73_prior_ordinary_and_rotated_bit_exact_impulses','r73_prior_center_parallel_and_zero_impulses_wake','r73_prior_immovable_and_nonfinite_commands_are_noops'},
 'tests/r73_offcenter_impulse_desired.rs':{'r73_desired_nonzero_torque_survives_rounded_product_cancellation','r73_desired_finite_results_survive_wide_arm_and_cross','r73_desired_locked_inertia_does_not_poison_linear_impulse','r73_desired_unrepresentable_result_leaves_complete_body_untouched'},
 'tests/r73_impulse_linear_supplement.rs':{'r73_supplement_linear_product_overflow_recovers_finite_final_sum','r73_supplement_unrepresentable_linear_rejects_finite_angular_response'},
}
def git(repo,*a):return subprocess.check_output(['git','-C',str(repo),*a])
def bind(repo,product,test,test_tree):
 assert all(re.fullmatch(r'[0-9a-f]{40}',n) for n in (product,test,test_tree))
 assert git(repo,'rev-parse',BASE+'^{tree}',test+'^{tree}').decode().splitlines()==[BASE_TREE,test_tree]
 assert git(repo,'show','-s','--format=%P',product).decode().split()==[test]
 assert subprocess.run(['git','-C',str(repo),'merge-base','--is-ancestor',BASE,test]).returncode==0
 prev=git(repo,'ls-tree','-r',BASE,'--',*CLOSURE)
 assert len(prev.splitlines())==152 and H(prev)=='8dbbc6eb0bf460c463cde4075350176d3cb120b91430c96eedab58749a65dbf1'
 cur=git(repo,'ls-tree','-r',product,'--',*CLOSURE)
 assert git(repo,'rev-parse',test+':crates/tria-physics/src/lib.rs').decode().strip()=='dc875e89d5a491f01280796f8c19375dd137c068'
 assert git(repo,'rev-parse',product+':crates/tria-physics/src/lib.rs').decode().strip()!='dc875e89d5a491f01280796f8c19375dd137c068'
 # Exact direct product+formatted fixture bytes to be pinned only after the
 # root's independently reviewed actual formatter and normalized commit.
 files={}
 for p in FILES:
  b=git(repo,'show',product+':'+p);files[p]={'bytes':len(b),'sha256':H(b),'blob':git(repo,'rev-parse',product+':'+p).decode().strip()}
 return {'product':product,'product_tree':git(repo,'rev-parse',product+'^{tree}').decode().strip(),'test_only':test,'test_only_tree':test_tree,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'prior_dependency_closure_entries':len(prev.splitlines()),'prior_dependency_closure_sha256':H(prev),'current_dependency_closure_entries':len(cur.splitlines()),'current_dependency_closure_sha256':H(cur),'files':files}
def inputs(repo,helper,hd):
 pins=json.loads((hd/'current-pins.json').read_bytes())
 p=pins['product'];t=pins['test_only']
 assert bind(repo,p,t,pins['test_only_tree'])==pins
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}').decode().splitlines()==[helper,p,pins['product_tree'],t,pins['test_only_tree']]
 assert git(repo,'show','-s','--format=%P','HEAD').decode().split()==[p]
 assert not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*CLOSURE)==git(repo,'ls-tree','-r',p,'--',*CLOSURE)
 assert all(git(repo,'show','HEAD:'+path)==git(repo,'show',p+':'+path) for path in FILES)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r73-','scripts/r73-','scripts/verify-r73-'))) for x in diff),diff
 assert all(H((hd/n).read_bytes())==sha for n,sha in HELPERS.items())
 assert H((hd/'prior-physics-actual.json').read_bytes())==PRIOR_SHA
 return {**pins,'actual_helper':helper,'actual_helper_tree':git(repo,'rev-parse','HEAD^{tree}').decode().strip(),'helper_only_delta':diff}
def manifest(z,prefix=''):
 key=prefix+'SHA256SUMS';rows={}
 for l in z.read(key).decode().splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  \./(.+)',l);assert m;sha,n=m.groups();n=prefix+n;assert n not in rows;rows[n]=sha
 assert set(rows)=={n for n in z.namelist() if n.startswith(prefix) and n!=key}
 assert all(H(z.read(n))==v for n,v in rows.items())
 return rows
def old_original(hd,e,kind):
 prime=kind=='primary';p=hd/f'old-{kind}-original.zip';raw=p.read_bytes()
 assert (len(raw),H(raw))==((11116,OLD_PRIMARY_SHA) if prime else (4213,OLD_SUPPLEMENT_SHA))
 d=e/f'old-{kind}-members';d.mkdir()
 with zipfile.ZipFile(p) as z:
  assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==(21 if prime else 9)
  assert len(manifest(z))==(20 if prime else 8)
  if prime:
   assert len(manifest(z,'focused/'))==12
   source=json.loads(z.read('lineage.json'))
   assert source['actual_helper']==OLD_PRIMARY and source['actual_helper_tree']==OLD_PRIMARY_TREE and source['test_only']==OLD_TEST and source['test_only_tree']==OLD_TEST_TREE and source['accepted']==BASE
  for n in z.namelist():
   q=pathlib.PurePosixPath(n);assert not q.is_absolute() and '..' not in q.parts and not n.endswith('/')
   dst=d/n;dst.parent.mkdir(parents=True,exist_ok=True);dst.write_bytes(z.read(n))
  assert {n:int(z.read(n)) for n in z.namelist() if n.endswith('.exit')}==({'focused/debug-desired.exit':101,'focused/debug-legacy.exit':0,'focused/guard.exit':0,'focused/release-desired.exit':101,'focused/release-legacy.exit':0,'focused.exit':0,'lineage.exit':0,'versions.exit':0} if prime else {'debug.exit':101,'release.exit':101,'guard.exit':0})
 scope=d/'focused' if prime else d
 assert H((scope/'guard.json').read_bytes())==(OLD_PRIMARY_GUARD if prime else OLD_SUPPLEMENT_GUARD)
 replay=e/f'old-{kind}-guard-replay.json'
 subprocess.run(['python3','-B',str(hd/('verify-r73-impulse.py' if prime else 'verify-r73-impulse-linear.py')),'--phase','old','--dir',str(scope),'--out',str(replay)],check=True)
 assert replay.read_bytes()==(scope/'guard.json').read_bytes()
 return scope
def load_inventory(hd):
 p=hd/'physics-inventory.py';s=importlib.util.spec_from_file_location('inventory',p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
def map_doc(n,repo,product,maps,shifts):
 m=re.fullmatch(r'(.+?[.]rs)( - .*?[(]line )([0-9]+)([)].*)',n)
 if not m:return n
 path=m[1];line=int(m[3])
 if path not in maps:
  old=git(repo,'show',BASE+':'+path).decode().splitlines();new=git(repo,'show',product+':'+path).decode().splitlines()
  maps[path]={j+k+1:i+k+1 for i,j,count in difflib.SequenceMatcher(a=old,b=new,autojunk=False).get_matching_blocks() for k in range(count)}
 assert line in maps[path],('unverified prior doc anchor',n);previous=maps[path][line]
 if previous!=line:shifts.append({'source':path,'current_line':line,'prior_line':previous})
 return m[1]+m[2]+str(previous)+m[4]
def joined(repo,helper,hd,e):
 lineage=inputs(repo,helper,hd);assert json.loads((e/'lineage.json').read_bytes())==lineage
 for n in ('lineage','versions','fmt','clippy','primary','supplement','full-debug','full-release'):assert (e/(n+'.exit')).read_bytes()==b'0\n',n
 v=(e/'versions.log').read_text();assert 'rustc 1.101.0 (4fe83d837 2026-12-22)' in v and 'cargo 1.101.0 (6b5fa4792 2026-12-16)' in v and 'rustfmt 1.' in v and 'clippy 0.1.101' in v
 old={};new={}
 for kind in ('primary','supplement'):
  old[kind]=old_original(hd,e,kind);new[kind]=e/kind
  assert (new[kind]/'guard.exit').read_bytes()==b'0\n'
  replay=e/f'corrected-{kind}-guard-replay.json';guard='verify-r73-impulse.py' if kind=='primary' else 'verify-r73-impulse-linear.py'
  subprocess.run(['python3','-B',str(hd/guard),'--phase','corrected','--dir',str(new[kind]),'--out',str(replay)],check=True)
  assert replay.read_bytes()==(new[kind]/'guard.json').read_bytes()
  assert (old[kind]/'analytic.json').read_bytes()==(new[kind]/'analytic.json').read_bytes() and H((new[kind]/'analytic.json').read_bytes())==(PRIMARY_ORACLE if kind=='primary' else SUPPLEMENT_ORACLE)
 oldp=json.loads((old['primary']/'guard.json').read_bytes());newp=json.loads((new['primary']/'guard.json').read_bytes());olds=json.loads((old['supplement']/'guard.json').read_bytes());news=json.loads((new['supplement']/'guard.json').read_bytes())
 inv=load_inventory(hd);prior=json.loads((hd/'prior-physics-actual.json').read_bytes());profiles={}
 for ph in ('debug','release'):
  raw=(e/f'full-{ph}.log').read_bytes();groups=inv.parse(raw,focused=True);assert inv.totals(groups)==(295,0,5,62)
  added={g['source']:g for g in groups if g['source'] in NEW};assert set(added)==set(NEW)
  for name,wanted in NEW.items():
   g=added[name];assert g['passed']==len(wanted) and g['ignored']==0 and set(map(tuple,g['named']))=={(n,'ok') for n in wanted}
  kept=[];maps={};shifts=[]
  for g in groups:
   if g['source'] in NEW:continue
   q=dict(g)
   if q['source'].startswith('Doc-tests '):q['named']=sorted([[map_doc(n,repo,lineage['product'],maps,shifts),v] for n,v in q['named']])
   kept.append(q)
  assert inv.totals(kept)==(286,0,5,59) and inv.canonical(kept)==PRIOR_NAMED
  assert sorted(kept,key=lambda x:x['source'])==prior['profiles'][ph]['groups']
  op=oldp['profiles'][ph];np=newp['profiles'][ph];os=olds['profiles'][ph];ns=news['profiles'][ph]
  assert op['legacy']['marker_rows']==np['legacy']['marker_rows'] and op['legacy']['marker_sha256_sorted_no_terminal_lf']==np['legacy']['marker_sha256_sorted_no_terminal_lf']==PRIMARY_LEGACY
  assert op['legacy']['passed']==np['legacy']['passed']==3 and op['legacy']['markers']==np['legacy']['markers']==9
  assert op['desired']['actual_exit']==101 and op['desired']['failed']==4 and op['desired']['marker_sha256_sorted_no_terminal_lf']==PRIMARY_OLD
  assert np['desired']['actual_exit']==0 and np['desired']['passed']==4 and np['desired']['markers']==7 and np['desired']['marker_sha256_sorted_no_terminal_lf']==PRIMARY_NEW
  assert os['actual_exit']==101 and os['failed']==2 and os['marker_sha256_sorted_no_terminal_lf']==SUPPLEMENT_OLD
  assert ns['actual_exit']==0 and ns['passed']==2 and len(ns['marker_rows'])==2 and ns['marker_sha256_sorted_no_terminal_lf']==SUPPLEMENT_NEW
  profiles[ph]={'full_tests':295,'failed':0,'ignored':5,'full_groups':62,'full_named_sha256':inv.canonical(groups),'full_raw_sha256':H(raw),'prior_tests':286,'prior_ignored':5,'prior_groups':59,'prior_named_sha256':inv.canonical(kept),'verified_doc_source_shifts':shifts,'primary_legacy_tests':3,'primary_legacy_exact_markers':9,'primary_legacy_marker_sha256':PRIMARY_LEGACY,'primary_desired_tests':4,'primary_old_runtime_red':4,'primary_desired_markers':7,'primary_desired_marker_sha256':PRIMARY_NEW,'supplement_tests':2,'supplement_old_runtime_red':2,'supplement_markers':2,'supplement_marker_sha256':SUPPLEMENT_NEW}
 assert profiles['debug']['full_named_sha256']==profiles['release']['full_named_sha256']
 return {'classification':'R73_actual_corrected_impulse_primary_linear_supplement_and_retained_physics_PASS','source':lineage,'prior_actual':{'artifact':prior['artifact'],'sha256':prior['original_sha256'],'physics_named_sha256':PRIOR_NAMED},'old_primary':{'artifact':17931501388,'sha256':OLD_PRIMARY_SHA,'guard_sha256':OLD_PRIMARY_GUARD,'guard_replayed_byte_identical':True},'old_supplement':{'artifact':17931801028,'sha256':OLD_SUPPLEMENT_SHA,'guard_sha256':OLD_SUPPLEMENT_GUARD,'guard_replayed_byte_identical':True},'profiles':profiles,'strict':{n:{'exit':0,'raw_sha256':H((e/(n+'.log')).read_bytes())} for n in ('fmt','clippy')},'scope':'Actual two-profile existing public off-center impulse correction only, original R73 and supplemental focused old/new exact; all previous physics named test statuses retained after directly matched unchanged doc anchors. No general exact arithmetic, solver, GPU or timing claim.'}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('bind','inputs','joined'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--product');p.add_argument('--test');p.add_argument('--test-tree');p.add_argument('--helper');p.add_argument('--helper-dir',type=pathlib.Path);p.add_argument('--evidence',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 if a.phase=='bind':
  assert a.product and a.test and a.test_tree and not a.helper and not a.helper_dir and not a.evidence;result=bind(a.repo,a.product,a.test,a.test_tree)
 else:
  assert a.helper and a.helper_dir and a.evidence and not a.product and not a.test and not a.test_tree
  result=inputs(a.repo,a.helper,a.helper_dir) if a.phase=='inputs' else joined(a.repo,a.helper,a.helper_dir,a.evidence)
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
