#!/usr/bin/env python3
"""Bind actual corrected focus, all scene package named results and immutable old original."""
import argparse, collections, hashlib, json, pathlib, re, subprocess, zipfile
from make_current_pins import git,inventory,BASE,BASE_TREE,TEST,TEST_TREE,PATHS
H=lambda b:hashlib.sha256(b).hexdigest()
GUARD='2777a38869f3a767712cd9464b30861d25c351cfd0aa3e5128f6d4d16b09bf9d'
RUNNER='1ca4029b057db7ff32bcd7624fdeb0b53700344b24ce9bd7b14f7e25bbbc7730'
OLD_ZIP='d6623c46da2446d152de003f03e154cfd8649e5cc9b4352cf35b01e20238b6f0'
OLD_RECEIPT='6bf3b150077313844881c4cb920637f312255385881652809e819b7e377ed890'
OLD_MARKERS='a6adf3f73a8048c593c8fec62b2d3e4b8acf921ca528a397d3bb787fb2532084'
NEW_MARKERS='7fe62b90b76db0756024e68755ffc5118bf66fdca546fbcc580c240a85a02ab7'
PRIOR_MAP='9aa6a8584b0eaf346f49a3bf35e6d90463b0f3486832ff7cc5b6981ff93e495b'
PRIOR='04480a7ea0810bb67e423ec4668cd89761af45668c9e0383e19d238a7c653c5a'
NAMES={'r70_legacy_prune_healthy_retired_and_foreign','r70_legacy_snapshot_healthy_edit_add_remove','r70_prune_retains_every_live_authored_node_when_world_invalid','r70_snapshot_captures_authored_locals_despite_invalid_world'}
TARGET='tests/r70_scene_authored_metadata.rs'
HEADER=re.compile(r'^\s*(?:Running (?P<src>.+?) \((?P<exe>[^\n]+)\)|Doc-tests (?P<doc>\S+))\s*$',re.M)
RESULT=re.compile(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;[^\n]*$',re.M)
def canonical(groups):
 return H('\n'.join(sorted(json.dumps(g,sort_keys=True,separators=(',',':')) for g in groups)).encode())
def parse(raw):
 s=raw.decode();heads=list(HEADER.finditer(s));sums=list(RESULT.finditer(s));assert len(heads)==len(sums)==len(re.findall(r'(?m)^test result:',s))>0
 groups=[]
 for i,head in enumerate(heads):
  block=s[head.end():heads[i+1].start() if i+1<len(heads) else len(s)]
  rows=list(RESULT.finditer(block));assert len(rows)==1
  m=rows[0];passed,failed,ignored,measured,filtered=map(int,m.groups()[1:]);assert m[1]=='ok' and failed==ignored==measured==filtered==0
  if head['doc']:
   assert head['doc']=='tria_scene';src='Doc-tests tria_scene'
  else:
   assert re.search(r'/build/tria-scene/[^/]+/out/',head['exe'].replace('\\','/')),head.groupdict()
   src=head['src'].replace('\\','/')
  seg=block[:m.start()]
  names=re.findall(r'(?m)^test (.+?) \.\.\. (ok|ignored|FAILED)(?:[^\n]*)$',seg)
  assert re.findall(r'(?m)^running (\d+) tests?\s*$',seg)==[str(passed)] and len(names)==len(set(names))==passed and all(t=='ok' for _,t in names)
  groups.append({'package':'tria-scene','source':src,'subgroup':0,'passed':passed,'failed':failed,'ignored':ignored,'measured':measured,'filtered':filtered,'named':[list(x) for x in sorted(names)]})
 assert len({g['source'] for g in groups})==len(groups)
 return groups
def pins(repo,helper,Hdir):
 o=json.loads((Hdir/'current-pins.json').read_bytes());c=o['product']
 assert [o['accepted_main'],o['accepted_tree'],o['test_only'],o['test_only_tree']]==[BASE,BASE_TREE,TEST,TEST_TREE]
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}',BASE+'^{tree}',TEST+'^{tree}').decode().splitlines()==[helper,c,o['product_tree'],BASE_TREE,TEST_TREE]
 for ancestor in (BASE,TEST):subprocess.run(['git','-C',str(repo),'merge-base','--is-ancestor',ancestor,c],check=True)
 assert not git(repo,'status','--porcelain','--untracked-files=no')
 assert inventory(repo,c)==o['files']
 assert {p:{'sha256':H((repo/p).read_bytes()),'blob':git(repo,'rev-parse','HEAD:'+p).decode().strip()} for p in PATHS}==o['files']
 assert H((Hdir/'verify-r70-scene-authored.py').read_bytes())==GUARD and H((Hdir/'run-r70-scene-authored.sh').read_bytes())==RUNNER
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r70-','scripts/r70-')) or x.split('\t')[1]=='crates/tria-wgpu/tests/r70_baked_residency_same_frame.rs') for x in diff)
 return {**o,'actual_helper':helper,'actual_helper_tree':git(repo,'rev-parse','HEAD^{tree}').decode().strip(),'helper_only_delta':diff}
