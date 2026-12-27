#!/usr/bin/env python3
"""Exact three admitted old artifacts, corrected per-contact proof, full geometry retained names."""
import argparse,hashlib,importlib.util,json,pathlib,re,subprocess,sys
H=lambda b:hashlib.sha256(b).hexdigest()
D=pathlib.Path(__file__).resolve().parent
SCOPES={'primary':'verify-all-ray.py','boundary':'verify-max-distance.py','midpoint':'verify-midpoint.py'}
HISTORICAL_SHA='5163a989f24eada2c770701392fa697606a0456139616fd2541d509dd0492b7e'
PRIOR_GEOMETRY='f6c3acf545d22ccf0c63b871397d17388ea8c8b7e52c384cd0089be27b666bff'
def load(p,name):
 spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def serialize(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def inventory(root):
 paths=sorted(root.rglob('*'));assert all(not p.is_symlink() for p in paths)
 return {str(p.relative_to(root)):dict(bytes=p.stat().st_size,sha256=H(p.read_bytes())) for p in paths if p.is_file()}
def manifest(root):
 files=inventory(root)
 for n,sub in [('SHA256SUMS',''),('focused/SHA256SUMS','focused/')]:
  lines=(root/n).read_text().splitlines();seen={}
  for l in lines:
   h,name=l.split('  ./',1);name=sub+name
   assert name in files and name not in seen and files[name]['sha256']==h;seen[name]=h
  assert set(seen)=={k for k in files if k.startswith(sub)}-{n}
 return files
def old_inputs(old,historical):
 result={}
 for name,guard in SCOPES.items():
  path=old/name;pin=historical[name]
  assert manifest(path)==pin['files'],name
  assert json.loads((path/'lineage.json').read_bytes())==pin['lineage']
  assert (path/'focused.exit').read_bytes()==(path/'focused/guard.exit').read_bytes()==b'0\n'
  m=load(D/name/guard,name+'_old')
  actual=m.verify(path/'focused','old')
  assert serialize(actual)==(path/'focused/guard.json').read_bytes()
  assert H(serialize(actual))==pin['guard_sha256']
  result[name]=actual
 return result
def source(repo,helper,pins):
 v=load(D.parent/'r76-full-native'/'verify-workspace.py','full')
 assert (D.parent/'r76-full-native'/'current-pins.json').is_file()
 identity=v.source_pin(repo,helper,json.loads((D.parent/'r76-full-native'/'current-pins.json').read_bytes()))
 if pins is not None:
  assert identity==pins['root_native']
 def git(*a):return subprocess.check_output(['git','-C',str(repo),*a])
 roots=('Cargo.toml','Cargo.lock','crates/tria-math','crates/tria-geometry')
 b=git('ls-tree','-r',identity['product'],'--',*roots)
 assert len(b.splitlines())==78 and b==git('ls-tree','-r','HEAD','--',*roots)
 current=json.loads((D/'geometry-current-pins.json').read_bytes())
 assert (identity['product'],identity['product_tree'],identity['preformat_product'])==(current['current'],current['current_tree'],current['preformat'])
 assert H(b)==current['geometry_closure_sha256'] and current['geometry_closure_entries']==78
 for row in current['formatter_rows']:
  n=row['path']
  for c,label in [(identity['preformat_product'],'old'),(identity['product'],'new')]:
   raw=git('show',c+':'+n)
   assert (len(raw),H(raw),git('rev-parse',c+':'+n).decode().strip())==(row[label+'Bytes'],row[label+'Sha256'],row[label+'GitBlob'])

 return dict(root_native=identity,geometry_closure_entries=78,geometry_closure_sha256=H(b))
def case_receipts(e,old):
 results={}
 for name,guard in SCOPES.items():
  p=e/name;m=load(D/name/guard,name+'_current')
  assert (e/(name+'.exit')).read_bytes()==(p/'guard.exit').read_bytes()==b'0\n'
  manifest_current=(p/'SHA256SUMS').read_text().splitlines();files=inventory(p);seen={}
  for l in manifest_current:
   h,n=l.split('  ./',1);assert n in files and n not in seen and files[n]['sha256']==h;seen[n]=h
  assert set(seen)==set(files)-{'SHA256SUMS'}
  cur=m.verify(p,'corrected')
  assert serialize(cur)==(p/'guard.json').read_bytes()
  for profile in ('debug','release'):
   before=old[name]['profiles'][profile];after=cur['profiles'][profile]
   assert before['legacy']['marker_rows']==after['legacy']['marker_rows']
   assert before['legacy']['marker_sha256']==after['legacy']['marker_sha256']
   if name=='primary':
    for key in ('names','markers','marker_sha256','passed'):assert before['retained_r75'][key]==after['retained_r75'][key]
  assert cur['profiles']['debug']['desired']['marker_rows']==cur['profiles']['release']['desired']['marker_rows']
  if name=='primary':assert cur['official']==old[name]['official']
  results[name]={'guard_sha256':H(serialize(cur)),'old_legacy_exact_both':True,'actual':cur}
 return results
def geometry(e,repo,product):
 inv=load(D/'geometry-inventory.py','geometry')
 full=load(D.parent/'r76-full-native'/'verify-workspace.py','full_geometry')
 expect={s:n for (p,s),n in full.NEW_GROUPS.items() if p=='tria-geometry'}
 result={}
 for ph in ('debug','release'):
  assert (e/(ph+'-geometry.exit')).read_bytes()==b'0\n'
  raw=(e/(ph+'-geometry.log')).read_bytes();groups=inv.parse(raw,focused=True)
  assert inv.totals(groups)==(194,0,0,37)
  keep=[];new={};maps={};shifts=[]
  for row in groups:
   x=dict(row)
   if x['source'] in expect:
    assert x['source'] not in new and set(map(tuple,x['named']))=={(n,'ok') for n in expect[x['source']]} and x['passed']==1
    new[x['source']]=x['named'];continue
   if x['source'].startswith('Doc-tests '):x['named']=sorted([[full.map_doc(n,repo,product,maps,shifts),s] for n,s in x['named']])
   keep.append(x)
  assert set(new)==set(expect) and inv.totals(keep)==(188,0,0,31) and inv.canonical(keep)==PRIOR_GEOMETRY
  result[ph]=dict(passed=194,groups=37,canonical_sha256=inv.canonical(groups),prior_named_sha256=inv.canonical(keep),raw_bytes=len(raw),raw_sha256=H(raw),new=new,doc_shifts=shifts)
 assert result['debug']['canonical_sha256']==result['release']['canonical_sha256']
 return result
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('inputs','joined'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--helper',required=True);p.add_argument('--old',type=pathlib.Path,required=True);p.add_argument('--evidence',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 hp=(D/'historical-pins.json').read_bytes();assert H(hp)==HISTORICAL_SHA;hist=json.loads(hp)
 identity=source(a.repo,a.helper,None)
 old=old_inputs(a.old,hist)
 summary={k:{x:v for x,v in hist[k].items() if x!='files'} for k in SCOPES}
 for k in SCOPES:summary[k]['replayed_guard_sha256']=H(serialize(old[k]))
 initial=dict(source=identity,three_distinct_old_actual=summary)
 if a.phase=='inputs':a.out.write_bytes(serialize(initial));return
 assert (a.evidence/'inputs.json').read_bytes()==serialize(initial)
 assert (a.evidence/'inputs.exit').read_bytes()==(a.evidence/'versions.exit').read_bytes()==b'0\n'
 v=(a.evidence/'versions.log').read_text()
 assert 'rustc 1.101.0 (4fe83d837 2026-12-22)' in v and 'cargo 1.101.0 (6b5fa4792 2026-12-16)' in v
 result=dict(initial,classification='R76_actual_corrected_three_independent_all_hit_scopes',proofs=case_receipts(a.evidence,old),geometry=geometry(a.evidence,a.repo,identity['root_native']['product']))
 a.out.write_bytes(serialize(result))
if __name__=='__main__':main()
