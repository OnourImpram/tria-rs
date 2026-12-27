#!/usr/bin/env python3
"""Exact R82 corrected scope; bind after root's independently verified actual formatter."""
import argparse,hashlib,json,subprocess
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='a837d11f73cedea0d6efe2c257f95d4c05bf04f6';BASE_TREE='94c52e26b9260dcc0d850b0f1d0b11f0f404cee7'
BASE_PARENTS=['32835f0edf17eb1a71c06105e9f91d9aaa6988f6','5cbd78eb8f1348d98f447cb5c7f405a474c045e8']
CANON='55e59fff3ba7f4875c1a10048be969ee763255d1';CANON_TREE='89282801b5747fc7c334eddbef9bb63418647cf2'
ROOTS=['Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml','crates/tria-geometry','crates/tria-math']
CLOSURES={BASE:{'entries':86,'sha256':'ad1c8a7386841192f9642a9af0f8bddcea609585049a607e497bf65a2834e633'},CANON:{'entries':87,'sha256':'499df0ca1a29b215da4b6ae2773a7c2ae0a0353a0201aecfa0ad4c3603066ad4'}}
FIXTURE='crates/tria-geometry/tests/r82_path_extrusion_transport.rs';FIXTURE_SHA='d1e8f7e9053f52eddf1e0c3d2821cb63a993cbc19eee3f54857afe91f9d4bf18'
PRODUCT={'crates/tria-geometry/src/advanced.rs':'77052c2aace801c768b62afb59accf0d0cd27d0c623bda70e092d7e5febe3344','crates/tria-geometry/src/extrude.rs':'9a82f81ff595b8031219bbde400cd557777c07918e2119b244764e362b3f7141'}
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def identity(repo,c):
 rows=git(repo,'cat-file','-p',c).split(b'\n\n',1)[0].decode().splitlines();return [git(repo,'rev-parse',c).decode().strip(),next(s[5:] for s in rows if s.startswith('tree ')),*[s[7:] for s in rows if s.startswith('parent ')]]
def closure(repo,c):
 b=git(repo,'ls-tree','-r',c,'--',*ROOTS);return {'entries':len(b.splitlines()),'sha256':H(b)}
def changes(repo,a,b):return git(repo,'diff','--name-status',a,b,'--',*ROOTS).decode().splitlines()
def row(repo,c,p):
 b=git(repo,'show',c+':'+p);return {'bytes':len(b),'sha256':H(b),'blob':git(repo,'rev-parse',c+':'+p).decode().strip()}
def bind(repo,normalized):
 assert identity(repo,BASE)==[BASE,BASE_TREE,*BASE_PARENTS] and identity(repo,CANON)==[CANON,CANON_TREE,BASE]
 for c,w in CLOSURES.items():assert closure(repo,c)==w
 assert changes(repo,BASE,CANON)==['A\t'+FIXTURE] and row(repo,CANON,FIXTURE)['sha256']==FIXTURE_SHA
 n,nt,*np=identity(repo,normalized);assert len(np)==1;pre,pt,*pp=identity(repo,np[0]);assert pp==[CANON]
 assert changes(repo,CANON,pre)==['M\t'+x for x in sorted(PRODUCT)]
 assert all(row(repo,pre,p)['sha256']==s for p,s in PRODUCT.items()) and row(repo,pre,FIXTURE)['sha256']==FIXTURE_SHA
 assert set(changes(repo,pre,n))<= {'M\t'+p for p in (*PRODUCT,FIXTURE)}
 assert set(changes(repo,CANON,n))>={'M\t'+p for p in PRODUCT} and set(changes(repo,CANON,n))<={'M\t'+p for p in (*PRODUCT,FIXTURE)}
 assert closure(repo,pre)['entries']==closure(repo,n)['entries']==87
 return {'accepted':identity(repo,BASE),'canonical':identity(repo,CANON),'preformat':identity(repo,pre),'normalized':identity(repo,n),'accepted_closure':CLOSURES[BASE],'canonical_closure':CLOSURES[CANON],'preformat_closure':closure(repo,pre),'normalized_closure':closure(repo,n),'scope_delta_preformat':changes(repo,CANON,pre),'scope_delta_normalized':changes(repo,CANON,n),'scope_actual_formatter_delta':changes(repo,pre,n),'fixture_before_format':row(repo,CANON,FIXTURE),'fixture_normalized':row(repo,n,FIXTURE),'product_before_format':{p:row(repo,pre,p) for p in sorted(PRODUCT)},'product_normalized':{p:row(repo,n,p) for p in sorted(PRODUCT)}}
def main():
 p=argparse.ArgumentParser();p.add_argument('--phase',choices=('bind','check'),required=True);p.add_argument('--repo',type=Path,required=True);p.add_argument('--normalized');p.add_argument('--helper');p.add_argument('--pins',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();r=a.repo.resolve();assert not a.out.exists() and not git(r,'status','--porcelain','--untracked-files=no')
 if a.phase=='bind':
  assert a.normalized and not a.helper and not a.pins and identity(r,'HEAD')[0]==a.normalized;v=bind(r,a.normalized)
 else:
  assert a.helper and a.pins and not a.normalized;v=json.loads(a.pins.read_bytes());assert v==bind(r,v['normalized'][0]);c,t,*p=identity(r,'HEAD');assert c==a.helper and p==[v['normalized'][0]]
  assert closure(r,'HEAD')==v['normalized_closure'];delta=git(r,'diff','--name-status',v['normalized'][0],'HEAD').decode().splitlines()
  assert delta and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r82-','scripts/r82-','scripts/verify-r82-'))) for x in delta),delta
  v=dict(v,actual_helper=[c,t,*p],helper_only_delta=delta)
 a.out.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
