#!/usr/bin/env python3
"""R83 exact corrected source pin: canonical V2, preformat, normalized, helper."""
import argparse,hashlib,json,os,subprocess
from pathlib import Path
if not __debug__:raise RuntimeError('strict source assertions required')
BASE='db331d60c9483d7e58698197f5a393886e9b0063'
BASE_TREE='29486d0027e82ad7bc3ec615d67f7d008941165d'
V1='16c5be4bb5ec6ef36ccb8675ccd9a4e5926bec9c'
V1_TREE='f4c2fd6d9562c9ee51864cf72d5561f8472cb006'
V2='058af78723d7b598d5ed876f7de982ce379d6c7d'
V2_TREE='564061d55ce91c1477032f71eb716df5b9a01478'
ROOTS=['Cargo.toml','Cargo.lock','rust-toolchain.toml','rustfmt.toml','crates/tria-geometry','crates/tria-math']
FIXTURE='crates/tria-geometry/tests/r83_ray_hit_face_normal.rs'
BVH='crates/tria-geometry/src/bvh.rs'
DOC='docs/WIDENED_OBJECT_SPACE_RAY_HITS.md'
V2_CLOSURE={'entries':88,'sha256':'91dd2fa8a1174184ec1896c7302e7e852838855ef6fd88de8f45bb64a100b69f'}
PRE_BVH={'bytes':40377,'sha256':'4f78abd40446dbf643066fca2d60a1a8227f2367a1ae7b61c8354cc9e5d21e25'}
PRE_DOC={'bytes':6090,'sha256':'bf25cec6a05a630c68490557aa00f84815a391a9118437c84ecfa7c0bb567f64'}
ORIGIN=Path(__file__).resolve().parent/'old-origin.json'
FORMAT={'original_sha256':'6a865bee22d1532c48f12615411d9205f23a90bd5e6a9a1ac29689f94d94c2d3','rows_sha256':'056945fc9c78b136480c84f9a90505b2e73322378e9927f884a0286fa90b415f','scope_rows_sha256':'200945320db8b6c6afd0ff8e618ca1c4bcc683448b39becc487bc8d3176a7552','scope':26,'changed':21,'actual_exits_zero':10}
CURRENT_FIXTURE={'bytes':15551,'sha256':'544e75edf848551fde58e0b56396b05d3a4738cc22f68d11468da6f9663264ee'}

