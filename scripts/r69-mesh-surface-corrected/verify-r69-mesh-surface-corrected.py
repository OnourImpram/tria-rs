#!/usr/bin/env python3
"""Strict R69 admitted old to actual corrected native proof, with raw replay and exact source pin."""
import argparse,hashlib,json,pathlib,subprocess,tempfile
H=lambda b:hashlib.sha256(b).hexdigest()
OLD_PIN_SHA='9750efd07ca8238c7be450e982f2f77b59af9f65fedfee94709416faf5e532e6'
REF_SHA='a88d44f030ba01c00c0b0c859c525ade37f89a0e5b07c1fbe81c355f28628a55'
CORE_PINS={
 'run-r69-mesh-surface.sh':'bcdae0a2c290181bd65b91f4a542731686e11ea9e3c9ac95d0fbd98ddb511081','verify-r69-mesh-surface.py':'467095d96c360f3a5fd3a45ff732fc46f67b734a26975d7acd3913970704d3ed',
 'run-r69-mesh-scaled-pose.sh':'a15d872016b05d36da84bf34b5e55cf41d5a458d306f788d21c1e90678b18d00','verify-r69-mesh-scaled-pose.py':'d0ff2475a85fc2584aba42aabc2928a84adcc2708badd45ac36aedb35e430d62',
 'verify-r69-mesh-surface-joined.py':'2bf5efc47b9d1f318c76a2868d5153aec1dd50163f0e2fe21c741c45682ee17d','verify-r69-mesh-fraction.py':'f210ef9ab52555645e6f829fb59a3ee81507330ee33e06ef8889c3309cd2ac3d','fraction-receipt.json':REF_SHA,
 'old-immutable-pins.json':OLD_PIN_SHA}
F='crates/tria-physics/tests/r69_mesh_surface_desired.rs'
S='crates/tria-physics/tests/r69_mesh_surface_scaled_pose.rs'
SUP='crates/tria-physics/tests/r69_mesh_surface_support/mod.rs'
LEG='crates/tria-physics/tests/r69_mesh_surface_legacy.rs'
PATHS={F,S,SUP,LEG,'crates/tria-physics/src/lib.rs','crates/tria-physics/src/mesh.rs','crates/tria-physics/src/primitive_overlap.rs','docs/PHYSICS_MESH_SURFACE_OCCUPANCY.md'}
LEGACY='f54a7eb98151a69c24b8ebec9cd8453b60742de619a68f04839645cc3dff7916'
DESIRED='8eb151dc6f2c944a53479717c8fb99a9c2e935074b57b385d23182659f110d99'
SCALED='589b92512d7835e7d568720caf291cf4cf92b4e6920449df70e7310acf79064b'
FIELDS=('tests','markers','named_rows','marker_sha256_sorted_no_terminal_lf')
P_NAMES={'guard.exit','guard.log','guard.json'}|{f'{kind}-{p}.{s}' for kind in ('legacy','desired') for p in ('debug','release') for s in ('log','exit')}
S_NAMES={'guard.exit','guard.log','guard.json'}|{f'scaled-{p}.{s}' for p in ('debug','release') for s in ('log','exit')}
def raw_inventory(directory):
 return {p.relative_to(directory).as_posix():{'bytes':p.stat().st_size,'sha256':H(p.read_bytes())} for p in sorted(directory.rglob('*')) if p.is_file()}
def none_symlink(directory):
 assert all(not p.is_symlink() for p in directory.rglob('*'))
