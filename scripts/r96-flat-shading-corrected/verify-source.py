#!/usr/bin/env python3
"""Exact historical accepted and old scope, current normalized source and actual formatter joins."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd().resolve();P=R/'scripts/r96-flat-shading-corrected'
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
BASE='d7da43f150bd43a88bb3b0325ce34152840814c6';CAND='7e6af450d0ca9b3cb2981cd956347fc719072e8a';PREV='0731e1a952ef822f22d5fb06f9b22034133d00d1'
N='bfae96e64d42de842e57aca5f409b1b2f1ca1697';NH='a86d457707efead56cd057b21d0b69aea4713b07'
C1='7b95a74b82483605d5a48d68efc9426ca6cbc601';O1='9493710f6c0c87c9ad4273486def7e5ae64c3e49';O2='153e315884b2743e609c86856f6a74b991c5b779';C3='16052fdee92c183db97ee680232a52a4716eabbf';C4='bba91041f6e66e7aeda3653d8ce0d0a5c39e5c79'
hist=[ident(c)for c in(BASE,CAND,N,NH)]
assert hist[0]['tree']==hist[1]['tree']=='db55b58e6f302ae1adfcb36ed650deeb72778d31' and hist[0]['parents']==[PREV,CAND] and hist[1]['parents']==[N] and hist[3]['parents']==[N]
oldchain=[ident(c)for c in(BASE,C1,O1,O2)]
assert [x['parents']for x in oldchain[1:]]==[[BASE],[C1],[C1]] and [x['tree']for x in oldchain[1:]]==['2d93a058a61005eedf65e9984d922b32a26387ca','3ccb25f3a29cb3d59e25d6f665285d917742f564','45b29d8ff53f177899ee5ac9368bb3380c8b0e8f']
sibs=[ident(c)for c in(C1,C3,C4)]
assert [x['parents']for x in sibs]==[[BASE],[BASE],[BASE]] and [x['tree']for x in sibs]==['2d93a058a61005eedf65e9984d922b32a26387ca','7cce0fec5f1d722b681f9193cdd1e35ce343dfdc','a2e96d9635c45e06477097aca02c879badaf15ec']
head=git('rev-parse','HEAD').decode().strip();hi=ident(head)
assert head==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=all')
fo=(P/'formatter-origin.json').read_bytes();f=strict(fo)
assert f['schema']=='tria-r96-flat-shading-formatter-origin-v1' and f['actualFormatterConclusion']=='success' and f['allActualFormatterRowsExact'] is True
pre,pt=f['preformat']['commit'],f['preformat']['tree'];norm,nt=f['normalized']['commit'],f['normalized']['tree']
assert ident(pre)=={'commit':pre,'tree':pt,'parents':[C4]} and ident(norm)=={'commit':norm,'tree':nt,'parents':[pre]} and hi['parents']==[norm] and ident(f['formatterHelper']['commit'])=={'commit':f['formatterHelper']['commit'],'tree':f['formatterHelper']['tree'],'parents':[pre]}
ab,a=manifest('base-source.sha256');cb,c=manifest('canonical-source.sha256');pb,p=manifest('preformat-source.sha256');nb,n=manifest('normalized-source.sha256')
assert pin(ab)=={'bytes':43257,'sha256':'40ca15b3c1d8e897d34657c347b296df7d4e3c3711f8ffcccdb616cff2bc1ee8'} and pin(cb)=={'bytes':44086,'sha256':'714f47becf1973617fa90af66845b12f2c69f3394f386de9c17e36a4fd199c17'} and pin(pb)==f['preformatSource'] and pin(nb)==f['normalizedSource']
assert len(a)==383 and len(c)==390 and len(p)==len(n)==f['focusedSourceRows'] and set(p)==set(n)==set(c)|set(f['approvedFocusedAdditions']) and all(c[k]==v for k,v in a.items())
for h in hist:snap(h['commit'],a)
for h in oldchain[1:]+sibs[1:]:snap(h['commit'],c)
for ref,rows in((pre,p),(norm,n),(head,n)):snap(ref,rows)
carryb=(P/'carryforward.json').read_bytes();oldb=(P/'prior-r96-old.json').read_bytes();priorb=(P/'prior-r95.json').read_bytes()
assert pin(carryb)=={'bytes':4537,'sha256':'8b5b4a7844639caf1936ae3f0b3e5f1f8874fcc56940986d8b3ae22206f088e9'} and pin(oldb)=={'bytes':284035,'sha256':'fa43159fcd8125d0ba482548710a8122af3cc3ff760b171332de2641b49425b0'} and pin(priorb)=={'bytes':164387,'sha256':'262491cfaadd516b34686fadd77624c6b369e1a7232f50b2fc17a9d83b71d02a'}
carry,old,prior=map(strict,(carryb,oldb,priorb));osrc=old['actual']['source']
assert carry['oldActualIdentity']==oldchain==old['sourceIdentity'] and carry['canonicalSiblings']==sibs and carry['effectiveCanonical']==sibs[-1] and carry['focusedSource']==pin(cb)==osrc['canonicalSource'] and carry['baseSource']==pin(ab)==osrc['baseSource'] and osrc['canonical']==oldchain[1] and osrc['helper']==oldchain[3] and prior['focusedSource']==pin(ab) and prior['sourceChain']==hist and carry['priorIndependentActual']==old['independentReceipt']
assert carry['oldSourceOnly'] is carry['noRepeatedCPUOldRuntime'] is carry['all390FocusedSourceExact'] is True
excluded={'crates/tria-wgpu/tests/r96_gpu_view_depth_fog_support/mod.rs','scripts/r96-gpu-view-depth-fog/verify.py'}
targets=[(C1,C3),(C3,C4)]
assert set(carry['fixtureOnlyChangesExcludedFromCPUClosure'])=={i+'..'+j for i,j in targets}
for i,j in targets:
 rows=carry['fixtureOnlyChangesExcludedFromCPUClosure'][i+'..'+j]
 assert set(rows)==excluded and not excluded&set(c)
 assert dict((n,s)for s,n in(l.split('\t')for l in git('diff','--name-status','--no-renames',i,j).decode().splitlines()))=={n:'M'for n in excluded}
 for k,v in rows.items():
  before=git('show',i+':'+k);after=git('show',j+':'+k)
  assert v=={'before':{'gitBlob':blob(before),**pin(before)},'after':{'gitBlob':blob(after),**pin(after)}}
# Recovery was a same-canonical sibling containing only rewritten workflow.
assert git('diff','--name-status','--no-renames',O1,O2).decode()=='M\t.github/workflows/ci.yml\n'
for k in c:
 first=git('ls-tree',C1,'--',k).split(b'\t')[0]
 assert all(git('ls-tree',h['commit'],'--',k).split(b'\t')[0]==first for h in oldchain[1:]+sibs[1:]),k
oldprefix=O2+':scripts/r96-flat-shading-old/'
links={'source.sha256':'canonical-source.sha256','bound-pins.json':'old-bound-pins.json'}
for k in('source.sha256','bound-pins.json','base-source.sha256','fixture-pins.json','cross-owner-pins.json','official-source.json','prior-r95.json','oracle.py','expected.json','raw_guard.py','verify-official.py'):
 raw=(P/links.get(k,k)).read_bytes()
 assert git('show',oldprefix+k)==raw==git('show',O1+':scripts/r96-flat-shading-old/'+k),k
fb=(P/'fixture-pins.json').read_bytes();xb=(P/'cross-owner-pins.json').read_bytes()
assert pin(fb)==osrc['fixturePins'] and pin(xb)==osrc['crossOwnerPins'] and pin((P/'old-bound-pins.json').read_bytes())==osrc['boundPins']
fixtures,xc=strict(fb),strict(xb);assert len(fixtures)==4 and len(xc)==3 and set(c)==set(a)|set(fixtures)|set(xc)
for k,v in {**fixtures,**xc}.items():
 b=git('show',C4+':'+k);assert v=={'gitBlob':blob(b),**pin(b)} and c[k]==p[k]==v['sha256']
chb=(P/'preformat-changes.json').read_bytes();ch=strict(chb)
assert ch=={k:v for k,v in p.items()if c.get(k)!=v} and sorted(ch)==f['approvedFocusedProductPaths'] and sorted(set(p)-set(c))==f['approvedFocusedAdditions']
assert {'crates/tria-render/src/lib.rs','crates/tria-render/src/raster.rs','crates/tria-render/src/flat_shading.rs'}<=set(ch)
rb=(R/'scripts/r96-corrected-root/formatter-rows.json').read_bytes();rc=(R/'scripts/r96-corrected-root/formatter-receipt.json').read_bytes()
assert pin(rb)==f['rootRows'] and pin(rc)==f['rootReceipt'] and pin((R/'scripts/r96-corrected-root/old-scoped-admission.json').read_bytes())==f['oldScopedAdmission'] and pin((R/'scripts/r96-corrected-root/verify.sh').read_bytes())==f['rootGuard']
rows=strict(rb);assert len(rows)==f['formatterRows'] and len({x['path']for x in rows})==len(rows) and sum(x['changed']for x in rows)==f['formatterChanged']
rr=strict(rc);assert rr['preformat']==pre and rr['tree']==pt and rr['helper']==f['formatterHelper']['commit']
commands=[{'phase':phase,'command':['cargo','fmt','--manifest-path',path,'--all']+(['--','--check']if phase=='check'else []),'status':0}for phase in('format','format-again','check')for path in('Cargo.toml','crates/tria-wgpu/Cargo.toml','crates/tria-wasm/Cargo.toml','apps/studio/Cargo.toml','apps/showcase-game/Cargo.toml')]
assert rr['commands']==commands
focused={q['path']:q for q in rows if q['path']in n}
assert focused==f['focusedFormatterRows'] and {k for k in p if p[k]!=n[k]}=={k for k,q in focused.items()if q['changed']}
for k,q in focused.items():
 before=git('show',pre+':'+k);after=git('show',norm+':'+k)
 assert q['before']==H(before)==p[k] and q['after']==H(after)==n[k] and q['before_bytes']==len(before) and q['after_bytes']==len(after) and q['before_blob']==blob(before) and q['after_blob']==blob(after) and q['changed']==(before!=after)
for k,h in n.items():
 q=R/k;b=q.read_bytes();assert q.is_file()and not q.is_symlink()and q.resolve()==q and H(b)==h and b==git('show',norm+':'+k)==git('show',head+':'+k)and blob(b)==git('rev-parse',norm+':'+k).decode().strip()
print(json.dumps({'schema':'tria-r96-flat-shading-corrected-source-v1','base':hist[0],'canonicalV1':oldchain[1],'oldHelperV1':oldchain[2],'oldRecoveryHelper':oldchain[3],'canonicalV3':sibs[1],'effectiveCanonical':sibs[2],'preformat':f['preformat'],'normalized':f['normalized'],'helper':hi,'baseRows':383,'canonicalRows':390,'preformatRows':len(p),'normalizedRows':len(n),'baseSource':pin(ab),'canonicalSource':pin(cb),'preformatSource':pin(pb),'normalizedSource':pin(nb),'preformatChanges':pin(chb),'formatterOrigin':pin(fo),'oldScopeSourceCarryforward':pin(carryb),'oldActualCompact':pin(oldb),'priorR95Compact':pin(priorb),'priorOldFocusedTreesLiteral':True,'priorR95FourTreesLiteral':True,'allCurrentGitAndDiskExact':True},sort_keys=True,indent=2))
