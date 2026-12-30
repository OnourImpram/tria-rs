#!/usr/bin/env python3
"""Exact historical scope, immutable old helper, current product and actual formatter source."""
import hashlib,json,os,pathlib,subprocess,sys
P=pathlib.Path(__file__).resolve().parent;sys.path.insert(0,str(P))
import old_source
H=old_source.H;pin=old_source.pin;blob=old_source.blob;strict=old_source.strict
git=old_source.git;ident=old_source.ident;focus=old_source.focus;manifest=old_source.manifest;manifest_bytes=old_source.manifest_bytes
CANON='88ace41b801359808e66e1edaa4e25cb85cf5848';CANON_TREE='8f6e742a0816cb60a2cbcce993dddfeabd2cd237'
OLD='fdb2253c1f7cd261e865985c56a2cdf737f4a3bc';OLD_TREE='f833a50fee93eec2bcf4474f76c8895723b43ff9'
OWN={'crates/tria-render/src/lib.rs','crates/tria-render/src/raster.rs','crates/tria-render/src/punctual_lighting.rs'}
ROOT='scripts/r97-corrected-root'
def snapshot(R,ref):
 d={}
 for n in focus(R,ref):
  b=git(R,'show',ref+':'+n);assert blob(b)==git(R,'rev-parse',ref+':'+n).decode().strip(),n
  d[n]=H(b)
 return d
def product(R,pre,canonical_rows,pre_rows,product_pin):
 q=strict(product_pin);assert q['schema']=='tria-r97-cpu-punctual-lighting-product-focused-pins-v1' and q['patch']=={'bytes':45779,'sha256':'0b929d11ed2417293e5fe09a026eb10ce962a521ed567798d87f921ddaafe4a9'}and set(q['files'])==OWN
 for n,v in q['files'].items():
  if v['before'] is None:assert n not in canonical_rows
  else:
   b=git(R,'show',CANON+':'+n);assert {**pin(b),'gitBlob':blob(b)}==v['before']and canonical_rows[n]==v['before']['sha256']
  b=git(R,'show',pre+':'+n);assert {**pin(b),'gitBlob':blob(b)}==v['after']and pre_rows[n]==v['after']['sha256']
 return q
def formatter(R,pre,norm,fmt,rb,rc,pr,nr):
 rows=strict(rb);rr=strict(rc);assert rr['preformat']==pre['commit']and rr['tree']==pre['tree']and rr['helper']==fmt['commit']
 commands=[{'phase':phase,'command':['cargo','fmt','--manifest-path',path,'--all']+(['--','--check']if phase=='check'else []),'status':0}for phase in('format','format-again','check')for path in('Cargo.toml','crates/tria-wgpu/Cargo.toml','crates/tria-wasm/Cargo.toml','apps/studio/Cargo.toml','apps/showcase-game/Cargo.toml')]
 assert rr['commands']==commands and len(rows)==len({q['path']for q in rows})
 for q in rows:
  n=q['path'];a=git(R,'show',pre['commit']+':'+n);b=git(R,'show',norm['commit']+':'+n)
  assert q['before']==H(a)and q['after']==H(b)and q['before_bytes']==len(a)and q['after_bytes']==len(b)and q['before_blob']==blob(a)and q['after_blob']==blob(b)and q['changed']==(a!=b),n
 focused={q['path']:q for q in rows if q['path']in nr}
 assert {n for n in pr if pr[n]!=nr[n]}=={n for n,q in focused.items()if q['changed']}
 return rows,focused
def history(R,P):
 chain,ab,a,priorb,lint=old_source.prior_focus(R,P)
 c=ident(R,CANON);o=ident(R,OLD);assert c=={'commit':CANON,'tree':CANON_TREE,'parents':[chain[0]['commit']]}and o=={'commit':OLD,'tree':OLD_TREE,'parents':[CANON]}
 cb,cr=manifest(P,'canonical-source.sha256')
 assert len(cr)==399 and snapshot(R,CANON)==snapshot(R,OLD)==cr and all(cr[n]==h for n,h in a.items())
 oldb=(P/'prior-r97-old.json').read_bytes();old=strict(oldb);osrc=old['actual']['source'];assert osrc['base']==chain[0]and osrc['canonical']==c and osrc['helper']==o and osrc['canonicalSource']==pin(cb)and osrc['baseSource']==pin(ab)and osrc['normalizedToAcceptedFixtureOnlyLint']==lint and old['priorR96Compact']==pin(priorb)
 aliases={'source.sha256':'canonical-source.sha256','bound-pins.json':'old-bound-pins.json','raw_guard.py':'old_raw_guard.py','verify-source.py':'old_source.py'}
 for n in ('source.sha256','bound-pins.json','base-source.sha256','fixture-pins.json','cross-owner-pins.json','official-source.json','prior-r96.json','oracle.py','expected.json','raw_guard.py','verify-official.py','verify-source.py'):
  b=(P/aliases.get(n,n)).read_bytes();assert git(R,'show',OLD+':scripts/r97-punctual-lighting-old/'+n)==b,n
 fb=(P/'fixture-pins.json').read_bytes();xb=(P/'cross-owner-pins.json').read_bytes()
 assert pin(fb)==osrc['fixturePins'] and pin(xb)==osrc['crossOwnerPins'] and pin((P/'old-bound-pins.json').read_bytes())==osrc['boundPins']
 f,x=strict(fb),strict(xb);assert set(f)==old_source.OWN and set(x)==old_source.CROSS and set(cr)==set(a)|set(f)|set(x)
 for n,v in {**f,**x}.items():
  b=git(R,'show',CANON+':'+n);assert v=={**pin(b),'gitBlob':blob(b)}and cr[n]==v['sha256']
 return chain,ab,a,c,o,cb,cr,oldb,priorb,lint,f,x
