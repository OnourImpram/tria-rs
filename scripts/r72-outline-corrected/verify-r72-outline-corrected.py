#!/usr/bin/env python3
"""R72 actual corrected outlines and independently retained complete geometry."""
import argparse,difflib,hashlib,json,pathlib,re,subprocess,zipfile
from make_current_pins import H,BASE,BASE_TREE,TEST,TEST_TREE,CLOSURE,PATHS,git,bind
OLD_SHA='dc2e5d31ce9fb2f27b73292727afe023b29d9ddd3009ffe2dfeb5765f1149a08';OLD_GUARD='45e6d078637569622355f5f1696b45f2dfde94f7b2b3dcc564e55d4e7d39ff71'
LEGACY='c75b6f5b240f7c37e58e728bee43f901ebb6c3feda41c3e09861797aef7679cd';OLD_DESIRED='9177e444a4c183d51646d86260cf74afb17ae3da066fae4b71d292f26fd59e95';DESIRED='b4450cc1c4a732dc08cfdabab3024162bcdc50f1f10c94e56cffc2dba3ee2412'
PRIOR_MAP='8b7556d94a711c3c479c061bee18afaf3f22a6ef8d8b4005d0ba53e191190018';PRIOR='0fda84e0f69bfc366cb4a292f518d3bb5a5afbe91e4e7a80d3934cdecd9ba562'
ORACLE='30fc02661556f859640b9afba9b6d97ddf1dc11c80fe8163eea3098e346bfc53'
HELPERS={'outline-oracle.py':'701a42f2221c32e691d5c123082ddba0ea957ef681b5794b370d4552d1435bfe','run-r72-outline.sh':'4f8befc74c957424fc7638ef29d6e8c3bcaa8dcadca1db15b54ad4e7ac7b45d7','verify-r72-outline.py':'c42700fbbdcf4a03f1000abc1bcddbc30288d8ee85b68cd74be7eaa43e7abcfc'}
NEW={'tests/r72_outline_legacy.rs':{'r72_legacy_ordinary_cube_and_ordered_square','r72_legacy_seams_creases_and_nonmanifold','r72_legacy_degenerate_empty_and_topology'},'tests/r72_outline_desired.rs':{'r72_desired_noncollinear_cancellation_retains_borders','r72_desired_tiny_finite_areas_retain_borders_and_crease','r72_desired_huge_finite_areas_retain_borders_and_crease'}}
HEADER=re.compile(r'^\s*(?:Running (?P<src>.+?) \((?P<exe>[^\n]+)\)|Doc-tests (?P<doc>\S+))\s*$',re.M)
RESULT=re.compile(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;[^\n]*$',re.M)
def canonical(groups):return H('\n'.join(sorted(json.dumps(g,sort_keys=True,separators=(',',':')) for g in groups)).encode())
def parse(raw):
 s=raw.decode();heads=list(HEADER.finditer(s));ends=list(RESULT.finditer(s));assert heads and len(heads)==len(ends)==len(re.findall(r'(?m)^test result:',s))
 rows=[]
 for i,h in enumerate(heads):
  block=s[h.end():heads[i+1].start() if i+1<len(heads) else len(s)]
  sums=list(RESULT.finditer(block));assert len(sums)==1;m=sums[0]
  passed,failed,ignored,measured,filtered=map(int,m.groups()[1:]);assert m[1]=='ok' and failed==ignored==measured==filtered==0
  if h['doc']:
   assert h['doc']=='tria_geometry';src='Doc-tests tria_geometry'
  else:
   assert re.search(r'/build/tria-geometry/[^/]+/out/',h['exe'].replace('\\','/'));src=h['src'].replace('\\','/')
  seg=block[:m.start()]
  names=re.findall(r'(?m)^test (.+?) \.\.\. (ok|ignored|FAILED)(?:[^\n]*)$',seg)
  assert len(names)==len(set(names))==passed and all(v=='ok' for _,v in names)
  assert re.findall(r'(?m)^running (\d+) tests?\s*$',seg)==[str(passed)]
  rows.append({'package':'tria-geometry','source':src,'subgroup':0,'passed':passed,'failed':failed,'ignored':ignored,'measured':measured,'filtered':filtered,'named':[list(x) for x in sorted(names)]})
 assert len({g['source'] for g in rows})==len(rows)
 return rows
def pins(repo,helper,hd):
 o=json.loads((hd/'current-pins.json').read_bytes());product=o['product']
 assert bind(repo,product)==o
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}').decode().splitlines()==[helper,product,o['product_tree'],TEST,TEST_TREE,BASE,BASE_TREE]
 assert git(repo,'show','-s','--format=%P','HEAD').decode().split()==[product]
 assert not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*CLOSURE)==git(repo,'ls-tree','-r',product,'--',*CLOSURE)
 assert all(git(repo,'show',product+':'+p)==git(repo,'show','HEAD:'+p) for p in PATHS)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r72-','scripts/r72-','scripts/verify-r72-'))) for x in diff),diff
 assert all(H((hd/n).read_bytes())==h for n,h in HELPERS.items())
 return {**o,'actual_helper':helper,'actual_helper_tree':git(repo,'rev-parse','HEAD^{tree}').decode().strip(),'helper_delta':diff}
