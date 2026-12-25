import zipfile,hashlib,json
from pathlib import Path
p=Path('tria-evidence/tria-r39-assets-baseline.zip')
b=p.read_bytes();sha=lambda x:hashlib.sha256(x).hexdigest()
assert (len(b),sha(b))==(8978,'348c869b0050255249555b3ee13a2b04f2e93c5f5ecfdb781b0cbab0f509804b')
with zipfile.ZipFile(p) as z:
 names=z.namelist();assert len(names)==len(set(names))==12 and z.testzip() is None
 manifests={p.removeprefix('./'):h for h,p in (l.split('  ',1)for l in z.read('SHA256SUMS').decode().splitlines())}
 assert len(manifests)==11 and set(manifests)==set(names)-{'SHA256SUMS'} and all(sha(z.read(n))==h for n,h in manifests.items())
 identity=z.read('source.txt').decode().splitlines()
 assert identity==['c8bbf6932429ab70e357ea65708450fe66e427bb','fb27ab2de5a18386ba5774e58424277348e121c7','3bfd1795e5d2c843474b5c2f6d169a2cefe3a0e5','7c1d520f60fd7ade6941143da52e050afc9df4a6','69b8a755554b7fd90c144fede2c0e7d691866d0d']
 assert z.read('helper-paths.txt').decode().splitlines()==['.github/workflows/ci.yml','.github/workflows/r39-guarded-native-baselines.yml']
 expected_sha="c88a22a6a725043d5e5c4c95cd6c3ff2a2d863e7d1c0311a9223b773f26e71c6  crates/tria-physics/tests/r39_spherical_plane_translation.rs\na124c9a7ed3c432e1963c1cbd34300f6d6445f2e28f1bd812b49c0e59c7da424  crates/tria-wgpu/tests/r39_particle_low_opacity.rs\n7a1d2e712c918a09f6808f5a85b0622b05b5902a1262f52f4ea4fbf2c76fe499  crates/tria/tests/r39_obj_smoothing_material_seam.rs\nb063db91a0e9e3d90e1aa1b915b2981a503a17188630af27a757490c20666a47  docs/R39_FIRST_LOST_RENDER_VIEWPORT.md\n800b9bfffcf521b802e5a0579dcb08f9a140f1da46330d744cb3250c73245365  docs/R39_PARTICLE_LOW_OPACITY_DESIGN.md\nfb80146ea4513332d4b4163c0a46217ba6f6a1964b2c775ccf25d8ec30e1e39f  packages/tria-web/test/r39-custom-resolver-buffer-ownership.test.mjs\n431a6f3d9a969f576d89023a0f91b73a4eaef4d5afec42b21c90472a5f5a6494  scripts/verify-r39-crate-source-content.py\nd6949987e464a1a673d180946d33329c6dbfa2186894a4ed397393f95cca009a  scripts/verify-r39-custom-resolver-buffer-ownership.py\n148390f6ea04db3123f2ac5d9370e361811f47162796514f7aa86cc6850badfa  scripts/verify-webgpu-first-lost-render-viewport-receipt.py\n5a3db8a990e7efe3f5c05462dbfdb9b27b04e2f694eb6ca61614741ae335ca0b  scripts/verify-webgpu-first-lost-render-viewport.cjs\n"
 expected_tree="100644 blob 7177fdf21bc6e81bcfa1b511f7f89c21725dab4f\tcrates/tria-physics/tests/r39_spherical_plane_translation.rs\n100644 blob 589025f499a6ca8ca45d1b1d6cb85ba6b9620d11\tcrates/tria-wgpu/tests/r39_particle_low_opacity.rs\n100644 blob 433f402dc8d7a6d333aac912956c9cc15c00f821\tcrates/tria/tests/r39_obj_smoothing_material_seam.rs\n100644 blob e4f1ace9af59850a71a7e06d1696bf1a8536b33a\tdocs/R39_FIRST_LOST_RENDER_VIEWPORT.md\n100644 blob 2e8a4ea7472c6a4a25108f12eff8f5b93e4f2a45\tdocs/R39_PARTICLE_LOW_OPACITY_DESIGN.md\n100644 blob 22eaf6b688f9a933f2bf72ea06e9b2118dcfb5be\tpackages/tria-web/test/r39-custom-resolver-buffer-ownership.test.mjs\n100644 blob 7c6469c99dc79b9f8df2e95850f4a4562ca2a01f\tscripts/verify-r39-crate-source-content.py\n100644 blob 2c952cb47aba6836298eb2ddaab904348bbd7024\tscripts/verify-r39-custom-resolver-buffer-ownership.py\n100644 blob 4eb52ec4aff569c3e91d44bdbb36115837220488\tscripts/verify-webgpu-first-lost-render-viewport-receipt.py\n100644 blob fc346da0bd6f4760417a0da17982965b3ce68c95\tscripts/verify-webgpu-first-lost-render-viewport.cjs\n"
 assert z.read('source-fixtures.sha256').decode()==expected_sha
 assert sorted(z.read('source-fixtures.git-tree.txt').decode().splitlines())==sorted(expected_tree.splitlines())
 paths=[l.split('  ',1)[1]for l in expected_sha.splitlines()]
 assert len(paths)==10 and set(z.read('source-paths.txt').decode().splitlines())==set(paths)
 g=z.read('assets-guard.py');assert sha(g)=='063ba24557d53f0ab1abd55f16c23c2b87b500ffaec584aeaaa26027c83603bc'
 ns={};exec(compile(g,'assets-guard.py','exec'),ns)
 pure=ns['self_test']();assert pure['passed']==12
 rc=int(z.read('assets.exit').decode());raw=z.read('assets.log').decode()
 r=ns['classify_native'](raw,rc)
 receipt=(json.dumps(r,indent=2)+'\n').encode()
 assert receipt==z.read('assets-classification.json') and r['status']=='confirmed_guarded_red' and rc==101
 assert len(r['rows'])==10 and sum(row[1]=='ok' for row in r['rows'])==5 and len(r['observations'])==5
 assert all(v['actual']==[[0,0,1],[0,0,1],[0,1,0],[0,1,0]] and v['reference']==[[0,0.70710677,0.70710677]]*4 for v in r['observations'])
 print(json.dumps({'outerBytes':len(b),'outerSha256':sha(b),'members':len(names),'digests':len(manifests),'crc':True,'identity':identity,'sourcePins':len(paths),'guardSha256':sha(g),'classifierReplaySha256':sha(receipt),'byteIdenticalReplay':True,'guardPure':pure,'actual':r,'toolchain':z.read('toolchain.txt').decode()},indent=2))