def main(R,P):
 chain,ab,a,c,o,cb,cr,oldb,priorb,lint,f,x=history(R,P)
 fo=(P/'formatter-origin.json').read_bytes();fr=strict(fo)
 assert fr['schema']=='tria-r97-punctual-lighting-formatter-origin-v1' and fr['actualFormatterConclusion']=='success'and fr['allActualFormatterRowsExact']is True
 pre,norm,fmt=fr['preformat'],fr['normalized'],fr['formatterHelper']
 assert ident(R,pre['commit'])==pre and pre['parents']==[CANON] and ident(R,norm['commit'])==norm and norm['parents']==[pre['commit']] and ident(R,fmt['commit'])==fmt and fmt['parents']==[pre['commit']]
 head=git(R,'rev-parse','HEAD').decode().strip();hi=ident(R,head)
 assert head==os.environ['GITHUB_SHA'] and hi['parents']==[norm['commit']] and not git(R,'status','--porcelain','--untracked-files=all')
 pb,pr=manifest(P,'preformat-source.sha256');nb,nr=manifest(P,'normalized-source.sha256')
 assert pin(pb)==fr['preformatSource'] and pin(nb)==fr['normalizedSource'] and len(pr)==len(nr)==fr['focusedSourceRows']and set(pr)==set(nr)==set(cr)|set(fr['approvedFocusedAdditions'])
 assert snapshot(R,pre['commit'])==pr and snapshot(R,norm['commit'])==snapshot(R,head)==nr
 chb=(P/'preformat-changes.json').read_bytes();ch=strict(chb);assert ch=={k:v for k,v in pr.items()if cr.get(k)!=v}and sorted(ch)==fr['approvedFocusedProductPaths']and sorted(set(pr)-set(cr))==fr['approvedFocusedAdditions']and OWN<=set(ch)and not set(ch)&(set(f)|set(x)) and all('/src/'in n for n in ch)
 pp=(P/'own-product-pins.json').read_bytes();product(R,pre['commit'],cr,pr,pp)
 for n,v in {**f,**x}.items():assert cr[n]==pr[n]==v['sha256']
 rb=(R/ROOT/'formatter-rows.json').read_bytes();rc=(R/ROOT/'formatter-receipt.json').read_bytes()
 assert pin(rb)==fr['rootRows'] and pin(rc)==fr['rootReceipt'] and pin((R/ROOT/'old-scoped-admission.json').read_bytes())==fr['oldScopedAdmission'] and pin((R/ROOT/'verify.sh').read_bytes())==fr['rootGuard']
 rows,focused=formatter(R,pre,norm,fmt,rb,rc,pr,nr)
 assert len(rows)==fr['formatterRows']and sum(q['changed']for q in rows)==fr['formatterChanged']and focused==fr['focusedFormatterRows']
 for n,h in nr.items():
  q=R/n;b=q.read_bytes();assert q.is_file()and not q.is_symlink()and q.resolve()==q and H(b)==h and b==git(R,'show',norm['commit']+':'+n)==git(R,'show',head+':'+n)and blob(b)==git(R,'rev-parse',norm['commit']+':'+n).decode().strip()
 print(json.dumps({'schema':'tria-r97-punctual-lighting-corrected-source-v1','base':chain[0],'canonical':c,'oldHelper':o,'preformat':pre,'normalized':norm,'helper':hi,'baseRows':392,'canonicalRows':399,'preformatRows':len(pr),'normalizedRows':len(nr),'baseSource':pin(ab),'canonicalSource':pin(cb),'preformatSource':pin(pb),'normalizedSource':pin(nb),'preformatChanges':pin(chb),'formatterOrigin':pin(fo),'ownProductPins':pin(pp),'oldActualCompact':pin(oldb),'priorR96Compact':pin(priorb),'priorR96FourTreesLiteralExceptExactFixtureLint':True,'actualOldFocusedTreesLiteral':True,'allCurrentGitAndDiskExact':True},sort_keys=True,indent=2))
if __name__=='__main__':
 R=pathlib.Path.cwd().resolve();main(R,P)