def verify_old(hd,e):
 raw=(hd/'old-original.zip').read_bytes();assert len(raw)==8752 and H(raw)==OLD_SHA
 d=e/'old-original-members';d.mkdir()
 with zipfile.ZipFile(hd/'old-original.zip') as z:
  assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==15
  names=set(z.namelist());manifest={}
  for l in z.read('SHA256SUMS').decode().splitlines():
   sha,n=l.split('  ./',1);assert n not in manifest;manifest[n]=sha
  assert set(manifest)==names-{'SHA256SUMS'} and len(manifest)==14 and all(H(z.read(n))==v for n,v in manifest.items())
  for n in names:
   assert '/' not in n and n not in ('.','..');(d/n).write_bytes(z.read(n))
 assert (d/'guard.exit').read_bytes()==(d/'runner.exit').read_bytes()==b'0\n'
 assert H((d/'guard.json').read_bytes())==OLD_GUARD
 replay=e/'old-guard-replay.json'
 subprocess.run(['python3','-B',str(hd/'verify-r72-outline.py'),'--phase','old','--dir',str(d),'--out',str(replay)],check=True)
 assert replay.read_bytes()==(d/'guard.json').read_bytes()
 return d
def map_doc(n,repo,product,maps,shifts):
 m=re.fullmatch(r'(.+?[.]rs)( - .*?[(]line )([0-9]+)([)].*)',n)
 if not m:return n
 path=m[1];line=int(m[3])
 if path not in maps:
  old=git(repo,'show',BASE+':'+path).decode().splitlines();new=git(repo,'show',product+':'+path).decode().splitlines()
  maps[path]={j+k+1:i+k+1 for i,j,count in difflib.SequenceMatcher(a=old,b=new,autojunk=False).get_matching_blocks() for k in range(count)}
 assert line in maps[path],('unverified retained doc source anchor',n)
 previous=maps[path][line]
 if previous!=line:shifts.append({'source':path,'current_line':line,'prior_line':previous})
 return m[1]+m[2]+str(previous)+m[4]