def git(repo,*args):
 return subprocess.check_output(['git','-C',str(repo),*args],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
def H(b):return hashlib.sha256(b).hexdigest()
def R(b):return {'bytes':len(b),'sha256':H(b)}
def ident(repo,c):
 lines=git(repo,'cat-file','-p',c).split(b'\n\n',1)[0].decode().splitlines()
 return {'commit':git(repo,'rev-parse',c).decode().strip(),'tree':next(x[5:] for x in lines if x.startswith('tree ')),'parents':[x[7:] for x in lines if x.startswith('parent ')]}
def closure(repo,c):
 raw=git(repo,'ls-tree','-r',c,'--',*ROOTS);return {'entries':len(raw.splitlines()),'sha256':H(raw)}
def files(repo,c):
 names=git(repo,'ls-tree','-r','--name-only','-z',c,'--',*ROOTS).decode().rstrip('\0').split('\0')
 assert len(names)==len(set(names))==88
 return {p:R(git(repo,'show',c+':'+p)) for p in sorted(names)}
def bind(repo,preformat,normalized):
 old=json.loads(ORIGIN.read_bytes());original=old['source']
 assert original['canonical']['commit']==V1 and original['canonical']['tree']==V1_TREE and original['canonical_closure']==V2_CLOSURE
 accepted=ident(repo,BASE);assert accepted==original['accepted'] and accepted['tree']==BASE_TREE
 v2=ident(repo,V2);assert v2=={'commit':V2,'tree':V2_TREE,'parents':[BASE]}
 assert closure(repo,V2)==V2_CLOSURE and files(repo,V2)==original['source_files']
 pre=ident(repo,preformat);assert pre['commit']==preformat and pre['parents']==[V2]
 pre_delta=git(repo,'diff','--name-status',V2,preformat,'--',*ROOTS).decode().splitlines()
 assert pre_delta==['M\t'+BVH],pre_delta
 assert R(git(repo,'show',preformat+':'+BVH))==PRE_BVH
 assert R(git(repo,'show',preformat+':'+DOC))==PRE_DOC
 pre_files=files(repo,preformat)
 assert {k:v for k,v in pre_files.items() if k!=BVH}=={k:v for k,v in original['source_files'].items() if k!=BVH}
 n=ident(repo,normalized);assert n['commit']==normalized and n['parents']==[preformat]
 fmt_delta=git(repo,'diff','--name-status',preformat,normalized,'--',*ROOTS).decode().splitlines()
 assert fmt_delta==['M\t'+FIXTURE],fmt_delta
 assert R(git(repo,'show',normalized+':'+DOC))==PRE_DOC
 curr=files(repo,normalized);assert {k:v for k,v in curr.items() if k not in (BVH,FIXTURE)}=={k:v for k,v in pre_files.items() if k not in (BVH,FIXTURE)}
 assert curr[BVH]==PRE_BVH and curr[FIXTURE]==CURRENT_FIXTURE and closure(repo,normalized)['entries']==88
 return {'status':'bound_corrected_normalized','accepted':accepted,'actual_old_v1':original['canonical'],'actual_old_v1_exact_closure':V2_CLOSURE,'current_canonical_v2':v2,'current_v2_exact_old_native_bytes':True,'preformat':pre,'normalized':n,'preformat_native_delta':pre_delta,'normalized_native_format_delta':fmt_delta,'actual_formatter':FORMAT,'normalized_closure':closure(repo,normalized),'source_files':curr,'preformat_bvh':PRE_BVH,'exact_scoped_doc':PRE_DOC}
def main():
 p=argparse.ArgumentParser();p.add_argument('--phase',choices=['bind','check'],required=True);p.add_argument('--repo',type=Path,required=True);p.add_argument('--preformat');p.add_argument('--normalized');p.add_argument('--helper');p.add_argument('--pins',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args();r=a.repo.resolve()
 assert not a.out.exists() and not git(r,'status','--porcelain','--untracked-files=no')
 if a.phase=='bind':
  assert a.preformat and a.normalized and not a.helper and not a.pins and ident(r,'HEAD')['commit']==a.normalized
  result=bind(r,a.preformat,a.normalized)
 else:
  assert a.helper and a.pins and not a.preformat and not a.normalized
  result=json.loads(a.pins.read_bytes());assert result['status']=='bound_corrected_normalized'
  assert result==bind(r,result['preformat']['commit'],result['normalized']['commit'])
  helper=ident(r,'HEAD');assert helper['commit']==a.helper and helper['parents']==[result['normalized']['commit']]
  assert closure(r,'HEAD')==result['normalized_closure'] and files(r,'HEAD')==result['source_files']
  for name,pin in result['source_files'].items():assert R((r/name).read_bytes())==pin,name
  assert R((r/DOC).read_bytes())==PRE_DOC
  root_format=r/'scripts/r83-root-corrected'
  assert H((root_format/'rows.json').read_bytes())==FORMAT['rows_sha256']
  assert H((root_format/'scope-rows.json').read_bytes())==FORMAT['scope_rows_sha256']
  rows=json.loads((root_format/'scope-rows.json').read_bytes());assert len(rows)==FORMAT['scope']
  byname={v['path']:v for v in rows};assert len(byname)==FORMAT['scope'] and sum(v['changed'] for v in rows)==FORMAT['changed']
  for name,expected,changed in [(BVH,PRE_BVH,False),(FIXTURE,CURRENT_FIXTURE,True)]:
   v=byname[name];assert v['changed'] is changed and {'bytes':v['newBytes'],'sha256':v['newSha256']}==expected

  delta=git(r,'diff','--name-status',result['normalized']['commit'],'HEAD').decode().splitlines()
  assert delta and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r83-','scripts/r83-','scripts/verify-r83-'))) for x in delta)
  result=dict(result,actual_helper=helper,helper_only_delta=delta)
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