def verify_inputs(a):
 r=a.repo;h=a.helper;old=a.old
 git=lambda *args:subprocess.check_output(['git','-C',str(r),*args])
 for n,sha in CORE_PINS.items():assert H((h/n).read_bytes())==sha,n
 pins=json.loads((h/'old-immutable-pins.json').read_bytes());assert pins['schema']=='r69_mesh_surface_admitted_old_immutable_pins_v1'
 assert (pins['run'],pins['job'],pins['artifact'])==(51954335793,160633141105,17913679828)
 assert pins['outer_archive']['sha256']=='6ee2c30c5c5bca91bbe4844116f503d8e6fb4ec4f4307eebc0eb1b068334cbfd' and pins['outer_archive']['bytes']==16664
 none_symlink(old);assert len(pins['raw_members'])==34 and raw_inventory(old)==pins['raw_members']
 # The original fixture copies are exact source-bound bytes from the V1
 # admitted test commit; formatter changes to current fixtures never rewrite
 # historic compiler spans or the independent rational reference.
 for path,sha in pins['fixture_pins'].items():assert H((h/'old-source'/path).read_bytes())==sha
 if subprocess.run(['git','-C',str(r),'cat-file','-e',pins['test_source']+'^{commit}'],capture_output=True).returncode==0:
  for path in pins['fixture_pins']:assert git('show',pins['test_source']+':'+path)==(h/'old-source'/path).read_bytes()
 cur=json.loads(a.current_pins.read_bytes());assert cur['schema']=='r69_mesh_surface_actual_formatted_product_pins_v1' and set(cur['paths'])==PATHS
 assert git('rev-parse','HEAD','HEAD^','HEAD~1^{tree}').decode().splitlines()==[a.expected_helper,cur['product'],cur['tree']]
 assert not git('status','--porcelain','--untracked-files=no')
 assert not git('diff','--name-status','HEAD^','HEAD','--','crates/tria-physics','crates/tria-geometry','docs/PHYSICS_MESH_SURFACE_OCCUPANCY.md')
 for path,pin in cur['paths'].items():
  b=(r/path).read_bytes();assert b==git('show',cur['product']+':'+path)==git('show','HEAD:'+path)
  assert len(b)==pin['bytes'] and H(b)==pin['sha256'] and git('rev-parse','HEAD:'+path).decode().strip()==pin['git'],path
 with tempfile.TemporaryDirectory() as t:
  t=pathlib.Path(t);actual_ref=t/'fraction.json';old_join=t/'old-joined.json'
  rz=subprocess.run(['python3','-B',str(h/'verify-r69-mesh-fraction.py'),'--support',str(h/'old-source'/SUP),'--out',str(actual_ref)],capture_output=True)
  assert rz.returncode==0 and not rz.stdout and not rz.stderr and actual_ref.read_bytes()==(h/'fraction-receipt.json').read_bytes()
  rz=subprocess.run(['python3','-B',str(h/'verify-r69-mesh-surface-joined.py'),'--repo',str(h/'old-source'),'--helper',str(h),'--evidence',str(old),'--out',str(old_join)],capture_output=True)
  assert rz.returncode==0 and not rz.stdout and not rz.stderr,(rz.stdout,rz.stderr)
  assert old_join.read_bytes()==(old/'joined.json').read_bytes() and H(old_join.read_bytes())==pins['joined_sha256']
  old_primary=json.loads((old/'primary/guard.json').read_bytes())['profiles'];old_scaled=json.loads((old/'scale/guard.json').read_bytes())['profiles']
 assert old_primary==pins['primary_profiles'] and old_scaled==pins['scaled_profiles']
 return {'schema':'r69_mesh_surface_corrected_inputs_exact_v1','helper':a.expected_helper,'product':cur['product'],'tree':cur['tree'],'current_pins_sha256':H(a.current_pins.read_bytes()),'current_paths':cur['paths'],'old_pins_sha256':OLD_PIN_SHA,'old_original_archive':pins['outer_archive'],'old_raw_member_count':len(pins['raw_members']),'old_join_replay_sha256':pins['joined_sha256'],'reference_sha256':REF_SHA,'old_primary_profiles':old_primary,'old_scaled_profiles':old_scaled}
