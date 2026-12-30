#!/usr/bin/env python3
"""Pure corrected R98 CPU source closure; all actual normalized bindings mandatory."""
import hashlib,json,os,pathlib,re,subprocess,sys
from pathlib import Path
ROOT=Path.cwd();HERE=Path(__file__).resolve().parent
P=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
EXACT_CROSS_OWNER=json.loads("{\"crates/tria-scene/src/scene.rs\":{\"after\":{\"bytes\":30166,\"sha256\":\"2dfd97a12d2bd6ad6559879bff804215d417e5f678ff8b9f73c49b25ccc67abc\"},\"before\":{\"bytes\":30079,\"sha256\":\"8b72d34f41840b595885a227b0eeb772402ef50186dff1753fe0ee7a64a42519\"},\"blob\":\"873650622e1fc04d202195be6a14354e43c7752a\",\"exactInverse\":true,\"literalSuffix\":\"\\n#[cfg(test)]\\nmod r98_world_matrix_controls;\\n\\n#[cfg(test)]\\nmod r98_world_matrix_tests;\\n\",\"status\":\"M\"},\"crates/tria-scene/src/scene/r98_world_matrix_controls.rs\":{\"after\":{\"bytes\":4053,\"sha256\":\"a164a3a98638ef92330f0253f31411bd0c986bd9f4a32bd63b73012a1e71191a\"},\"blob\":\"e8dd76ba2c510817bd4cb8522e42c780ee38d08e\",\"status\":\"A\"},\"crates/tria-scene/src/scene/r98_world_matrix_tests.rs\":{\"after\":{\"bytes\":8870,\"sha256\":\"462b9cc386f94d1868f73e08e6fb4e31acad447b2c94f8eba2ff90ca9d9ffc60\"},\"blob\":\"cd2e2f05e69594eee54e4be45e85f1dae5939a1e\",\"status\":\"A\"}}")
def need(v,m):
 if not v: raise ValueError(m)
