#!/usr/bin/env python3
"""Source lineage for R82 old native extrusion proof (bind before hosting)."""
import argparse,hashlib,json,subprocess
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='a837d11f73cedea0d6efe2c257f95d4c05bf04f6';TREE='94c52e26b9260dcc0d850b0f1d0b11f0f404cee7'
PARENTS=['32835f0edf17eb1a71c06105e9f91d9aaa6988f6','5cbd78eb8f1348d98f447cb5c7f405a474c045e8']
ROOTS=['Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml','crates/tria-geometry','crates/tria-math']
BASE_CLOSURE='ad1c8a7386841192f9642a9af0f8bddcea609585049a607e497bf65a2834e633'
FIXTURE='crates/tria-geometry/tests/r82_path_extrusion_transport.rs';FIXTURE_SHA='d1e8f7e9053f52eddf1e0c3d2821cb63a993cbc19eee3f54857afe91f9d4bf18';FIXTURE_BLOB='35c9fca2de0db838fd19e1e5e7c840886fb5acc8'
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def identity(repo,c):
 lines=git(repo,'cat-file','-p',c).split(b'\n\n',1)[0].decode().splitlines();return [git(repo,'rev-parse',c).decode().strip(),next(x[5:] for x in lines if x.startswith('tree ')),*[x[7:] for x in lines if x.startswith('parent ')]]
def closure(repo,c):
 b=git(repo,'ls-tree','-r',c,'--',*ROOTS);return {'entries':len(b.splitlines()),'sha256':H(b)}
def bind(repo,canonical):
 assert identity(repo,BASE)==[BASE,TREE,*PARENTS];assert closure(repo,BASE)=={'entries':86,'sha256':BASE_CLOSURE}
 c,t,*p=identity(repo,canonical);assert p==[BASE]
 assert H(git(repo,'show',canonical+':'+FIXTURE))==FIXTURE_SHA and git(repo,'rev-parse',canonical+':'+FIXTURE).decode().strip()==FIXTURE_BLOB
 changes=git(repo,'diff','--name-status',BASE,canonical,'--',*ROOTS).decode().splitlines();assert changes==['A\t'+FIXTURE],changes
 current=closure(repo,canonical);assert current['entries']==87
 return {'accepted':BASE,'accepted_tree':TREE,'accepted_parents':PARENTS,'accepted_closure':{'entries':86,'sha256':BASE_CLOSURE},'canonical':c,'canonical_tree':t,'canonical_closure':current,'source_only_delta':changes,'fixture':FIXTURE,'fixture_bytes':12709,'fixture_sha256':FIXTURE_SHA,'fixture_blob':FIXTURE_BLOB}
def main():
 p=argparse.ArgumentParser();p.add_argument('--phase',choices=('bind','check'),required=True);p.add_argument('--repo',type=Path,required=True);p.add_argument('--canonical');p.add_argument('--helper');p.add_argument('--pins',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();r=a.repo.resolve();assert not a.out.exists() and not git(r,'status','--porcelain','--untracked-files=no')
 if a.phase=='bind':
  assert a.canonical and not a.helper and not a.pins and identity(r,'HEAD')[0]==a.canonical;row=bind(r,a.canonical)
 else:
  assert a.helper and a.pins and not a.canonical;row=json.loads(a.pins.read_bytes());assert row==bind(r,row['canonical']);c,t,*p=identity(r,'HEAD');assert c==a.helper and p==[row['canonical']]
  assert closure(r,'HEAD')==row['canonical_closure'];assert git(r,'show','HEAD:'+FIXTURE)==git(r,'show',row['canonical']+':'+FIXTURE)
  changes=git(r,'diff','--name-status',row['canonical'],'HEAD').decode().splitlines();assert changes and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r82-','scripts/r82-','scripts/verify-r82-'))) for x in changes)
  row=dict(row,actual_helper=c,actual_helper_tree=t,helper_only_delta=changes)
 a.out.write_text(json.dumps(row,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
