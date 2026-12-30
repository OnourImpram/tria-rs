#!/usr/bin/env python3
"""Pure corrected R99 CPU source closure; all actual normalized bindings mandatory."""
import hashlib,importlib.util,json,os,pathlib,re,subprocess,sys
from pathlib import Path
ROOT=Path.cwd();HERE=Path(__file__).resolve().parent
P=lambda b:{'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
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
 need(base['commit']=='e8d8e5d8414bf35f493b0afe686c2fd4e94a31a6'and base['tree']=='acf18318eb029c753c62fce635bb7348dee7d4f6'and ct['commit']=='5134efd9b883f93dea8a60bb6629c37dfccf39ee'and ct['tree']=='3c7f7c348218fc70bccb0d522f438f1f5fbedce0'and old['commit']=='a232e404c98605c06f14fa53a438f551a423cea3'and old['tree']=='d4c227a924414aba084e4178be423a6706bee7ad','exact previously admitted base/canonical/old actual helper')
 ids={}
 for k,p in [('acceptedMain',base),('canonical',ct),('oldHelper',old),('productParent',pp),('preformat',pre),('normalized',norm),('formatterHelper',fmt)]:
  ids[k]=ident(p['commit'],p['tree'],p['parents']);need(ids[k]==p,'direct exact bound commit '+k)
 need(ct['parents']==[base['commit']]and old['parents']==[ct['commit']]and pre['parents']==[pp['commit']]and norm['parents']==[pre['commit']]and fmt['parents']==[pre['commit']],'precise old and new formatter/normalized lineage')
 ht=git('rev-parse','HEAD^{tree}').decode().strip();hid=ident(head,ht,[norm['commit']])
 manifests={}
 for k in ('base','canonical','preformat','normalized'):
  f=HERE/(k+'-source.sha256');raws,ms=manifest_rows(f);need(P(raws)==x['manifests'][k],'complete exact bound '+k+' manifest');manifests[k]=ms
 bm,cm,pm,nm=[manifests[k]for k in ('base','canonical','preformat','normalized')]
 need(len(bm)==410 and len(cm)==418 and set(bm)==scope(base['commit'])and set(cm)==scope(ct['commit'])==scope(old['commit'])==scope(pp['commit'])and set(pm)==scope(pre['commit'])==scope(norm['commit'])==set(nm)==scope(head),'complete historical and current focused compiler closures')
 for k,commit in [('base',base['commit']),('canonical',ct['commit']),('preformat',pre['commit']),('normalized',norm['commit'])]:
  for n,h in manifests[k].items():need(P(blob(commit,n))['sha256']==h,'exact full '+k+' source '+n)
 for n,h in cm.items():need(blob(old['commit'],n)==blob(ct['commit'],n)==blob(pp['commit'],n),'all old actual canonical and product-parent focused source literal '+n)
 # Literal historical owner source and exact all 418 old compiler closure.
 oldscope='scripts/r99-local-light-list-old/'
 for n in ('base-source.sha256','canonical-source.sha256','fixture-pins.json','prior-r98-identity.json','prior-r98-compact.json.gz','expected.json','raw_guard.py'):
  need(blob(old['commit'],oldscope+n)==(HERE/n).read_bytes(),'literal exact earlier admitted source/helper '+n)
 for n,q in [('source-pins.json','old-bound-source-pins.json'),('helper-pins.sha256','old-helper-pins.sha256'),('verify.py','old_verify.py'),('verify-source.py','old_source_guard.py')]:
  need(blob(old['commit'],oldscope+n)==(HERE/q).read_bytes(),'literal exact earlier admitted verifier or pin '+n)
 need(P((HERE/'old-bound-source-pins.json').read_bytes())=={'bytes':2488,'sha256':'aa2a147f97d2a7a3fbbd6a863547a92f9c9d161b6c658ba79a629de4874eb6ac'},'exact original old bound source identity')
 need(P((HERE/'old-helper-pins.sha256').read_bytes())=={'bytes':1278,'sha256':'4b30b3cacdb121df7faae220331dfc29d62ff6acea08a137223275f559be750a'},'exact original old owner manifest')
 spec=importlib.util.spec_from_file_location('old_source_guard',HERE/'old_source_guard.py');guard=importlib.util.module_from_spec(spec);spec.loader.exec_module(guard)
 oldx=json.loads((HERE/'old-bound-source-pins.json').read_bytes())
 oldout,oldmanifest=guard.check_binding(oldx,ct['commit'],disk=True)
 need(oldout['currentRows']==418 and oldout['baseRows']==410 and oldmanifest==(HERE/'canonical-source.sha256').read_bytes(),'complete old test-only direct source inverse via original literal guard')
 need(scope(fmt['commit'])==set(pm)and all(blob(fmt['commit'],n)==blob(pre['commit'],n)for n in pm),'formatter helper carries exact preformat focused source')
 for n,h in nm.items():need(blob(head,n)==blob(norm['commit'],n)==(ROOT/n).read_bytes(),'all current actual normalized source direct literal '+n)
 # Preformat changes are exactly the independently approved own product
 # and cross-owner source closure, not arbitrary current paths.
 product_raw=(HERE/'product-pins.json').read_bytes();product=json.loads(product_raw)
 need(P(product_raw)==x['productPins']and set(product)=={'crates/tria-render/src/lib.rs','crates/tria-render/src/raster.rs','crates/tria-render/src/local_light_lists.rs'},'three exact own product-only paths')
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
 root=ROOT/'scripts/r99-corrected-root'
 need(set(x['rootPins'])=={'verify.sh','old-independent-ledger.json','formatter-rows.json','formatter-receipt.json'},'exact all mandatory root input pins')
 for n,p in x['rootPins'].items():need(P((root/n).read_bytes())==p and (root/n).read_bytes()==blob(head,str((root/n).relative_to(ROOT))),'literal root actual formatter/admission/wrapper '+n)
 focusraw=(HERE/'formatter-focus.json').read_bytes();f=json.loads(focusraw);need(P(focusraw)==x['formatterFocus'],'exact focused actual formatter rows')
 rootrows=rowmap((root/'formatter-rows.json').read_bytes(),x['rowCollectionShape'])
 focus={n:v for n,v in rootrows.items()if n in pm};need(focus==f and set(pm)==set(nm),'exact all actual focused formatter rows')
 for n,v in focus.items():
  need(row_pin(v,'before',x['rowPinShape'])==P(blob(pre['commit'],n)) and row_pin(v,'after',x['rowPinShape'])==P(blob(norm['commit'],n)),'formatter actual before/after exact '+n)
 for n in set(pm)-set(focus):need(pm[n]==nm[n]and blob(pre['commit'],n)==blob(norm['commit'],n),'no implicit formatter changes '+n)
 ledger=json.loads((root/'old-independent-ledger.json').read_bytes())
 hist=json.loads((HERE/'old-r99-identity.json').read_bytes())
 need(P((root/'old-independent-ledger.json').read_bytes())=={'bytes':6464,'sha256':'9d5400b3150f58bdee75b6943714030838641aa1c0d1b8d09bbe3a386f46d43d'}and ledger['accepted']is True and ledger['allJobsSuccess']is True and ledger['run']==52723094718 and ledger['canonical']=={'commit':ct['commit'],'tree':ct['tree']}and ledger['oldHelper']=={'commit':old['commit'],'tree':old['tree']},'exact public all-old scope admission')
 cpu=ledger['scopes']['cpu'];need(cpu['accepted']is True and cpu['independent']==hist['independentReceipt']=={'bytes':255473,'sha256':'ab216ac40c482a2c51fe112c1ae271a405da358b3667f084593325b08fd8f7bd'}and cpu['jobs']==[163173987061]and cpu['artifacts'][0]=={'id':18229865451,'name':'r99-old-local-light-list-proof',**hist['original']['archive']}and hist['original']['run']==52723094718 and hist['original']['job']==163173987061 and hist['original']['artifact']==18229865451 and hist['original']['terminal']=='SUCCESS','exact admitted genuine CPU original and public ledger')
 print(json.dumps({'schema':'r99-corrected-cpu-current-source-v1',**ids,'helper':hid,'baseRows':len(bm),'canonicalRows':len(cm),'preformatRows':len(pm),'currentRows':len(nm),'manifests':x['manifests'],'ownProductPaths':sorted(product),'crossProductPaths':sorted(crossproduct),'formatterFocusedRows':len(focus),'actualRootPins':x['rootPins'],'allCurrentGitAndDiskLiteral':True,'previousOldActual':hist,'previousOldArchiveReplayRequiredSeparately':True},sort_keys=True,indent=2))
if __name__=='__main__':main()
