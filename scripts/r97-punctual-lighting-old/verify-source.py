#!/usr/bin/env python3
"""Exact accepted source and adjacent actual closure, no compiler or native execution."""
import hashlib,json,os,pathlib,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
blob=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
BASE='a6b6d623b1d6700176c7f730949b08021e738544';BASE_TREE='914acafaaec49b6c2f5b623f2e097f2ee1517e95'
CAND='54fcfb432cab0b993f15107ece9d703027d2e2b2';PARENT='d7da43f150bd43a88bb3b0325ce34152840814c6'
NORMALIZED='b05e8f90a4636aa6d782eca81d97be64c9bf6cf1';NORMALIZED_TREE='34b96b47441748cd727ce4971a61f3b81d351295'
OLD_HELPER='67e0e4b6fa0b278fb00df33acc692b84e36b669f';OLD_HELPER_TREE='2c345ea2a3f81cf00e3609936fe30a008aed2d7a';PREFORMAT='9b67b4566b882fa39c8d4ab965faa7c73aa503d6'
OWN={f'crates/tria-render/tests/r97_punctual_lighting_{k}'for k in ('api.rs','legacy.rs','desired.rs','support/mod.rs')}
CROSS={'crates/tria-geometry/tests/r97_vox_import.rs','crates/tria-geometry/tests/r97_vox_import_controls.rs','crates/tria-geometry/tests/r97_vox_import_support/mod.rs'}
LINT={
 'crates/tria-render/tests/r96_flat_shading_support/mod.rs':[
  (b'indices.chunks_exact_mut(3)',b'indices.as_chunks_mut::<3>().0'),
  (b'src.indices().chunks_exact(3).enumerate()',b'src.indices().as_chunks::<3>().0.iter().enumerate()')],
 'crates/tria-geometry/tests/r96_vtk_import_support/mod.rs':[(b'm.indices().chunks_exact(3)',b'm.indices().as_chunks::<3>().0')]}
