#!/usr/bin/env python3
"""Exact preformat/canonical/actual old identity and selected normalized source closure."""
import hashlib,json,os,pathlib,subprocess
R=pathlib.Path.cwd().resolve();P=R/'scripts/r94-classic-direct-corrected'
BASE='3b525c95b7b272b73f0997abf4ec4d05ad6b2012';BT='cf855da086c16c0bd4e1155e61cb7d9a460918e1'
CAND='aa903e4343b900a142ff1ce402ca76859b259e49';PREV='5bfa7b5177bfd65b0f041a8860b88cca199b2974'
V1='d3a90af81661d5ac10ca9b97020cd17813b21905';T1='2d1863b594547b0ccc7e087f597107ce52704a9c'
OLD='2ed0851f086b6244fce3dbefab9ddbe9a65bbe33';OT='ad44865967da05d7140455ae8ad9968d3deb127c'
V2='47822bead80a53b0fcc87c689fd6da8e2aef0507';T2='007f6346ba5d4c6b2ab2ddf7257ea3159bd61ff2'
H2='c7fa74f547561ffe374492d1af94459e6081290e';HT2='fd1f89a54a89d3f88d7565b1e16631c1029a2cd4'
PN='08f95888fa998e71b53ec1f8126ebb83161a8c0d';PNT='c11579e969636ab19bb39c03b2a3ba5d9b100351';PNP='3072031c3a5fe9d6f51536fbb5ae01f523f7ac5b'
PH='0aa3a94d5da6ee08b0080fe04f8872b22152246b';PHT='aacf8c2cea5d39516aaab2123ce5f357cf4bda41'
PRE_TREE='59cc6a500eb202373ddf4483c1d78708afc41c65'
H=lambda b:hashlib.sha256(b).hexdigest()
pin=lambda b:{'bytes':len(b),'sha256':H(b)}
blob=lambda b:hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()
def git(*a):return subprocess.check_output(['git',*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def ident(c,t,parents):
 b=git('cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines()
 assert hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and h[0]==b'tree '+t.encode()and [x[7:].decode()for x in h if x.startswith(b'parent ')]==parents
 return {'commit':c,'tree':t,'parents':parents,'object':pin(b)}
def focus(ref):
 return sorted(n for n in git('ls-tree','-rz','--name-only',ref).decode().rstrip('\0').split('\0')if n.startswith(tuple('crates/tria-'+x+'/'for x in ('render','math','geometry','camera','scene')))or n.endswith('/Cargo.toml')or n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'}or n.startswith('.cargo/'))
def manifest(name):
 b=(P/name).read_bytes();d={}
 assert b.endswith(b'\n')
 for row in b.decode().splitlines():
  h,n=row.split('  ',1)
  assert len(h)==64 and all(x in'0123456789abcdef'for x in h)and n not in d and n==pathlib.PurePosixPath(n).as_posix()and not n.startswith('/')and '..'not in pathlib.PurePosixPath(n).parts
  d[n]=h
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
head,ht=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
assert head==os.environ['GITHUB_SHA'] and not git('status','--porcelain','--untracked-files=all')
fo=(P/'formatter-origin.json').read_bytes();f=strict(fo)
assert f['schema']=='tria-r94-classic-direct-formatter-origin-v1'and f['actualFormatterConclusion']=='success'and f['allActualFormatterRowsExact']is True
pre,pt=f['preformat']['commit'],f['preformat']['tree'];norm,nt=f['normalized']['commit'],f['normalized']['tree']
assert pt==PRE_TREE
i1=ident(V1,T1,[BASE]);io=ident(OLD,OT,[V1]);i2=ident(V2,T2,[V1]);ih2=ident(H2,HT2,[V2])
ident(BASE,BT,[PREV,CAND]);ident(CAND,BT,[PREV]);ident(PN,PNT,[PNP]);ident(PH,PHT,[PN]);ident(pre,pt,[V2]);ident(norm,nt,[pre]);ident(head,ht,[norm])
ident(f['formatterHelper']['commit'],f['formatterHelper']['tree'],[pre])
ab,a=manifest('base-source.sha256');cb,c=manifest('canonical-source.sha256');pb,p=manifest('preformat-source.sha256');nb,n=manifest('normalized-source.sha256')
assert pin(ab)=={'bytes':41256,'sha256':'37c6849dc1f148191690b4382774647dc699dde0ece6423960259382e68408b6'} and pin(cb)=={'bytes':42108,'sha256':'4a519658983a414bc5947e08de5b555a0ab0919d8ae72a9cb271ba17b8590aff'} and pin(pb)=={'bytes':42215,'sha256':'7634d66dc8499cda4c39134ee64c16fa30d319c82135ba6ef36982b107996c88'} and pin(nb)==f['normalizedSource']
assert len(a)==366 and len(c)==373 and len(p)==len(n)==374 and set(p)==set(n)==set(c)|{'crates/tria-render/src/classic_direct.rs'} and all(c[k]==v for k,v in a.items())
for ref,rows in [(BASE,a),(CAND,a),(PN,a),(PH,a),(V1,c),(OLD,c),(V2,c),(H2,c),(pre,p),(norm,n),(head,n)]:snap(ref,rows)
carryb=(P/'carryforward.json').read_bytes();oldb=(P/'prior-r94-old.json').read_bytes();priorb=(P/'prior-r93.json').read_bytes()
assert pin(carryb)=={'bytes':10146,'sha256':'a728c0311cc096b3d918f6bb0820db573bf7fa38544a7bbb311b7c1fc6aecc17'} and pin(oldb)=={'bytes':357232,'sha256':'91f4e646c4edd6d215883a4c6ec578ae3f9c4a656a6fc950842bc614adf55f6e'} and pin(priorb)=={'bytes':176964,'sha256':'259a7dbee57ac73fee5773d5a1cc33df47005c58e953f0f10c3adcc08900adc4'}
carry,old,prior=map(strict,(carryb,oldb,priorb))
assert carry['sourceChain']==[i1,io,i2,ih2] and carry['currentFocusManifest']==pin(cb) and carry['retainedSourceManifest']==pin(ab) and old['source']['canonicalSource']==pin(cb) and old['source']['baseSource']==pin(ab) and prior['focusedSource']==pin(ab) and old['sourceCarryforward']==pin(carryb)
# Exact two approved V2 test-only changes, outside the full CPU source closure.
changes=git('diff','--name-status','--no-renames',V1,V2).decode().splitlines()
assert changes==['M\t'+k for k in sorted(carry['canonicalV1ToV2Only'])]
for k,v in carry['canonicalV1ToV2Only'].items():
 before=git('show',V1+':'+k);after=git('show',V2+':'+k)
 assert {'gitBlob':blob(before),**pin(before)}==v['before'] and {'gitBlob':blob(after),**pin(after)}==v['after'] and k not in c and v['inverseExact']
 if k.endswith('.rs'):assert after.count(b'super::r94_texture_material_uses_controls::image(')==3 and after.replace(b'super::r94_texture_material_uses_controls::image(',b'image(')==before
 else:assert before.count(rb'\)\)"')==1 and before.replace(rb'\)\)"',rb'\)"')==after
old_prefix=OLD+':scripts/r94-classic-direct-old/'
for k,local in [('source.sha256','canonical-source.sha256'),('base-source.sha256','base-source.sha256'),('fixture-pins.json','fixture-pins.json'),('cross-owner-pins.json','cross-owner-pins.json'),('official-source.json','official-source.json'),('prior-r93.json','prior-r93.json'),('oracle.py','oracle.py'),('expected.json','expected.json'),('raw_guard.py','raw_guard.py'),('verify-official.py','verify-official.py')]:
 assert git('show',old_prefix+k)==(P/local).read_bytes(),k
fb=(P/'fixture-pins.json').read_bytes();xb=(P/'cross-owner-pins.json').read_bytes();assert pin(fb)==old['source']['fixturePins'] and pin(xb)==old['source']['crossOwnerPins']
fixtures,xc=strict(fb),strict(xb);assert len(fixtures)==4 and len(xc)==3 and set(c)==set(a)|set(fixtures)|set(xc)
for k,v in {**fixtures,**xc}.items():
 b=git('show',V2+':'+k);assert v=={'gitBlob':blob(b),**pin(b)} and c[k]==p[k]==v['sha256']
chb=(P/'preformat-changes.json').read_bytes();assert pin(chb)=={'bytes':643,'sha256':'f95d4b9c8eff115f091e0100b97816835fab93126832eba5fc22d9780233347d'}
assert strict(chb)=={k:v for k,v in p.items()if c.get(k)!=v}
assert set(strict(chb))=={'crates/tria-geometry/src/formats.rs','crates/tria-geometry/src/lib.rs','crates/tria-math/src/curve.rs','crates/tria-render/src/classic_direct.rs','crates/tria-render/src/lib.rs','crates/tria-render/src/raster.rs'}
rb=(R/'scripts/r94-corrected-root/formatter-rows.json').read_bytes();rc=(R/'scripts/r94-corrected-root/formatter-receipt.json').read_bytes()
assert pin(rb)==f['rootRows'] and pin(rc)==f['rootReceipt']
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
 q=R/k;b=q.read_bytes();assert q.is_file()and not q.is_symlink()and q.resolve()==q and H(b)==h and b==git('show',norm+':'+k)==git('show',head+':'+k) and blob(b)==git('rev-parse',norm+':'+k).decode().strip()
print(json.dumps({'schema':'tria-r94-classic-direct-corrected-source-v1','base':{'commit':BASE,'tree':BT},'canonicalV1':{'commit':V1,'tree':T1},'canonicalV2':i2,'priorOldHelper':{'commit':OLD,'tree':OT},'targetedOldV2Helper':{'commit':H2,'tree':HT2},'preformat':f['preformat'],'normalized':f['normalized'],'helper':{'commit':head,'tree':ht},'baseRows':366,'canonicalRows':373,'preformatRows':374,'normalizedRows':374,'baseSource':pin(ab),'canonicalSource':pin(cb),'preformatSource':pin(pb),'normalizedSource':pin(nb),'preformatChanges':pin(chb),'formatterOrigin':pin(fo),'oldScopeSourceCarryforward':pin(carryb),'priorOldSourceLiteral':True,'allCurrentGitAndDiskExact':True},sort_keys=True,indent=2))
