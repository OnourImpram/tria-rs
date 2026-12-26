#!/usr/bin/env python3
"""Join exact old physics primary and scaled supplement real artifacts, no native execution."""
import argparse,hashlib,json,pathlib,subprocess,tempfile
H=lambda b:hashlib.sha256(b).hexdigest()
P_NAMES={'guard.exit','guard.log','guard.json'}|{f'legacy-{p}.{s}' for p in ('debug','release') for s in ('log','exit')}|{f'desired-check-{p}.{s}' for p in ('debug','release') for s in ('jsonl','stderr','exit')}
S_NAMES={'guard.exit','guard.log','guard.json'}|{f'scaled-check-{p}.{s}' for p in ('debug','release') for s in ('jsonl','stderr','exit')}
PINNED_REF='a88d44f030ba01c00c0b0c859c525ade37f89a0e5b07c1fbe81c355f28628a55'
LEGACY='f54a7eb98151a69c24b8ebec9cd8453b60742de619a68f04839645cc3dff7916'
def replay(h,d,names,guard,fixture,ref,out):
 assert {p.name for p in d.iterdir()}==names and all(p.is_file() and not p.is_symlink() for p in d.iterdir())
 assert (d/'guard.exit').read_bytes()==b'0\n'
 x=subprocess.run(['python3','-B',str(h/guard),'--mode','baseline','--dir',str(d),'--fixture',str(fixture),'--reference',str(ref),'--out',str(out)],capture_output=True)
 assert x.returncode==0 and x.stdout+x.stderr==(d/'guard.log').read_bytes()
 actual=(d/'guard.json').read_bytes();assert out.read_bytes()==actual
 return json.loads(actual),H(actual),{n:{'bytes':len((d/n).read_bytes()),'sha256':H((d/n).read_bytes())} for n in sorted(names)}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--helper',type=pathlib.Path,required=True);p.add_argument('--evidence',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 h=a.helper;e=a.evidence;r=a.repo;ref=h/'fraction-receipt.json'
 assert H(ref.read_bytes())==PINNED_REF and (e/'fraction.actual.json').read_bytes()==ref.read_bytes()
 assert all((e/f'{name}.exit').read_bytes()==b'0\n' for name in ('inputs','versions','fraction','primary','scale'))
 with tempfile.TemporaryDirectory() as t:
  t=pathlib.Path(t)
  pf=r/'crates/tria-physics/tests/r69_mesh_surface_desired.rs';sf=r/'crates/tria-physics/tests/r69_mesh_surface_scaled_pose.rs'
  primary,psha,pm=replay(h,e/'primary',P_NAMES,'verify-r69-mesh-surface.py',pf,ref,t/'p.json')
  scale,ssha,sm=replay(h,e/'scale',S_NAMES,'verify-r69-mesh-scaled-pose.py',sf,ref,t/'s.json')
 assert primary['classification']=='guarded_missing_additive_mesh_surface_query' and scale['classification']=='guarded_missing_additive_scaled_mesh_surface_query'
 for profile in ('debug','release'):
  p=primary['profiles'][profile];s=scale['profiles'][profile]
  assert (p['legacy']['tests'],p['legacy']['markers'],p['legacy']['marker_sha256_sorted_no_terminal_lf'])==(1,3,LEGACY)
  assert (p['missing']['diagnostic'],p['missing']['exit'],p['missing']['line'])==('E0599',101,10)
  assert (s['diagnostic'],s['exit'],s['line'])==('E0599',101,9)
 result={'classification':'actual_old_r69_physics_primary_and_scaled_guarded_additive_absence','native':{'legacy_tests_both':2,'legacy_markers_both':6,'primary_missing_diagnostics_both':2,'scale_missing_diagnostics_both':2,'no_old_supplement_runtime':True},'primary_receipt_sha256':psha,'scaled_receipt_sha256':ssha,'primary_raw_members':pm,'scaled_raw_members':sm,'reference_sha256':PINNED_REF,'source_lineage_log_sha256':H((e/'inputs.log').read_bytes()),'toolchain_actual_log_sha256':H((e/'versions.log').read_bytes()),'scope':'Original healthy old native mesh ray/primitive controls and two separately guarded absent additive query targets. No old defect, no solid shell or CCD claim.'}
 a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':main()
