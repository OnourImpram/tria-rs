#!/usr/bin/env python3
# Independent read-only original R39 physics guarded native archive verification.
import zipfile,hashlib,json,stat,sys,collections
sha=lambda b:hashlib.sha256(b).hexdigest()
assert len(sys.argv)==3, 'usage: python3 -B physics-independent-audit.py DEBUG_ZIP RELEASE_ZIP'
files={'debug':(sys.argv[1],17813899198,159820018997,15714,'853c77d40bb5c149f0450c66296c84515044ee02ea2a9120150acf73e2513fa7'),'release':(sys.argv[2],17814474254,159820019238,15707,'5032b546484fcec9ab339ff506b8f363fb58115f6af95c1420b4f26925bbb90d')}
source='3bfd1795e5d2c843474b5c2f6d169a2cefe3a0e5'
tree='7c1d520f60fd7ade6941143da52e050afc9df4a6'
helper='c8bbf6932429ab70e357ea65708450fe66e427bb'
helper_tree='fb27ab2de5a18386ba5774e58424277348e121c7'
base='69b8a755554b7fd90c144fede2c0e7d691866d0d'
pins=["c88a22a6a725043d5e5c4c95cd6c3ff2a2d863e7d1c0311a9223b773f26e71c6  crates/tria-physics/tests/r39_spherical_plane_translation.rs","a124c9a7ed3c432e1963c1cbd34300f6d6445f2e28f1bd812b49c0e59c7da424  crates/tria-wgpu/tests/r39_particle_low_opacity.rs","7a1d2e712c918a09f6808f5a85b0622b05b5902a1262f52f4ea4fbf2c76fe499  crates/tria/tests/r39_obj_smoothing_material_seam.rs","b063db91a0e9e3d90e1aa1b915b2981a503a17188630af27a757490c20666a47  docs/R39_FIRST_LOST_RENDER_VIEWPORT.md","800b9bfffcf521b802e5a0579dcb08f9a140f1da46330d744cb3250c73245365  docs/R39_PARTICLE_LOW_OPACITY_DESIGN.md","fb80146ea4513332d4b4163c0a46217ba6f6a1964b2c775ccf25d8ec30e1e39f  packages/tria-web/test/r39-custom-resolver-buffer-ownership.test.mjs","431a6f3d9a969f576d89023a0f91b73a4eaef4d5afec42b21c90472a5f5a6494  scripts/verify-r39-crate-source-content.py","d6949987e464a1a673d180946d33329c6dbfa2186894a4ed397393f95cca009a  scripts/verify-r39-custom-resolver-buffer-ownership.py","148390f6ea04db3123f2ac5d9370e361811f47162796514f7aa86cc6850badfa  scripts/verify-webgpu-first-lost-render-viewport-receipt.py","5a3db8a990e7efe3f5c05462dbfdb9b27b04e2f694eb6ca61614741ae335ca0b  scripts/verify-webgpu-first-lost-render-viewport.cjs"]
git_pins=["100644 blob 7177fdf21bc6e81bcfa1b511f7f89c21725dab4f\tcrates/tria-physics/tests/r39_spherical_plane_translation.rs","100644 blob 589025f499a6ca8ca45d1b1d6cb85ba6b9620d11\tcrates/tria-wgpu/tests/r39_particle_low_opacity.rs","100644 blob 433f402dc8d7a6d333aac912956c9cc15c00f821\tcrates/tria/tests/r39_obj_smoothing_material_seam.rs","100644 blob e4f1ace9af59850a71a7e06d1696bf1a8536b33a\tdocs/R39_FIRST_LOST_RENDER_VIEWPORT.md","100644 blob 2e8a4ea7472c6a4a25108f12eff8f5b93e4f2a45\tdocs/R39_PARTICLE_LOW_OPACITY_DESIGN.md","100644 blob 22eaf6b688f9a933f2bf72ea06e9b2118dcfb5be\tpackages/tria-web/test/r39-custom-resolver-buffer-ownership.test.mjs","100644 blob 7c6469c99dc79b9f8df2e95850f4a4562ca2a01f\tscripts/verify-r39-crate-source-content.py","100644 blob 2c952cb47aba6836298eb2ddaab904348bbd7024\tscripts/verify-r39-custom-resolver-buffer-ownership.py","100644 blob 4eb52ec4aff569c3e91d44bdbb36115837220488\tscripts/verify-webgpu-first-lost-render-viewport-receipt.py","100644 blob fc346da0bd6f4760417a0da17982965b3ce68c95\tscripts/verify-webgpu-first-lost-render-viewport.cjs"]
paths=sorted(x.split('  ')[1] for x in pins)
profiles={}; receipts={}
for profile,(p,artifact,job,size,digest) in files.items():
 raw=open(p,'rb').read(); assert len(raw)==size and sha(raw)==digest
 with zipfile.ZipFile(p) as z:
  names=z.namelist()
  assert z.testzip() is None and len(names)==13 and len(set(names))==13
  assert all(not x.is_dir() and stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFREG) and not x.filename.startswith('/') and '..' not in x.filename.split('/') for x in z.infolist())
  manifest={}
  for line in z.read('SHA256SUMS').decode().splitlines():
   h,n=line.split('  ./'); assert n not in manifest and sha(z.read(n))==h
   manifest[n]=h
  assert len(manifest)==12 and set(manifest)==set(names)-{'SHA256SUMS'}
  assert z.read('source.txt').decode().splitlines()==[helper,helper_tree,source,tree,base]
  assert z.read('profile.txt').decode().strip()==profile
  assert z.read('helper-paths.txt').decode().splitlines()==['.github/workflows/ci.yml','.github/workflows/r39-guarded-native-baselines.yml']
  assert sorted(z.read('source-fixtures.sha256').decode().splitlines())==sorted(pins)
  assert sorted(z.read('source-fixtures.git-tree.txt').decode().splitlines())==sorted(git_pins)
  assert z.read('source-paths.txt').decode().splitlines()==paths and len(paths)==10
  assert sha(z.read('physics-guard.py'))=='7f229da93b4fd8f0f075817c03f827dcb9135eeaa67da8b0aedac45231212d82'
  rc=int(z.read('physics.exit')); assert rc==101
  ns={'__name__':'archive_replay'};exec(compile(z.read('physics-guard.py'),'<exact owner classifier>','exec'),ns)
  r=ns['classify_r39_physics'](z.read('physics.log').decode(),rc)
  b=(json.dumps(r,indent=2)+'\n').encode()
  assert b==z.read('physics-classification.json')
  assert len(r['rows'])==216 and r['controls']==184 and r['candidates']==32 and len(r['faults'])==32 and r['verdict']=='guarded_red'
  assert r['rows_sha256']=='ce0aead09ef3ee8a0a02a7b716ddc6b27269415dd57c7f88b8a5d50e0218b768'
  assert r['control_rows_sha256']=='e7d3c5090a9a9c07a39c6b886006d24d8a575e6f05957744ef0080f8997e7b78'
  assert r['stable_inputs_sha256']=='9c98e4242e4de08ba133a13617fd5e9c2f20409e7bea53020d9840f7cf46b3be'
  counts=collections.Counter((x['case'],x['plane_sensor']) for x in r['rows'] if x['observed']=='legacy_fault')
  assert counts=={('near_miss','false'):8,('near_miss','true'):8,('near_hit','false'):8,('near_hit','true'):8}
  examples={x['case']:{k:x[k] for k in ('case','shape','placement','projected','distance','legacy','expected','actual','depth','contacts','triggers','exact_state')} for x in r['rows'] if x['case'] in ('near_hit','near_miss') and x['placement']=='positive' and x['shape']=='sphere' and x['plane_sensor']=='false' and x['reverse']=='false'}
  profiles[profile]={'artifact':artifact,'job':job,'bytes':size,'sha256':digest,'members':13,'manifest_members':12,'crc':True,'all_source_pins':10,'replay_exact':True,'classification_sha256':sha(b),'raw_log_sha256':sha(z.read('physics.log')),'manifest_sha256':sha(z.read('SHA256SUMS')),'rc':rc,'controls':184,'faults':32,'rows_sha256':r['rows_sha256'],'control_rows_sha256':r['control_rows_sha256'],'stable_inputs_sha256':r['stable_inputs_sha256'],'fault_counts':{'near_miss_solid':8,'near_miss_trigger':8,'near_hit_solid':8,'near_hit_trigger':8},'examples':examples,'all_member_hashes':manifest}
  receipts[profile]=b
assert receipts['debug']==receipts['release']
print(json.dumps({'run':51700361048,'source':source,'tree':tree,'helper':helper,'helper_tree':helper_tree,'base':base,'profiles':profiles,'classification_identical':True,'scope':'Exact guarded red baseline, all controls passed, original actual RC101; no correction claim.'},indent=2))
