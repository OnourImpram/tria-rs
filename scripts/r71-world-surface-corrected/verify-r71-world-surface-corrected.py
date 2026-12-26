#!/usr/bin/env python3
"""R71 strict corrected actual world and retained local geometry owner proof."""
import argparse,collections,hashlib,json,pathlib,re,subprocess,zipfile
from make_current_pins import H,BASE,BASE_TREE,TEST,TEST_TREE,PATHS,CLOSURE,git,inventory
OLD_SHA='2bb0d0616b89d5027a888162c9d46b83526bacd76aaa4384810f2025a1d2bd06';OLD_GUARD='c86f2e527580b8ec069c36338767abd3fbf4d4589d0f8f22044314520443d528'
LEGACY='d618714d5e7f816a20663dc78ef7222997a1c0a6806fdf3892f24f43106b1b44';DESIRED='aa3d3cf2b7c4cedbfe5c278ff7f8b6b3348a034fa4e2951d76df44c9230cec67'
PRIOR_MAP='35244906aa482d3e531b7fda2ee3a5f420cc5a390baa3c11c7481ec34cb2e38d'
PRIOR='f0a0589a5af4c303fad75a2e9fe66b8f9e17698ff71d3beaeaba3ca70622de51'
GUARD='3f9599cca5b641384c7cbb5ca2c0af59e03437c65523b03b452e91faf3db7c5e'
RUNNER='2b32d52a9c76812f239e9bd6bef2d14f0975bc83089dc1d357e3cdf6b8344916'
ANALYTIC='3dd1a5930e1049581b077ddfe11ad382922e1476dd7207161017c6c741000915'
NEW={
 'tests/r71_world_surface_legacy.rs':{'r71_legacy_nonuniform_inverse_query_uses_local_metric','r71_legacy_manual_world_affine_geometry_controls'},
 'tests/r71_world_surface_desired.rs':{'r71_world_metric_nonuniform_winner_tie_and_closed_cutoff','r71_world_affine_rotation_reflection_translation_shear','r71_world_collapsed_and_rational_closed_surface','r71_world_invalid_domains_and_complete_referenced_preflight'}}
