#!/usr/bin/env python3
"""Strict old boundary controls / new all-hit actual guard, both profiles."""
import argparse,hashlib,json,pathlib,re
H=lambda b:hashlib.sha256(b).hexdigest()
MODEL='25225c18792acf89ee9b25c2b80e4794c0388fc47b97eed2e91586f725f7e66c'
DIGEST={'legacy':'9dca6a23af2e6586ed8a186fff8528cbfe60d174d78069ca7315a9cf7b148aee','desired':'d6349942ce9db402f83eeac44203b9addb51549f3f04cf0e2289ea7b1a7807ee'}
TARGET={'legacy':'r76_all_ray_max_distance_legacy','desired':'r76_all_ray_max_distance_desired'}
TEST={'legacy':'r76_legacy_representable_distance_rounding_boundary','desired':'r76_desired_all_hit_representable_distance_rounding_boundary'}
def runtime(raw,kind,m):
 s=raw.decode();assert len(re.findall(r'(?m)^\s*Running tests/'+TARGET[kind]+r'\.rs \(',s))==1
 assert re.findall(r'(?m)^running (\d+) tests?\s*$',s)==['1']
 assert re.findall(r'(?m)^test ([a-z0-9_]+) \.\.\. ',s)==[TEST[kind]]
 assert re.findall(r'(?m)^(ok|FAILED)$',s)==['ok']
 assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',s)==[('ok','1','0','0','0','0')]
 assert not re.search(r'(?m)^error(?:\[E\d+\])?:|panicked at|^failures:',s)
 rows=re.findall(r'R76_ALL_RAY_MAX(?:_TERMINAL)? [^\r\n]+',s)
 assert rows==m['markers'][kind] and len(rows)==len(set(rows))==13
 assert H('\n'.join(rows).encode())==DIGEST[kind]
 return dict(exit=0,tests=1,passed=1,cases=12,markers=13,marker_sha256=DIGEST[kind],marker_rows=rows,raw_bytes=len(raw),raw_sha256=H(raw))
def missing(raw):
 s=raw.decode()
 assert not re.search(r'(?m)^\s*Running tests/|^running \d+ tests?|^test result:|R76_ALL_RAY_MAX|panicked at',s)
 matches=re.findall(r'(?m)^error\[(E0599)\]: no method named `intersect_all` found for reference `([^\n]+)` in the current scope\n\s*--> ([^\n]+)$',s)
 assert matches==[('E0599','&MeshData','crates/tria-geometry/tests/r76_all_ray_max_distance_desired.rs:6:64'),('E0599',"&MeshBvh<'_>",'crates/tria-geometry/tests/r76_all_ray_max_distance_desired.rs:7:64')]
 assert len(re.findall(r'(?m)^error\[E\d+\]:',s))==2
 assert re.findall(r'(?m)^error:.*$',s)==['error: could not compile `tria-geometry` (test "r76_all_ray_max_distance_desired") due to 2 previous errors']
 return dict(exit=101,classification='only missing proposed all-hit APIs, no runtime desired result',diagnostics=matches,raw_bytes=len(raw),raw_sha256=H(raw))
def verify(root,phase):
 b=(root/'analytic.json').read_bytes();assert H(b)==MODEL;m=json.loads(b);assert m['marker_sha256']==DIGEST
 result={'phase':phase,'analytic_sha256':MODEL,'profiles':{}}
 for p in ('debug','release'):
  def raw(k,rc):
   n=p+'-'+k;assert (root/(n+'.exit')).read_bytes()==(str(rc)+'\n').encode();return (root/(n+'.log')).read_bytes()
  result['profiles'][p]=dict(legacy=runtime(raw('legacy',0),'legacy',m),desired=missing(raw('desired',101)) if phase=='old' else runtime(raw('desired',0),'desired',m))
 result['classification']='R76_supplemental_actual_old_nearest_slab_boundary_and_missing_all_hit_APIs' if phase=='old' else 'R76_supplemental_actual_corrected_all_hit_rounding_boundary_prior_controls_exact'
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('old','corrected'),required=True);p.add_argument('--dir',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args();a.out.write_text(json.dumps(verify(a.dir,a.phase),sort_keys=True,indent=2)+'\n')