def git(R,*a):
 return subprocess.check_output(['git','-C',str(R),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def ident(R,c):
 b=git(R,'cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines();assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
 return {'commit':c,'tree':h[0][5:].decode(),'parents':[x[7:].decode()for x in h if x.startswith(b'parent ')]}
def focus(R,c):
 return sorted(n for n in git(R,'ls-tree','-rz','--name-only',c).decode().rstrip('\0').split('\0')if n.startswith(tuple('crates/tria-'+v+'/'for v in ('render','math','geometry','camera','scene')))or n.endswith('/Cargo.toml')or n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'}or n.startswith('.cargo/'))
def manifest(P,n):
 b=(P/n).read_bytes();d={}
 assert b.endswith(b'\n')
 for row in b.decode().splitlines():
  h,n=row.split('  ',1);assert len(h)==64 and all(x in'0123456789abcdef'for x in h) and n not in d and n==pathlib.PurePosixPath(n).as_posix() and not n.startswith('/')and '..'not in pathlib.PurePosixPath(n).parts
  d[n]=h
 assert list(d)==sorted(d)
 return b,d
def manifest_bytes(rows):
 return ''.join(h+'  '+n+'\n'for n,h in rows.items()).encode()
def strict(b):
 def obj(rows):
  d={}
  for k,v in rows:assert k not in d;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite JSON')))
def prior_focus(R,P):
 chain=[ident(R,c)for c in (BASE,CAND,NORMALIZED,OLD_HELPER)]
 assert chain[0]=={'commit':BASE,'tree':BASE_TREE,'parents':[PARENT,CAND]} and chain[1]=={'commit':CAND,'tree':BASE_TREE,'parents':[PARENT]}
 assert chain[2]=={'commit':NORMALIZED,'tree':NORMALIZED_TREE,'parents':[PREFORMAT]} and chain[3]=={'commit':OLD_HELPER,'tree':OLD_HELPER_TREE,'parents':[NORMALIZED]}
 ab,a=manifest(P,'base-source.sha256');assert len(a)==392 and pin(ab)=={'bytes':44289,'sha256':'7d6ed39a00b1ff579d2dc087b7e0c4f07b2ebf0b7d0eba63b236a13df9f1ea11'}
 priorb=(P/'prior-r96.json').read_bytes();prior=strict(priorb);assert prior['schema']=='tria-r97-retained-r96-admitted-scoped-actual-compact-v1' and prior['sourceChain']==chain and prior['actualMainPendingAcceptance']==chain[0]
 norm=prior['normalizedSourceRows'];assert list(norm)==list(a) and pin(manifest_bytes(norm))=={'bytes':44289,'sha256':'0344e7fe46bd0f340c6f477aeade0044fe55dcaabdc798cf55657afd584cdae2'}
 assert all(focus(R,c['commit'])==list(a)for c in chain) and {n for n in a if a[n]!=norm[n]}==set(LINT)
 lint={}
 for n,h in a.items():
  old=git(R,'show',NORMALIZED+':'+n);assert H(old)==norm[n] and old==git(R,'show',OLD_HELPER+':'+n)
  new=git(R,'show',BASE+':'+n);assert H(new)==h and new==git(R,'show',CAND+':'+n)
  if n not in LINT:assert old==new,n;continue
  forward=old
  for original,corrected in LINT[n]:
   assert forward.count(original)==1 and forward.count(corrected)==0
   forward=forward.replace(original,corrected)
  assert forward==new,n
  inverse=new
  for original,corrected in reversed(LINT[n]):
   assert inverse.count(corrected)==1 and inverse.count(original)==0
   inverse=inverse.replace(corrected,original)
  assert inverse==old,n
  lint[n]={'before':{**pin(old),'gitBlob':blob(old)},'after':{**pin(new),'gitBlob':blob(new)},'literalInverse':True}
 assert lint==prior['normalizedToAcceptedFixtureOnlyLint'] and prior['focusedSource']==pin(ab)
 return chain,ab,a,priorb,lint
def canonical_focus(R,P,can,tree,chain,a):
 q=ident(R,can);assert q=={'commit':can,'tree':tree,'parents':[BASE]}
 fb=(P/'fixture-pins.json').read_bytes();xb=(P/'cross-owner-pins.json').read_bytes();f,x=map(strict,(fb,xb))
 assert set(f)==OWN and set(x)==CROSS
 names=focus(R,can);assert len(names)==399 and set(names)==set(a)|OWN|CROSS
 changes=dict((n,s)for s,n in(v.split('\t')for v in git(R,'diff','--name-status','--no-renames',BASE,can).decode().splitlines()))
 assert set(changes)&set(names)==OWN|CROSS and all(changes[n]=='A'for n in OWN|CROSS)
 c={}
 for n in names:
  p=R/n;b=p.read_bytes();assert p.is_file()and not p.is_symlink()and p.resolve()==p and b==git(R,'show',can+':'+n) and blob(b)==git(R,'rev-parse',can+':'+n).decode().strip()
  c[n]=H(b)
  if n in a:assert c[n]==a[n],n
  else:assert {**pin(b),'gitBlob':blob(b)}==({**f,**x})[n],n
 return q,c,fb,xb,x
def main(R,P):
 chain,ab,a,priorb,lint=prior_focus(R,P)
 bb=(P/'bound-pins.json').read_bytes();bound=strict(bb)
 assert bound['schema']=='tria-r97-punctual-lighting-old-bound-pins-v1' and bound['acceptedMain']==chain[0]
 ad=bound['mainAdmission'];assert ad['accepted']is True and ad['commit']==BASE and ad['tree']==BASE_TREE and isinstance(ad['evidence'],dict)and ad['evidence']
 can=bound['canonical']['commit'];q,c,fb,xb,x=canonical_focus(R,P,can,bound['canonical']['tree'],chain,a)
 assert q==bound['canonical']
 cb,rows=manifest(P,'source.sha256');assert c==rows and pin(cb)==bound['canonicalSource'] and pin(ab)==bound['baseSource'] and pin(fb)==bound['fixturePins'] and pin(xb)==bound['crossOwnerPins'] and pin(priorb)==bound['prior']
 head=git(R,'rev-parse','HEAD').decode().strip();ht=ident(R,head)
 assert head==os.environ['GITHUB_SHA'] and ht['parents']==[can] and focus(R,head)==list(rows) and not git(R,'status','--porcelain','--untracked-files=all')
 for n in rows:assert (R/n).read_bytes()==git(R,'show',head+':'+n),n
 print(json.dumps({'schema':'tria-r97-punctual-lighting-old-source-v1','base':chain[0],'canonical':q,'helper':ht,'baseRows':392,'canonicalRows':399,'ownFixtureRows':4,'crossOwnerRows':3,'crossOwnerSource':x,'baseSource':pin(ab),'canonicalSource':pin(cb),'fixturePins':pin(fb),'crossOwnerPins':pin(xb),'boundPins':pin(bb),'priorR96FocusedSourceExactExceptFixtureLint':True,'normalizedToAcceptedFixtureOnlyLint':lint,'allCurrentGitAndDiskExact':True},sort_keys=True,indent=2))
if __name__=='__main__':
 R=pathlib.Path.cwd().resolve();main(R,R/'scripts/r97-punctual-lighting-old')
