#!/usr/bin/env python3
"""Exact historical accepted and old scope, current normalized source and actual formatter joins."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd().resolve();P=R/'scripts/r95-view-depth-fog-corrected'
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
blob=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def git(*a):return subprocess.check_output(['git',*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def ident(c):
 b=git('cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines()
 assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c
 return {'commit':c,'tree':h[0][5:].decode(),'parents':[x[7:].decode()for x in h if x.startswith(b'parent ')]}
def focus(c):
 return sorted(n for n in git('ls-tree','-rz','--name-only',c).decode().rstrip('\0').split('\0')if n.startswith(tuple('crates/tria-'+v+'/'for v in ('render','math','geometry','camera','scene')))or n.endswith('/Cargo.toml')or n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'}or n.startswith('.cargo/'))
def manifest(n):
 b=(P/n).read_bytes();d={}
 assert b.endswith(b'\n')
 for row in b.decode().splitlines():
  h,n=row.split('  ',1);assert len(h)==64 and all(x in'0123456789abcdef'for x in h)and n not in d and n==pathlib.PurePosixPath(n).as_posix()and not n.startswith('/')and '..'not in pathlib.PurePosixPath(n).parts;d[n]=h
 assert list(d)==sorted(d)
 return b,d
def strict(b):
 def obj(rows):
  d={}
  for k,v in rows:assert k not in d;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=obj,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('nonfinite JSON')))
def snap(ref,rows):
 assert focus(ref)==list(rows)
 for n,h in rows.items():assert H(git('show',ref+':'+n))==h,n
BASE='0731e1a952ef822f22d5fb06f9b22034133d00d1';CAND='91f0577899ab085e36129fde8802df24066a8734';PREV='3b525c95b7b272b73f0997abf4ec4d05ad6b2012'
N='e00163c1a66841b53da345f77080dd4bcaa7f4b2';NH='8df185ea4204d18843762394486e2ca5784a3dd4';I='9fb36aa71b0a03410a38946e3b7bee393108e24b';V2='aa3764b2e4edfe97101aaeddc032ad12443b7c0e';H2='a36d56fc0d3b0528568466151aa1d4c3f919e119'
C1='e0ac98b310f71cc1a9965a564c9c57d208a52043';O1='13d5c0e9ad16fde2a9d873ceeb3236c366701212';C2='7d15aded588f780d98c9562ab13826fd7a444203';O2='daa1a12d56d78009c2781d1594fbd1bf81953bc1';C3='d1d0e15deef285e73ecb1634e075e166db0b77f2';O3='d0de762f8ced66cd083b36417182868f9f67f68e'
hist=[ident(c)for c in(BASE,CAND,N,NH,I,V2,H2)]
assert hist[0]['tree']=='fba0c244d55cec7f75e333a726ad1a1f27dfd27b' and hist[0]['parents']==[PREV,CAND] and hist[1]['parents']==[V2] and hist[3]['parents']==[N] and hist[4]['parents']==[N] and hist[5]['parents']==[I] and hist[6]['parents']==[V2]
chain=[ident(c)for c in(C1,O1,C2,O2,C3,O3)]
assert [x['parents']for x in chain]==[[BASE],[C1],[C1],[C2],[C2],[C3]] and [x['tree']for x in chain]==['fbc1d1b15370dd1ee43030f994654a14009f5b40','6079cd90dd5b9ccda58c9077bca73fd6e39859f9','c26c92f4cf0bc4837676e65caf8d18ca364766fb','da9176d35a59c3f445711509f03bcc579fc4bc6a','b51b12e7bb92079ed8352d8c01a7ec896a3c7f57','12e3b561c6834ddb40afabe0c73d4371d81f6d56']
head=git('rev-parse','HEAD').decode().strip();hi=ident(head)
assert head==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=all')
fo=(P/'formatter-origin.json').read_bytes();f=strict(fo)
assert f['schema']=='tria-r95-view-depth-fog-formatter-origin-v1' and f['actualFormatterConclusion']=='success' and f['allActualFormatterRowsExact']is True
pre,pt=f['preformat']['commit'],f['preformat']['tree'];norm,nt=f['normalized']['commit'],f['normalized']['tree']
assert ident(pre)=={'commit':pre,'tree':pt,'parents':[C3]} and ident(norm)=={'commit':norm,'tree':nt,'parents':[pre]} and hi['parents']==[norm] and ident(f['formatterHelper']['commit'])=={'commit':f['formatterHelper']['commit'],'tree':f['formatterHelper']['tree'],'parents':[pre]}
ab,a=manifest('base-source.sha256');cb,c=manifest('canonical-source.sha256');pb,p=manifest('preformat-source.sha256');nb,n=manifest('normalized-source.sha256')
assert pin(ab)=={'bytes':42215,'sha256':'6e5ca02807221d766332c2393b276c67356f3240dc9f93c32a2117f94c425d68'} and pin(cb)=={'bytes':43052,'sha256':'df9a6f159975686555fd472bfa12c1b2209b4c358d4663eb4863021671f613b2'} and pin(pb)=={'bytes':43257,'sha256':'b7cca794757f87643bbfeabe1c24ed27a33088c3db12f06fb73aaa1066851a78'} and pin(nb)==f['normalizedSource']
assert len(a)==374 and len(c)==381 and len(p)==len(n)==383 and set(p)==set(n)==set(c)|{'crates/tria-render/src/view_depth_fog.rs','crates/tria-geometry/src/xyz.rs'} and all(c[k]==v for k,v in a.items())
for h in hist:snap(h['commit'],a)
for h in chain:snap(h['commit'],c)
for ref,rows in((pre,p),(norm,n),(head,n)):snap(ref,rows)
# Distinguish the V2 and V3 test-only deltas from actual V1 CPU runtime.
carryb=(P/'carryforward.json').read_bytes();oldb=(P/'prior-r95-old.json').read_bytes();priorb=(P/'prior-r94.json').read_bytes()
assert pin(carryb)=={'bytes':4169,'sha256':'27fb88a982dd94724cbf6d11a831b1f783c1b4a78db3ceeb7dac1b77de5c6076'} and pin(oldb)=={'bytes':342512,'sha256':'258bbf036d2583024eb18494241adae532d8a8d8e4627e58d11979cc6ce16498'} and pin(priorb)=={'bytes':152907,'sha256':'92596e49847f7a9ac4a35c2b7b1c9fe00ab8edae5c855f74f514003316b21901'}
carry,old,prior=map(strict,(carryb,oldb,priorb))
assert carry['sourceChain']==chain and carry['focusedSource']==pin(cb)==old['source']['canonicalSource'] and carry['baseSource']==pin(ab)==old['source']['baseSource'] and old['source']['canonical']==chain[0] and old['source']['helper']==chain[1] and prior['focusedSource']==pin(ab) and prior['sourceChain']==hist and carry['priorIndependentActual']==old['independentReceipt']
targets=[(C1,C2,{'scripts/r95-studio-imported-transform/browser.cjs','scripts/r95-studio-imported-transform/verify-imported-transform.py'}),(C2,C3,{'apps/studio/src/r95_restore_imported_transform_tests.rs','scripts/r95-studio-imported-transform/verify-imported-transform.py'})]
assert set(carry['fixtureOnlyChangesExcludedFromCPUClosure'])=={i+'..'+j for i,j,_ in targets}
for i,j,ns in targets:
 rows=carry['fixtureOnlyChangesExcludedFromCPUClosure'][i+'..'+j];assert set(rows)==ns and not set(rows)&set(c)
 assert dict((n,s)for s,n in(l.split('\t')for l in git('diff','--name-status','--no-renames',i,j).decode().splitlines()))=={n:'M'for n in ns}
 for k,v in rows.items():
  before=git('show',i+':'+k);after=git('show',j+':'+k)
  assert v=={'before':{'gitBlob':blob(before),**pin(before)},'after':{'gitBlob':blob(after),**pin(after)}}
for k in c:
 first=git('ls-tree',C1,'--',k).split(b'\t')[0]
 assert all(git('ls-tree',h['commit'],'--',k).split(b'\t')[0]==first for h in chain),k
oldprefix=O1+':scripts/r95-view-depth-fog-old/'
links={'source.sha256':'canonical-source.sha256','bound-pins.json':'old-bound-pins.json'}
for k in('source.sha256','bound-pins.json','base-source.sha256','fixture-pins.json','cross-owner-pins.json','official-source.json','prior-r94.json','oracle.py','expected.json','raw_guard.py','verify-official.py'):
 assert git('show',oldprefix+k)==(P/links.get(k,k)).read_bytes(),k
fb=(P/'fixture-pins.json').read_bytes();xb=(P/'cross-owner-pins.json').read_bytes()
assert pin(fb)==old['source']['fixturePins'] and pin(xb)==old['source']['crossOwnerPins'] and pin((P/'old-bound-pins.json').read_bytes())==old['source']['boundPins']
fixtures,xc=strict(fb),strict(xb);assert len(fixtures)==4 and len(xc)==3 and set(c)==set(a)|set(fixtures)|set(xc)
for k,v in {**fixtures,**xc}.items():
 b=git('show',C3+':'+k);assert v=={'gitBlob':blob(b),**pin(b)} and c[k]==p[k]==v['sha256']
chb=(P/'preformat-changes.json').read_bytes();ch=strict(chb)
assert ch=={k:v for k,v in p.items()if c.get(k)!=v} and set(ch)=={'crates/tria-geometry/src/lib.rs','crates/tria-geometry/src/xyz.rs','crates/tria-math/src/curve.rs','crates/tria-render/src/lib.rs','crates/tria-render/src/raster.rs','crates/tria-render/src/view_depth_fog.rs'}
rb=(R/'scripts/r95-corrected-root/formatter-rows.json').read_bytes();rc=(R/'scripts/r95-corrected-root/formatter-receipt.json').read_bytes()
assert pin(rb)==f['rootRows'] and pin(rc)==f['rootReceipt']
rows=strict(rb);assert len(rows)==f['formatterRows'] and len({x['path']for x in rows})==len(rows) and sum(x['changed']for x in rows)==f['formatterChanged']
rr=strict(rc);assert rr['preformat']==pre and rr['tree']==pt and rr['helper']==f['formatterHelper']['commit']
commands=[{'phase':phase,'command':['cargo','fmt','--manifest-path',path,'--all']+(['--','--check']if phase=='check'else []),'status':0}for phase in('format','format-again','check')for path in('Cargo.toml','crates/tria-wgpu/Cargo.toml','crates/tria-wasm/Cargo.toml','apps/studio/Cargo.toml','apps/showcase-game/Cargo.toml')]
assert rr['commands']==commands
focused={q['path']:q for q in rows if q['path']in n}
assert focused==f['focusedFormatterRows'] and {k for k in p if p[k]!=n[k]}=={k for k,q in focused.items()if q['changed']}
for k,q in focused.items():
 before=git('show',pre+':'+k);after=git('show',norm+':'+k)
 assert q['before']==H(before)==p[k]and q['after']==H(after)==n[k]and q['before_bytes']==len(before)and q['after_bytes']==len(after)and q['before_blob']==blob(before)and q['after_blob']==blob(after)and q['changed']==(before!=after)
for k,h in n.items():
 q=R/k;b=q.read_bytes();assert q.is_file()and not q.is_symlink()and q.resolve()==q and H(b)==h and b==git('show',norm+':'+k)==git('show',head+':'+k)and blob(b)==git('rev-parse',norm+':'+k).decode().strip()
print(json.dumps({'schema':'tria-r95-view-depth-fog-corrected-source-v1','base':hist[0],'canonicalV1':chain[0],'oldHelperV1':chain[1],'canonicalV2':chain[2],'oldHelperV2':chain[3],'canonicalV3':chain[4],'oldHelperV3':chain[5],'preformat':f['preformat'],'normalized':f['normalized'],'helper':hi,'baseRows':374,'canonicalRows':381,'preformatRows':383,'normalizedRows':383,'baseSource':pin(ab),'canonicalSource':pin(cb),'preformatSource':pin(pb),'normalizedSource':pin(nb),'preformatChanges':pin(chb),'formatterOrigin':pin(fo),'oldScopeSourceCarryforward':pin(carryb),'oldActualCompact':pin(oldb),'priorR94Compact':pin(priorb),'priorOldSixTreesLiteral':True,'priorR94SevenTreesLiteral':True,'allCurrentGitAndDiskExact':True},sort_keys=True,indent=2))