R63={'tests/r63_closest_surface_legacy.rs':(2,15),'tests/r63_closest_surface.rs':(4,35),'tests/r63_closest_surface_rational.rs':(2,2)}
HEADER=re.compile(r'^\s*(?:Running (?P<src>.+?) \((?P<exe>[^\n]+)\)|Doc-tests (?P<doc>\S+))\s*$',re.M)
RESULT=re.compile(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;[^\n]*$',re.M)
def canonical(groups):return H('\n'.join(sorted(json.dumps(g,sort_keys=True,separators=(',',':')) for g in groups)).encode())
def parse(raw,focused=False):
 s=raw.decode();heads=list(HEADER.finditer(s));ends=list(RESULT.finditer(s));assert heads and len(heads)==len(ends)==len(re.findall(r'(?m)^test result:',s))
 rows=[];markers={}
 for i,h in enumerate(heads):
  block=s[h.end():heads[i+1].start() if i+1<len(heads) else len(s)]
  sums=list(RESULT.finditer(block));assert len(sums)==1;m=sums[0]
  passed,failed,ignored,measured,filtered=map(int,m.groups()[1:]);assert m[1]=='ok' and failed==ignored==measured==filtered==0
  if h['doc']:
   assert not focused and h['doc']=='tria_geometry';src='Doc-tests tria_geometry'
  else:
   assert re.search(r'/build/tria-geometry/[^/]+/out/',h['exe'].replace('\\','/'));src=h['src'].replace('\\','/')
  seg=block[:m.start()]
  if focused:
   assert src in R63
   names=list(re.finditer(r'(?m)^test (r63_[a-z0-9_]+) \.\.\. ',seg))
   assert len(names)==passed
   for j,n in enumerate(names):
    b=seg[n.start():names[j+1].start() if j+1<len(names) else len(seg)]
    assert re.findall(r'(?m)^(ok|FAILED)$',b)==['ok']
   names=[(n[1],'ok') for n in names]
   marker=re.findall(r'R63_SURFACE_[^\r\n]+',seg)
   assert (passed,len(marker))==R63[src]
   markers[src]=sorted(marker)
  else:names=re.findall(r'(?m)^test (.+?) \.\.\. (ok|ignored|FAILED)(?:[^\n]*)$',seg)
  assert len(names)==len(set(names))==passed and all(v=='ok' for _,v in names)
  assert re.findall(r'(?m)^running (\d+) tests?\s*$',seg)==[str(passed)]
  rows.append({'package':'tria-geometry','source':src,'subgroup':0,'passed':passed,'failed':failed,'ignored':ignored,'measured':measured,'filtered':filtered,'named':[list(x) for x in sorted(names)]})
 assert len({g['source'] for g in rows})==len(rows)
 return rows,markers
def pins(repo,helper,hd):
 o=json.loads((hd/'current-pins.json').read_bytes());c=o['product']
 assert [o['accepted'],o['accepted_tree'],o['test_only'],o['test_only_tree']]==[BASE,BASE_TREE,TEST,TEST_TREE]
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}').decode().splitlines()==[helper,c,o['product_tree'],TEST,TEST_TREE,BASE,BASE_TREE]
 assert not git(repo,'status','--porcelain','--untracked-files=no') and inventory(repo,c)==o['files']
 assert {p:{'blob':git(repo,'rev-parse','HEAD:'+p).decode().strip(),'sha256':H((repo/p).read_bytes())} for p in PATHS}==o['files']
 closure=git(repo,'ls-tree','-r',c,'--',*CLOSURE);assert len(closure.splitlines())==o['closure_entries'] and H(closure)==o['closure_sha256']
 assert git(repo,'ls-tree','-r','HEAD','--',*CLOSURE)==closure
 # The owner closure is exact, and the root common workflow separately
 # pins all helper bytes. No tracked product path may differ from its parent.
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r71-','scripts/r71-','scripts/verify-r71-'))) for x in diff)
 for n,w in [('verify-r71-world-surface.py',GUARD),('run-r71-world-surface.sh',RUNNER),('analytic-fraction.py',ANALYTIC)]:assert H((hd/n).read_bytes())==w
 return {**o,'actual_helper':helper,'actual_helper_tree':git(repo,'rev-parse','HEAD^{tree}').decode().strip(),'helper_delta':diff}
def verify_old(hd,e):
 raw=(hd/'old-original.zip').read_bytes();assert len(raw)==6028 and H(raw)==OLD_SHA
 d=e/'old-original-members';d.mkdir()
 with zipfile.ZipFile(hd/'old-original.zip') as z:
  assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))==13
  names=set(z.namelist());manifest={}
  for l in z.read('SHA256SUMS').decode().splitlines():
   sha,n=l.split('  ./',1);assert n not in manifest;manifest[n]=sha
  assert set(manifest)==names-{'SHA256SUMS'} and all(H(z.read(n))==v for n,v in manifest.items())
  for n in names:
   assert '/' not in n and n not in ('.','..');(d/n).write_bytes(z.read(n))
 assert (d/'guard.exit').read_bytes()==b'0\n' and H((d/'guard.json').read_bytes())==OLD_GUARD
 replay=e/'old-guard-replay.json'
 subprocess.run(['python3','-B',str(hd/'verify-r71-world-surface.py'),'--mode','baseline','--dir',str(d),'--out',str(replay)],check=True)
 assert replay.read_bytes()==(d/'guard.json').read_bytes()
 return d