def joined(repo,helper,hd,e):
 source=pins(repo,helper,hd);assert json.loads((e/'lineage.json').read_bytes())==source
 for n in ('lineage','versions','fmt','clippy','focused','full-debug','full-release'):assert (e/(n+'.exit')).read_bytes()==b'0\n',n
 v=(e/'versions.log').read_text();assert 'rustc 1.101.0 (4fe83d837 2026-12-22)' in v and 'cargo 1.101.0 (6b5fa4792 2026-12-16)' in v and 'rustfmt 1.' in v and 'clippy 0.1.101' in v
 old=verify_old(hd,e);current=e/'focused';assert (current/'guard.exit').read_bytes()==b'0\n'
 replay=e/'corrected-guard-replay.json'
 subprocess.run(['python3','-B',str(hd/'verify-r72-outline.py'),'--phase','corrected','--dir',str(current),'--out',str(replay)],check=True)
 assert replay.read_bytes()==(current/'guard.json').read_bytes()
 assert (old/'analytic.json').read_bytes()==(current/'analytic.json').read_bytes() and H((current/'analytic.json').read_bytes())==ORACLE
 old_guard=json.loads((old/'guard.json').read_bytes());new_guard=json.loads((current/'guard.json').read_bytes())
 assert H((hd/'prior-geometry-actual.json').read_bytes())==PRIOR_MAP
 prior=json.loads((hd/'prior-geometry-actual.json').read_bytes());out={}
 for profile in ('debug','release'):
  full=(e/f'full-{profile}.log').read_bytes();groups=parse(full)
  assert len(groups)==28 and sum(g['passed'] for g in groups)==172
  added={g['source']:g for g in groups if g['source'] in NEW}
  assert set(added)==set(NEW)
  for name,expected in NEW.items():
   row=added[name];assert row['passed']==len(expected) and set(map(tuple,row['named']))=={(n,'ok') for n in expected}
  kept=[];maps={};shifts=[]
  for g in groups:
   if g['source'] in NEW:continue
   copy=dict(g)
   if g['source'].startswith('Doc-tests '):copy['named']=sorted([[map_doc(n,repo,source['product'],maps,shifts),s] for n,s in g['named']])
   kept.append(copy)
  assert len(kept)==26 and sum(g['passed'] for g in kept)==166 and canonical(kept)==PRIOR
  assert sorted(kept,key=lambda x:(x['source'],x['subgroup']))==prior['profiles'][profile]['groups']
  o=old_guard['profiles'][profile];n=new_guard['profiles'][profile]
  assert o['legacy']['passed']==n['legacy']['passed']==3 and o['legacy']['marker_rows']==n['legacy']['marker_rows']
  assert o['legacy']['marker_sha256_sorted_no_terminal_lf']==n['legacy']['marker_sha256_sorted_no_terminal_lf']==LEGACY
  assert o['desired']['actual_exit']==101 and o['desired']['failed']==3 and o['desired']['marker_sha256_sorted_no_terminal_lf']==OLD_DESIRED
  assert n['desired']['actual_exit']==0 and n['desired']['passed']==3 and n['desired']['marker_sha256_sorted_no_terminal_lf']==DESIRED
  assert n['desired']['markers']==o['desired']['markers']==5 and o['legacy']['markers']==n['legacy']['markers']==10
  out[profile]={'full_tests':172,'full_groups':28,'full_named_sha256':canonical(groups),'full_raw_sha256':H(full),'prior_named_tests':166,'prior_named_groups':26,'prior_named_sha256':canonical(kept),'verified_doc_source_shifts':shifts,'legacy_exact_markers':10,'legacy_marker_sha256':LEGACY,'desired_tests':3,'old_desired_runtime_red':3,'desired_markers':5,'desired_marker_sha256':DESIRED}
 assert out['debug']['full_named_sha256']==out['release']['full_named_sha256']
 return {'classification':'R72_actual_outline_corrected_and_retained_geometry_PASS','source':source,'old_original':{'run':51986908931,'artifact':17927430481,'sha256':OLD_SHA,'guard_sha256':OLD_GUARD},'prior_full':{'run':prior['run'],'artifact':prior['artifact'],'sha256':prior['original_sha256'],'retained_geometry_named_sha256':PRIOR},'profiles':out,'strict':{k:{'exit':0,'raw_sha256':H((e/(k+'.log')).read_bytes())} for k in ('fmt','clippy')},'scope':'Actual two-profile static represented outline recovery only; previous native geometry named statuses retained after unchanged doc source-line mapping. No physics contact, GPU, general exact arithmetic or timing claim.'}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('inputs','joined'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--helper',required=True);p.add_argument('--helper-dir',type=pathlib.Path,required=True);p.add_argument('--evidence',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 o=pins(a.repo,a.helper,a.helper_dir) if a.phase=='inputs' else joined(a.repo,a.helper,a.helper_dir,a.evidence)
 a.out.write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