def git(*a):
 return subprocess.check_output(['git',*a],cwd=ROOT,env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def ident(c,t,parents):
 b=git('cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines()
 need(hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and h[0]==b'tree '+t.encode() and [v[7:].decode()for v in h if v.startswith(b'parent ')]==parents,'exact raw identity '+c)
 return {'commit':c,'tree':t,'parents':parents,'raw':P(b)}
def manifest_rows(p):
 b=p.read_bytes();d={}
 for l in b.decode().splitlines():
  m=re.fullmatch(r'([0-9a-f]{64})  (.+)',l);need(m and m[2] not in d,'literal unique manifest '+str(p));q=pathlib.PurePosixPath(m[2]);need(q.as_posix()==m[2]and not q.is_absolute()and '..'not in q.parts,'safe manifest path');d[m[2]]=m[1]
 need(b==''.join(f'{v}  {k}\n'for k,v in sorted(d.items())).encode(),'canonical manifest order '+str(p))
 return b,d
def scope(c):
 tree=git('ls-tree','-r','--name-only','-z',c).decode().rstrip('\0').split('\0')
 return {n for n in tree if n in {'Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml'} or n.endswith('/Cargo.toml') or n.startswith(tuple('crates/'+k+'/'for k in ('tria-camera','tria-geometry','tria-math','tria-render','tria-scene')))}
def blob(c,n):
 return git('show',c+':'+n)
def rawrow(raw):
 m=json.loads(raw)
 # This unbound helper may only be bound to an explicitly selected root
 # actual formatter row shape. The complete root bytes are also pinned.
 return m
def rowmap(raw,shape):
 m=rawrow(raw)
 seq=m['rows'] if shape=='rows-list'else m if shape=='list'else None
 need(isinstance(seq,list),'exact bound formatter row collection schema')
 d={}
 for x in seq:
  need(isinstance(x,dict)and type(x.get('path'))is str and x['path']not in d,'unique formatter row path')
  d[x['path']]=x
 return d
def row_pin(r,key,shape):
 # Root's final exact row layout is chosen explicitly by the binder.
 if shape=='nested':p=r[key]
 elif shape=='flat-camel':p={'bytes':r[key+'Bytes'],'sha256':r[key+'Sha256']}
 elif shape=='flat-snake':
  need(type(r['changed'])is bool and r['changed']==(r['before']!=r['after']),'exact actual changed bit')
  p={'bytes':r[key+'_bytes'],'sha256':r[key]}
 else:raise ValueError('unbound formatter pin layout')
 need(set(p)=={'bytes','sha256'}and type(p['bytes'])is int and p['bytes']>=0 and re.fullmatch('[0-9a-f]{64}',p['sha256']),'exact formatter byte/hash row')
 return p
def main():
 x=json.loads((HERE/'source-pins.json').read_bytes())
 need(x['status']=='BOUND','unbound helper must fail closed')
 head=git('rev-parse','HEAD').decode().strip()
 need(head==os.environ['GITHUB_SHA'] and re.fullmatch('[0-9a-f]{40}',head),'actual hosted corrected checkout identity')
 need(not git('status','--porcelain','--untracked-files=no'),'no modified tracked bytes')
 base=x['acceptedMain'];ct=x['canonical'];old=x['oldHelper'];pp=x['productParent'];pre=x['preformat'];norm=x['normalized'];fmt=x['formatterHelper']
 need(base['commit']=='461e4883af1b18bb211d16abf94818899ffabd11'and base['tree']=='c61b7de3ba830896114483296b9b1de8b1bd1b1b'and ct['commit']=='072a357ee3d71b2f980ef3ae8e5e347e72c7f54d'and ct['tree']=='fe6867b98237bd60ed9629ca2531130405c8c418'and old['commit']=='b1ad7322931e9406515616c0775e513cdc41e2f2'and old['tree']=='0baeed6780c149bbf3c62c69b78fe0dbd4545259','exact previously admitted base/canonical/old actual helper')
 ids={}
 for k,p in [('acceptedMain',base),('canonical',ct),('oldHelper',old),('productParent',pp),('preformat',pre),('normalized',norm),('formatterHelper',fmt)]:
  ids[k]=ident(p['commit'],p['tree'],p['parents']);need(ids[k]==p,'direct exact bound commit '+k)
 need(ct['parents']==[base['commit']]and old['parents']==[ct['commit']]and pre['parents']==[pp['commit']]and norm['parents']==[pre['commit']]and fmt['parents']==[pre['commit']],'precise old and new formatter/normalized lineage')
 ht=git('rev-parse','HEAD^{tree}').decode().strip();hid=ident(head,ht,[norm['commit']])
 manifests={}
 for k in ('base','canonical','preformat','normalized'):
  f=HERE/(k+'-source.sha256');raws,ms=manifest_rows(f);need(P(raws)==x['manifests'][k],'complete exact bound '+k+' manifest');manifests[k]=ms
 bm,cm,pm,nm=[manifests[k]for k in ('base','canonical','preformat','normalized')]
 need(len(bm)==401 and len(cm)==409 and set(bm)==scope(base['commit'])and set(cm)==scope(ct['commit'])==scope(old['commit'])==scope(pp['commit'])and set(pm)==scope(pre['commit'])==scope(norm['commit'])==set(nm)==scope(head),'complete historical and current focused compiler closures')
 for k,commit in [('base',base['commit']),('canonical',ct['commit']),('preformat',pre['commit']),('normalized',norm['commit'])]:
  for n,h in manifests[k].items():need(P(blob(commit,n))['sha256']==h,'exact full '+k+' source '+n)
 for n,h in cm.items():need(blob(old['commit'],n)==blob(ct['commit'],n)==blob(pp['commit'],n),'all old actual canonical and product-parent focused source literal '+n)
 need(blob(old['commit'],'scripts/r98-static-frustum-old/base-source.sha256')==(HERE/'base-source.sha256').read_bytes()and blob(old['commit'],'scripts/r98-static-frustum-old/canonical-source.sha256')==(HERE/'canonical-source.sha256').read_bytes()and P(blob(old['commit'],'scripts/r98-static-frustum-old/source-pins.json'))=={'bytes':1932,'sha256':'37d16e9cb6a88c64c6857b912189ff12711b53c9fc7b919c676d96cea61b6f8b'},'exact earlier actual old helper source manifest bytes')
 need(scope(fmt['commit'])==set(pm)and all(blob(fmt['commit'],n)==blob(pre['commit'],n)for n in pm),'formatter helper carries exact preformat focused source')
 for n,h in nm.items():need(blob(head,n)==blob(norm['commit'],n)==(ROOT/n).read_bytes(),'all current actual normalized source direct literal '+n)
 # First frozen CPU/scene test-only historical canonical inverse.
 fixtures=json.loads((HERE/'fixture-pins.json').read_bytes());need(len(fixtures)==7,'seven own immutable fixtures')
 nd='crates/tria-render/src/raster.rs';need(fixtures[nd]['status']=='M'and fixtures[nd]['exactInverse']is True,'frozen raster registration')
 cross=EXACT_CROSS_OWNER;own={n for n,v in fixtures.items()if v['status']=='A'};crossa={n for n,v in cross.items()if v['status']=='A'}
 need(set(cm)==set(bm)|own|crossa and len(own)==6,'exact accepted-to-old focused source difference')
 for n in cm:
  if n in fixtures:
   f=fixtures[n];raw=blob(ct['commit'],n);need(P(raw)==f['after']and hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==f['blob'],'exact frozen historic fixture '+n)
   if f['status']=='M':need(blob(base['commit'],n)+f['literalSuffix'].encode()==raw and P(blob(base['commit'],n))==f['before'],'exact own old cfg registration inverse')
  elif n in cross:
   f=cross[n];raw=blob(ct['commit'],n);need(P(raw)==f['after']and hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==f['blob'],'exact cross old test-only fixture')
   if f['status']=='M':need(blob(base['commit'],n)+f['literalSuffix'].encode()==raw and P(blob(base['commit'],n))==f['before'],'exact cross old cfg registration inverse')
  else:need(cm[n]==bm[n]and blob(ct['commit'],n)==blob(base['commit'],n),'unchanged accepted historical source '+n)
 # Preformat changes are exactly the independently approved own product
 # and cross-owner source closure, not arbitrary current paths.
 product_raw=(HERE/'product-pins.json').read_bytes();product=json.loads(product_raw)
 need(P(product_raw)==x['productPins']and set(product)=={'crates/tria-render/src/lib.rs','crates/tria-render/src/raster.rs','crates/tria-render/src/frustum_culling.rs'},'three exact own product-only paths')
 crossproduct=x['approvedCrossProduct'];need(not set(product)&set(crossproduct),'separately authorized cross-owner source changes')
 allowed={**product,**crossproduct};changed={n for n in set(cm)|set(pm)if cm.get(n)!=pm.get(n)}
 need(changed==set(allowed),'every preformat focused change explicitly authorized')
 for n,p in allowed.items():
  raw=blob(pre['commit'],n);after=p['after'];need(P(raw)=={k:after[k]for k in ('bytes','sha256')}and hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()==after['blob'],'exact preformat approved change '+n)
  if p['status']=='M':
   oldb=blob(ct['commit'],n);before=p['before'];need(n in cm and P(oldb)=={k:before[k]for k in ('bytes','sha256')}and hashlib.sha1(b'blob '+str(len(oldb)).encode()+b'\0'+oldb).hexdigest()==before['blob'],'exact preformat previous bytes '+n)
  else:need(p['status']=='A'and n not in cm and p['before']is None,'exact preformat addition '+n)
 for n in set(pm)-set(allowed):need(blob(pre['commit'],n)==blob(ct['commit'],n),'literal preformat unchanged '+n)
 # Formatter witness is rooted in the actual full rows; every focused
 # actual row is carried byte-identically, and every other focused file
 # is unchanged. No formatter runtime or inferred formatting here.
 root=ROOT/'scripts/r98-corrected-root'
 need(set(x['rootPins'])=={'verify.sh','old-scoped-admission.json','formatter-rows.json','formatter-receipt.json'},'exact all mandatory root input pins')
 for n,p in x['rootPins'].items():need(P((root/n).read_bytes())==p and (root/n).read_bytes()==blob(head,str((root/n).relative_to(ROOT))),'literal root actual formatter/admission/wrapper '+n)
 focusraw=(HERE/'formatter-focus.json').read_bytes();f=json.loads(focusraw);need(P(focusraw)==x['formatterFocus'],'exact focused actual formatter rows')
 rootrows=rowmap((root/'formatter-rows.json').read_bytes(),x['rowCollectionShape'])
 focus={n:v for n,v in rootrows.items()if n in pm};need(focus==f and set(pm)==set(nm),'exact all actual focused formatter rows')
 for n,v in focus.items():
  need(row_pin(v,'before',x['rowPinShape'])==P(blob(pre['commit'],n)) and row_pin(v,'after',x['rowPinShape'])==P(blob(norm['commit'],n)),'formatter actual before/after exact '+n)
 for n in set(pm)-set(focus):need(pm[n]==nm[n]and blob(pre['commit'],n)==blob(norm['commit'],n),'no implicit formatter changes '+n)
 hist=json.loads((HERE/'old-r98-identity.json').read_bytes());need(hist['original']['run']==52680421024 and hist['original']['job']==163033389708 and hist['original']['artifact']==18210524328 and hist['original']['terminal']=='SUCCESS','old actual separate accepted original')
 print(json.dumps({'schema':'r98-corrected-cpu-current-source-v1',**ids,'helper':hid,'baseRows':len(bm),'canonicalRows':len(cm),'preformatRows':len(pm),'currentRows':len(nm),'manifests':x['manifests'],'ownProductPaths':sorted(product),'crossProductPaths':sorted(crossproduct),'formatterFocusedRows':len(focus),'actualRootPins':x['rootPins'],'allCurrentGitAndDiskLiteral':True,'previousOldActual':hist,'priorOriginalArchivePhysicallyRereadNow':False},sort_keys=True,indent=2))
if __name__=='__main__':main()