def markers(b,prefix):return sorted(re.findall(prefix+r'[^\r\n]+',b.decode()))
def joined(repo,helper,hd,e):
 source=pins(repo,helper,hd);assert json.loads((e/'lineage.json').read_bytes())==source
 for n in ('lineage','versions','fmt','clippy','focused','full-debug','full-release','r63-debug','r63-release'):assert (e/(n+'.exit')).read_bytes()==b'0\n',n
 v=(e/'versions.log').read_text();assert 'rustc 1.101.0 (4fe83d837 2026-12-22)' in v and 'cargo 1.101.0 (6b5fa4792 2026-12-16)' in v and 'rustfmt 1.' in v and 'clippy 0.1.101' in v
 old=verify_old(hd,e);current=e/'focused';assert (current/'guard.exit').read_bytes()==b'0\n'
 replay=e/'corrected-guard-replay.json'
 subprocess.run(['python3','-B',str(hd/'verify-r71-world-surface.py'),'--mode','corrected','--dir',str(current),'--out',str(replay)],check=True)
 assert replay.read_bytes()==(current/'guard.json').read_bytes()
 assert (old/'analytic-fraction.json').read_bytes()==(current/'analytic-fraction.json').read_bytes()
 assert H((hd/'prior-geometry-actual.json').read_bytes())==PRIOR_MAP
 prior=json.loads((hd/'prior-geometry-actual.json').read_bytes());out={}
 for mode in ('debug','release'):
  full=(e/f'full-{mode}.log').read_bytes();groups,_=parse(full)
  assert len(groups)==26 and sum(g['passed'] for g in groups)==166
  additions={g['source']:g for g in groups if g['source'] in NEW}
  assert set(additions)==set(NEW)
  for name,expected in NEW.items():
   row=additions[name];assert row['passed']==len(expected) and set(map(tuple,row['named']))=={(n,'ok') for n in expected}
  kept=[g for g in groups if g['source'] not in NEW];assert len(kept)==24 and sum(g['passed'] for g in kept)==160 and canonical(kept)==PRIOR
  assert sorted(kept,key=lambda x:(x['source'],x['subgroup']))==prior['profiles'][mode]['groups']
  old_legacy=markers((old/f'{mode}-legacy.log').read_bytes(),'R71_WORLD_');new_legacy=markers((current/f'{mode}-legacy.log').read_bytes(),'R71_WORLD_');new_desired=markers((current/f'{mode}-desired.log').read_bytes(),'R71_WORLD_')
  assert old_legacy==new_legacy and len(new_legacy)==2 and H('\n'.join(new_legacy).encode())==LEGACY and len(new_desired)==4 and H('\n'.join(new_desired).encode())==DESIRED
  retained_raw=(e/f'r63-{mode}.log').read_bytes();retained,rows=parse(retained_raw,focused=True)
  expected=[g for g in kept if g['source'] in R63]
  assert sorted(retained,key=lambda x:x['source'])==sorted(expected,key=lambda x:x['source'])
  assert set(rows)==set(R63)
  out[mode]={'full_tests':166,'full_groups':26,'full_named_sha256':canonical(groups),'full_raw_sha256':H(full),'prior_named_tests':160,'prior_named_groups':24,'prior_named_sha256':canonical(kept),'legacy_exact_markers':2,'legacy_marker_sha256':LEGACY,'desired_tests':4,'desired_markers':4,'desired_marker_sha256':DESIRED,'r63_actual_retained_named_tests':8,'r63_actual_retained_markers':52,'r63_actual_marker_rows':rows,'r63_raw_sha256':H(retained_raw)}
 assert out['debug']['full_named_sha256']==out['release']['full_named_sha256'] and out['debug']['r63_actual_marker_rows']==out['release']['r63_actual_marker_rows']
 return {'classification':'R71_actual_world_surface_corrected_and_retained_geometry_PASS','source':source,'old_original':{'run':51976364272,'artifact':17923286645,'sha256':OLD_SHA,'guard_sha256':OLD_GUARD},'prior_full':{'run':prior['run'],'artifact':prior['artifact'],'sha256':prior['original_sha256'],'retained_geometry_named_sha256':PRIOR},'profiles':out,'strict':{k:{'exit':0,'raw_sha256':H((e/(k+'.log')).read_bytes())} for k in ('fmt','clippy')},'scope':'Static represented affine world/rest triangle surface only. R63 focused raw markers are actual cross-profile comparisons, not a claimed cross-host historical marker digest. All prior geometry named groups independently retained.'}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('inputs','joined'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--helper',required=True);p.add_argument('--helper-dir',type=pathlib.Path,required=True);p.add_argument('--evidence',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 o=pins(a.repo,a.helper,a.helper_dir) if a.phase=='inputs' else joined(a.repo,a.helper,a.helper_dir,a.evidence)
 a.out.write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
