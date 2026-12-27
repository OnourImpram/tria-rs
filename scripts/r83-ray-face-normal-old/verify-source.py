#!/usr/bin/env python3
"""Bind/check the exact R83 old native source, preserving prior accepted product bytes."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path
if not __debug__:raise RuntimeError('strict source proof assertions must remain enabled')
ROOTS=['Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml','crates/tria-geometry','crates/tria-math']
FIXTURE='crates/tria-geometry/tests/r83_ray_hit_face_normal.rs'
FIXTURE_SHA='ca88eef3d81ee101b552273739f5853f3d97b8317219f78fa8a13601886d7b24'
FIXTURE_BLOB='4e75943bd7bd94c347bf81853c4c68be9c8034c4'
PROVISIONAL='77d04aa654e35cb733afb3a7c5b55fb8a8035bc4'
PROVISIONAL_TREE='29486d0027e82ad7bc3ec615d67f7d008941165d'
BASE_CLOSURE='c43f03f993111ce7d806bd7a0d963394dd20a5fa06300c2672444a770d56da35'
def git(repo,*args):
 return subprocess.check_output(['git','-C',str(repo),*args],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def H(b):return hashlib.sha256(b).hexdigest()
def R(b):return {'bytes':len(b),'sha256':H(b)}
def identity(repo,c):
 lines=git(repo,'cat-file','-p',c).split(b'\n\n',1)[0].decode().splitlines()
 return {'commit':git(repo,'rev-parse',c).decode().strip(),'tree':next(x[5:] for x in lines if x.startswith('tree ')),'parents':[x[7:] for x in lines if x.startswith('parent ')]}
def closure(repo,c):
 raw=git(repo,'ls-tree','-r',c,'--',*ROOTS)
 return {'entries':len(raw.splitlines()),'sha256':H(raw)}
def files(repo,c):
 paths=git(repo,'ls-tree','-r','--name-only','-z',c,'--',*ROOTS).decode().rstrip('\0').split('\0')
 assert paths and len(paths)==len(set(paths))
 return {p:R(git(repo,'show',c+':'+p)) for p in sorted(paths)}
def bind(repo,accepted,accepted_tree,canonical):
 a=identity(repo,accepted);assert a['commit']==accepted and a['tree']==accepted_tree
 # Only accepted release metadata may differ from the exact reviewed V2
 # product while this test-only fixture is still frozen. Abort if native
 # source closure differs; root must explicitly reconsider and repin then.
 assert closure(repo,accepted)=={'entries':87,'sha256':BASE_CLOSURE}
 c=identity(repo,canonical);assert c['commit']==canonical and c['parents']==[accepted]
 changes=git(repo,'diff','--name-status',accepted,canonical,'--',*ROOTS).decode().splitlines()
 assert changes==['A\t'+FIXTURE],changes
 fixture=git(repo,'show',canonical+':'+FIXTURE)
 assert R(fixture)=={'bytes':15355,'sha256':FIXTURE_SHA}
 assert git(repo,'rev-parse',canonical+':'+FIXTURE).decode().strip()==FIXTURE_BLOB
 current=closure(repo,canonical);assert current['entries']==88
 all_files=files(repo,canonical);assert len(all_files)==88
 return {'status':'bound_to_admitted_canonical_test_only','provisional':{'commit':PROVISIONAL,'tree':PROVISIONAL_TREE},'accepted':a,'accepted_closure':{'entries':87,'sha256':BASE_CLOSURE},'canonical':c,'canonical_closure':current,'source_only_delta':changes,'fixture':FIXTURE,'fixture_blob':FIXTURE_BLOB,'source_files':all_files}
def main():
 p=argparse.ArgumentParser();p.add_argument('--phase',required=True,choices=['bind','check']);p.add_argument('--repo',required=True,type=Path);p.add_argument('--accepted');p.add_argument('--accepted-tree');p.add_argument('--canonical');p.add_argument('--helper');p.add_argument('--pins',type=Path);p.add_argument('--out',required=True,type=Path);v=p.parse_args()
 r=v.repo.resolve();assert not v.out.exists() and not git(r,'status','--porcelain','--untracked-files=no')
 if v.phase=='bind':
  assert v.accepted and v.accepted_tree and v.canonical and not v.helper and not v.pins
  assert identity(r,'HEAD')['commit']==v.canonical;result=bind(r,v.accepted,v.accepted_tree,v.canonical)
 else:
  assert v.helper and v.pins and not any((v.accepted,v.accepted_tree,v.canonical))
  result=json.loads(v.pins.read_bytes());assert result['status']=='bound_to_admitted_canonical_test_only'
  a,c=result['accepted'],result['canonical'];assert result==bind(r,a['commit'],a['tree'],c['commit'])
  helper=identity(r,'HEAD');assert helper['commit']==v.helper and helper['parents']==[c['commit']]
  assert closure(r,'HEAD')==result['canonical_closure']
  assert files(r,'HEAD')==result['source_files']
  for name,expected in result['source_files'].items():
   assert R((r/name).read_bytes())==expected,name
  delta=git(r,'diff','--name-status',c['commit'],'HEAD').decode().splitlines()
  assert delta and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r83-','scripts/r83-','scripts/verify-r83-'))) for x in delta)
  result=dict(result,actual_helper=helper,helper_only_delta=delta)
 v.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