def replay_current(h,d,names,guard,fixture,out):
 none_symlink(d);assert set(raw_inventory(d))==names and (d/'guard.exit').read_bytes()==b'0\n'
 rz=subprocess.run(['python3','-B',str(h/guard),'--mode','corrected','--dir',str(d),'--fixture',str(fixture),'--reference',str(h/'fraction-receipt.json'),'--out',str(out)],capture_output=True)
 assert rz.returncode==0 and rz.stdout+rz.stderr==(d/'guard.log').read_bytes(),(rz.stdout,rz.stderr)
 b=out.read_bytes();assert b==(d/'guard.json').read_bytes()
 return json.loads(b),H(b),raw_inventory(d)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('inputs','joined'),required=True);p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--helper',type=pathlib.Path,required=True);p.add_argument('--old',type=pathlib.Path,required=True);p.add_argument('--current-pins',type=pathlib.Path,required=True);p.add_argument('--expected-helper',required=True);p.add_argument('--evidence',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 inputs=verify_inputs(a)
 if a.phase=='inputs':
  a.out.write_text(json.dumps(inputs,indent=2,sort_keys=True)+'\n');return
 h=a.helper;e=a.evidence;r=a.repo
 assert json.loads((e/'inputs.json').read_bytes())==inputs
 assert all((e/f'{n}.exit').read_bytes()==b'0\n' for n in ('inputs','versions','fmt','clippy','primary','scale'))
 versions=(e/'versions.log').read_text();assert 'rustc 1.101.0 (4fe83d837 2026-12-22)' in versions and 'cargo 1.101.0 (6b5fa4792 2026-12-16)' in versions
 with tempfile.TemporaryDirectory() as t:
  t=pathlib.Path(t);primary,psha,pm=replay_current(h,e/'primary',P_NAMES,'verify-r69-mesh-surface.py',r/F,t/'p.json');scale,ssha,sm=replay_current(h,e/'scale',S_NAMES,'verify-r69-mesh-scaled-pose.py',r/S,t/'s.json')
 assert primary['classification']=='mesh_surface_sphere_occupancy_controls_pass' and scale['classification']=='scaled_mesh_surface_pose_equivalence_pass'
 assert primary['reference_sha256']==scale['reference_sha256']==REF_SHA
 assert scale['fixture_sha256']==inputs['current_paths'][S]['sha256']
 for profile in ('debug','release'):
  old=inputs['old_primary_profiles'][profile];old_scale=inputs['old_scaled_profiles'][profile]
  new=primary['profiles'][profile];sc=scale['profiles'][profile]
  assert old['missing']['diagnostic']=='E0599' and old['missing']['line']==10 and old['missing']['exit']==101
  assert old_scale['diagnostic']=='E0599' and old_scale['line']==9 and old_scale['exit']==101
  assert all(old['legacy'][k]==new['legacy'][k] for k in FIELDS)
  assert (new['legacy']['tests'],new['legacy']['markers'],new['legacy'][FIELDS[-1]])==(1,3,LEGACY)
  assert (new['desired']['tests'],new['desired']['markers'],new['desired'][FIELDS[-1]])==(3,23,DESIRED)
  assert (sc['tests'],sc['markers'],sc[FIELDS[-1]])==(1,7,SCALED)
 result={'classification':'R69_actual_old_and_corrected_native_mesh_surface_controls_pass','inputs':inputs,'actual_corrected':{'legacy_tests_both':2,'desired_tests_both':6,'scaled_tests_both':2,'marker_rows_both':66,'legacy_deterministic_fields_exact':True},'primary_new_receipt_sha256':psha,'scale_new_receipt_sha256':ssha,'primary_raw_members':pm,'scale_raw_members':sm,'primary_profiles':primary['profiles'],'scaled_profiles':scale['profiles'],'strict_actual':{'fmt_exit':0,'fmt_log_sha256':H((e/'fmt.log').read_bytes()),'clippy_exit':0,'clippy_log_sha256':H((e/'clippy.log').read_bytes())},'scope':'Both profiles original healthy old controls retained, four exact old missing API diagnostics and actual corrected primary/scaled targets; no timing, universal exact arithmetic, mesh-solid, CCD or contact claim.'}
 a.out.write_text(json.dumps(result,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':main()
