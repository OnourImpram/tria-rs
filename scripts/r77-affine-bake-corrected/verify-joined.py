#!/usr/bin/env python3
"""Join exact admitted historical archive members to current actual corrected captures."""
import argparse,hashlib,json,pathlib,re,runpy
H=lambda b:hashlib.sha256(b).hexdigest()
OLD_OUTER='806d4432f9628e3daa62a2aff4b5ede20b1fdb755678120479eba40ae4e1752b'
OLD_NESTED='f903a4f0e3c926a39f685e1e8bcc587eb4c260454619abc76b7decd90a04bc66'
OLD_GUARD='b67c0216499c32fe9a97901f182f4bf15482b8a6f25d1396d3677cab232bbc9c'
OFFICIAL='80041e660a4f8a33a6a7e495b3b8c26dfe8a26204472a019050d2094be89c8c6'
SRC=pathlib.Path(__file__).resolve().parent
VERIFY=runpy.run_path(str(SRC/'verify-affine.py'))['verify']
def manifest(root,expected=None,count=None):
 b=(root/'SHA256SUMS').read_bytes();m={}
 if expected:assert H(b)==expected
 for line in b.decode().splitlines():
  sha,n=line.split('  ./',1);assert n not in m and re.fullmatch('[0-9a-f]{64}',sha) and not n.startswith('/') and '\\' not in n and '..' not in pathlib.Path(n).parts;m[n]=sha
 files={str(p.relative_to(root)):H(p.read_bytes()) for p in root.rglob('*') if p.is_file() and p!=root/'SHA256SUMS'}
 assert m==files and (count is None or len(m)==count)
 return dict(files=len(m),sha256=H(b))
def exact_guard(root,phase):
 assert (root/'guard.exit').read_bytes()==b'0\n' and (root/'guard.log').read_bytes()==b''
 q=VERIFY(root,phase);b=(root/'guard.json').read_bytes();assert b==(json.dumps(q,sort_keys=True,indent=2)+'\n').encode()
 return q,H(b)
def old_actual(root):
 outer=manifest(root,OLD_OUTER,37);e=root/'focused';nested=manifest(e,OLD_NESTED,31)
 assert (root/'focused.exit').read_bytes()==b'0\n' and (root/'focused.log').read_bytes()==b''
 old,sha=exact_guard(e,'old');assert sha==OLD_GUARD
 lineage=json.loads((root/'lineage.json').read_bytes())
 assert lineage['actual_helper']=='e33b3aaf6629009d1972cb625ea733d8fd686f14' and lineage['actual_helper_tree']=='b7a0dd340f7bd67fb8fc0a8f5587007ff6bf9a5b' and lineage['test_only']=='2e391e6c66dba52570a9d27afa7ab7ee95acef8a' and lineage['accepted']=='e49421299acf045a49c0c4cb439e5ef04e20bbf7'
 assert old['official']['sha256']==OFFICIAL
 return old,dict(run=52054842275,job=160954186186,artifact=17953897316,provider_zip_sha256='7a26b5d917dc468defa59960ee25de1525e6a718522b82d396789c1026b76c83',provider_zip_bytes=26567,downloaded_member_manifest_exact=True,outer=outer,nested=nested,guard_sha256=sha,lineage_sha256=H((root/'lineage.json').read_bytes()))
def fields(mark):
 items=mark.split()[1:];q=dict(x.split('=',1) for x in items);assert len(q)==len(items);return q
def pair(prior,current):
 assert prior['official']==current['official'] and current['official']['sha256']==OFFICIAL
 assert prior['analytic_sha256']==current['analytic_sha256']
 profiles={}
 for profile in ('debug','release'):
  o=prior['profiles'][profile];n=current['profiles'][profile];assert (o['passed'],o['failed'],n['passed'],n['failed'])==(1,3,4,0)
  assert o['markers']==n['markers']==48
  a=o['actual'];b=n['actual'];assert set(a)==set(b)=={'healthy','anisotropic','dense','tiny-uniform'}
  assert a['healthy']['marker_rows']==b['healthy']['marker_rows'] and a['healthy']['rejects']==b['healthy']['rejects'] and len(b['healthy']['rejects'])==6
  changed=0;kind_counts={};retained=0
  for k in ('tiny-uniform','anisotropic','dense'):
   assert a[k]['exit']==101 and b[k]['exit']==0 and len(a[k]['marker_rows'])==len(b[k]['marker_rows'])==6
   for before,after in zip(a[k]['marker_rows'],b[k]['marker_rows']):
    x,y=fields(before),fields(after);assert x.keys()==y.keys();diff={z for z in x if x[z]!=y[z]}
    assert x['topology']==y['topology'] and x['fields_exact']==y['fields_exact']=='1'
    wanted={'hands','orientation'}|({'indices','facing'} if x['topology']=='triangle' else set());assert diff==wanted,(k,diff,wanted)
    assert x['orientation']=='0' and y['orientation']=='1' and x['hands']=='3f800000,bf800000,3f800000' and y['hands']=='bf800000,3f800000,bf800000'
    if x['topology']=='triangle':assert (x['indices'],y['indices'],x['facing'],y['facing'])==('0,1,2','0,2,1','negative','positive')
    changed+=1;kind_counts[x['topology']]=kind_counts.get(x['topology'],0)+1
  assert changed==18 and kind_counts=={'triangle':6,'line':6,'point':6}
  for k in ('legacy','desired'):
   x=o['retained_r61'][k];y=n['retained_r61'][k]
   assert {a:b for a,b in x.items() if not a.startswith('raw_')}=={a:b for a,b in y.items() if not a.startswith('raw_')}
   retained+=y['markers']
  assert retained==38
  profiles[profile]=dict(old_passed=1,old_failed=3,current_passed=4,current_failed=0,healthy_rows_exact=30,corrected_rows=18,orientation_only=True,topology_counts=kind_counts,typed_atomic_rejects_exact=6,r61_retained_tests=6,r61_retained_markers=retained,old_markers={k:v['marker_sha256'] for k,v in a.items()},current_markers={k:v['marker_sha256'] for k,v in b.items()},retained_marker_digests={k:y['marker_sha256'] for k,y in n['retained_r61'].items()})
 return profiles
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--old',type=pathlib.Path,required=True);p.add_argument('--current',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 old,historical=old_actual(a.old)
 result=dict(historical=historical,phase='old-only')
 if a.current:
  current_manifest=manifest(a.current,count=31);current,sha=exact_guard(a.current,'corrected');result.update(phase='corrected',current_manifest=current_manifest,current_guard_sha256=sha,profiles=pair(old,current),official=current['official'],classification='R77 corrected actual old/new orientation-only pair with exact healthy and retained R61')
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