def verify_old(Hdir,E):
 raw=(Hdir/'old-original.zip').read_bytes();assert len(raw)==3882 and H(raw)==OLD_ZIP
 D=E/'old-original-members';D.mkdir()
 with zipfile.ZipFile(Hdir/'old-original.zip') as z:
  names=set(z.namelist());want={'debug.log','debug.exit','release.log','release.exit','guard.json','guard.log','guard.exit','SHA256SUMS'}
  assert len(z.infolist())==8 and names==want and z.testzip() is None
  indexed={}
  for line in z.read('SHA256SUMS').decode().splitlines():
   sha,path=line.split('  ./',1);assert path not in indexed;indexed[path]=sha
  assert set(indexed)==names-{'SHA256SUMS'} and all(H(z.read(p))==s for p,s in indexed.items())
  for p in names:(D/p).write_bytes(z.read(p))
 assert (D/'guard.exit').read_bytes()==b'0\n' and H((D/'guard.json').read_bytes())==OLD_RECEIPT
 receipt=E/'old-guard-replay.json'
 subprocess.run(['python3','-B',str(Hdir/'verify-r70-scene-authored.py'),'--mode','baseline','--dir',str(D),'--out',str(receipt)],check=True)
 assert receipt.read_bytes()==(D/'guard.json').read_bytes()
 return D
def markers(raw):
 return re.findall(r'R70_AUTHOR_[^\r\n]+',raw.decode())
def joined(repo,helper,Hdir,E):
 ident=pins(repo,helper,Hdir);assert json.loads((E/'lineage.json').read_bytes())==ident
 assert (E/'lineage.exit').read_bytes()==b'0\n'
 assert (E/'versions.exit').read_bytes()==b'0\n'
 v=(E/'versions.log').read_text();assert 'rustc 1.101.0 (4fe83d837 2026-12-22)' in v and 'cargo 1.101.0 (6b5fa4792 2026-12-16)' in v and 'rustfmt 1.' in v and 'clippy 0.1.101' in v
 assert (E/'focused.exit').read_bytes()==b'0\n'
 current=E/'focused';assert (current/'guard.exit').read_bytes()==b'0\n'
 receipt=E/'corrected-guard-replay.json'
 subprocess.run(['python3','-B',str(Hdir/'verify-r70-scene-authored.py'),'--mode','corrected','--dir',str(current),'--out',str(receipt)],check=True)
 assert receipt.read_bytes()==(current/'guard.json').read_bytes()
 old=verify_old(Hdir,E)
 assert H((Hdir/'prior-scene-actual.json').read_bytes())==PRIOR_MAP
 prior=json.loads((Hdir/'prior-scene-actual.json').read_bytes())
 out={}
 for profile in ('debug','release'):
  assert (E/f'full-{profile}.exit').read_bytes()==b'0\n'
  raw=(E/f'full-{profile}.log').read_bytes();groups=parse(raw)
  assert len(groups)==7 and sum(g['passed'] for g in groups)==32
  new=[g for g in groups if g['source']==TARGET];assert len(new)==1 and new[0]['passed']==4 and set(map(tuple,new[0]['named']))=={(n,'ok') for n in NAMES}
  kept=[g for g in groups if g['source']!=TARGET];assert len(kept)==6 and sum(g['passed'] for g in kept)==28 and canonical(kept)==PRIOR
  assert sorted(kept,key=lambda x:(x['source'],x['subgroup']))==prior['profiles'][profile]['groups']
  o=markers((old/f'{profile}.log').read_bytes());n=markers((current/f'{profile}.log').read_bytes())
  assert len(o)==len(n)==8 and H('\n'.join(sorted(o)).encode())==OLD_MARKERS and H('\n'.join(sorted(n)).encode())==NEW_MARKERS
  assert [x for x in o if x.startswith('R70_AUTHOR_HEALTHY_')]==[x for x in n if x.startswith('R70_AUTHOR_HEALTHY_')] and sum(x.startswith('R70_AUTHOR_HEALTHY_') for x in n)==2
  out[profile]={'full_tests':32,'full_groups':7,'full_raw_sha256':H(raw),'retained_tests':28,'retained_groups':6,'retained_named_sha256':canonical(kept),'full_named_sha256':canonical(groups),'old_markers_sha256':OLD_MARKERS,'corrected_markers_sha256':NEW_MARKERS,'exact_healthy_markers':2,'targeted_old_pass':2,'targeted_old_intended_runtime_fail':2,'targeted_corrected_pass':4,'targeted_corrected_markers':8}
 assert out['debug']['full_named_sha256']==out['release']['full_named_sha256']
 strict={n:{'exit':int((E/f'{n}.exit').read_text()),'log_sha256':H((E/f'{n}.log').read_bytes())} for n in ('fmt','clippy')}
 assert all(x['exit']==0 for x in strict.values())
 return {'classification':'R70_actual_scene_authored_corrected_with_retained_package_pass','source':ident,'profiles':out,'strict':strict,'old_original':{'run':51962656136,'artifact':17918155374,'bytes':3882,'sha256':OLD_ZIP,'guard_sha256':OLD_RECEIPT},'prior_full':{'run':prior['original_run'],'artifact':prior['original_artifact'],'sha256':prior['original_archive_sha256'],'scene_named_sha256':PRIOR},'scope':'Authored node membership and local snapshots only; world evaluation/visibility and existing local equality unchanged.'}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('inputs','joined'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--helper',required=True);p.add_argument('--helper-dir',type=pathlib.Path,required=True);p.add_argument('--evidence',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 o=pins(a.repo,a.helper,a.helper_dir) if a.phase=='inputs' else joined(a.repo,a.helper,a.helper_dir,a.evidence)
 a.out.write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
