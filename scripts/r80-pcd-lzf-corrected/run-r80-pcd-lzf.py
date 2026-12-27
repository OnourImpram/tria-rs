#!/usr/bin/env python3
"""Run exact separate native profile witnesses and one official shared r188 archive."""
from pathlib import Path
import argparse, hashlib, json, os, shutil, subprocess, sys, tarfile
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
pa=argparse.ArgumentParser();pa.add_argument('--mode',choices=['old','corrected'],required=True);pa.add_argument('--source',type=Path,required=True);pa.add_argument('--helper',type=Path,required=True);pa.add_argument('--output',type=Path,required=True);pa.add_argument('--official-tar',type=Path,required=True);a=pa.parse_args()
R=a.source.resolve();K=a.helper.resolve();E=a.output.resolve();assert not E.exists();E.mkdir(parents=True)
def git(*args):return subprocess.check_output(['git','-C',str(R),*args]).decode().strip()
source=json.loads((K/'source-pins.json').read_bytes());assert source['mode']==a.mode
head=git('rev-parse','HEAD');assert head==os.environ['GITHUB_SHA'];tree=git('rev-parse','HEAD^{tree}');assert git('rev-list','--parents','-n','1','HEAD').split()==[head,source['pinnedCommit']]
for row in source['chain']:
 assert git('rev-parse',row['commit']+'^{tree}')==row['tree']
 assert git('rev-list','--parents','-n','1',row['commit']).split()==[row['commit'],*row['parents']]
assert source['pinnedCommit']==source['chain'][0]['commit'] and not git('status','--porcelain')
for path,want in source['files'].items():
 b=(R/path).read_bytes();assert M(b)==want;assert M(subprocess.check_output(['git','-C',str(R),'show',source['pinnedCommit']+':'+path]))==want
(E/'source-receipt.json').write_text(json.dumps(dict(head=head,tree=tree,pins=source,allExact=True),indent=2,sort_keys=True)+'\n')
# Recompute the pure original fixture oracle in the hosted lane rather than trusting its expected rows.
def run(stem,cmd,cwd=R):
 with (E/(stem+'.stdout')).open('wb') as out,(E/(stem+'.stderr')).open('wb') as err:
  rc=subprocess.run(cmd,cwd=cwd,stdout=out,stderr=err,check=False).returncode
 (E/(stem+'.exit')).write_text(f'{rc}\n')
 return rc
fixtures=R/'crates/tria/fixtures/r80-pcd-lzf'
assert run('independent-wire',[sys.executable,'-B',str(K/'wire-oracle.py'),'verify',str(fixtures)])==0
assert (E/'independent-wire.stdout').read_bytes()==(K/'expected.json').read_bytes() and not (E/'independent-wire.stderr').read_bytes()
for profile in ('debug','release'):
 command=['cargo','test','--locked','-p','tria']+(['--release'] if profile=='release' else [])
 for stem,test,filter_,want in [
  ('legacy','r80_pcd_lzf','r80_pcd_lzf_legacy_',0),
  ('desired','r80_pcd_lzf','r80_pcd_lzf_desired_',101 if a.mode=='old' else 0),
  ('r78-legacy','r78_pcd_legacy','',0),
  ('r78-desired','r78_pcd_desired','',0),
 ]:
  rc=run(stem+'-'+profile,command+['--test',test]+([filter_] if filter_ else [])+['--','--nocapture','--test-threads=1'])
  # Preserve all partial real logs even if a lane fails unexpectedly.
  if rc!=want:print(f'{stem}-{profile}: observed exit {rc}, expected {want}',file=sys.stderr)
# Official tar is the root-owned single shared acquisition. Extract only these pinned members.
pin={'package/package.json':(3818,'6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196'),'package/LICENSE':(1081,'8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc'),'package/build/three.module.js':(675006,'39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d'),'package/build/three.core.js':(1500994,'d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7'),'package/examples/jsm/loaders/PCDLoader.js':(16733,'5931640bfcba801effbf6d6c5e73fdb318488d310dff14bf46aea016e867bf79')}
tb=a.official_tar.read_bytes();assert M(tb)==dict(bytes=4490394,sha256='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9')
ref=E/'reference';ref.mkdir();ref_proof={}
with tarfile.open(a.official_tar,'r:gz') as t:
 names=t.getnames()
 for n,(size,sha) in pin.items():
  assert names.count(n)==1
  i=t.getmember(n);assert i.isfile();b=t.extractfile(i).read();assert M(b)==dict(bytes=size,sha256=sha)
  out=ref/'node_modules'/'three'/n.removeprefix('package/');out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes(b);ref_proof[n]=M(b)
(E/'official-source.json').write_text(json.dumps(dict(tar=M(tb),members=ref_proof,allExact=True),indent=2,sort_keys=True)+'\n')
refscript=ref/'r80-official-r188-pcd-lzf.mjs';shutil.copyfile(K/refscript.name,refscript)
run('official',['node',str(refscript),str(fixtures),str(K/'expected.json')],ref)
# Pin and capture actual local tool versions (not a Rust compile claim from the helper itself).
for stem,cmd in [('rustc-version',['rustc','--version']),('cargo-version',['cargo','--version']),('node-version',['node','--version']),('python-version',[sys.executable,'--version'])]:assert run(stem,cmd)==0
rc=run('guard',[sys.executable,'-B',str(K/'verify-r80-pcd-lzf.py'),'--mode',a.mode,'--dir',str(E),'--helper',str(K),'--out',str(E/'guard.json')])
failed_stem = 'guard'
if rc == 0 and a.mode == 'corrected':
    failed_stem = 'old-new-join'
    rc = run('old-new-join', [sys.executable, '-B', str(K/'join-r80-pcd-lzf-corrected.py'), '--helper', str(K), '--current', str(E/'guard.json'), '--out', str(E/'old-new-join.json')])
# Retain exact raw official reference script/members separately by hash rather than duplicating vendor bytes in artifact.
shutil.rmtree(ref)
manifest={p.relative_to(E).as_posix():M(p.read_bytes()) for p in sorted(E.rglob('*')) if p.is_file()}
(E/'manifest.json').write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
if rc:
 print((E/(failed_stem+'.stderr')).read_text(),file=sys.stderr)
else:
 print((E/'guard.stdout').read_text(),end='')
 if a.mode=='corrected':print((E/'old-new-join.stdout').read_text(),end='')
raise SystemExit(rc)
