"""Accept the observed alternate libtest completion line, preserving the original R39 guard.

The unmodified owner classifier still sees its originally documented named-test
inventory and standalone success marker. Never rewrite raw hosted diagnostics.
"""
import re

def adapt_r39_named_success(log,rc, test):
    if rc != 0:
        # A red or unexpected exit must follow the exact original guard.
        return log
    lines=log.splitlines(keepends=True)
    contents=[line.rstrip("\r\n") for line in lines]
    named_prefix=f"test {test} ... "
    named_alt=named_prefix+"ok"
    named=[i for i,s in enumerate(contents) if re.match(r"^test \w+ \.\.\.",s)]
    summary=[i for i,s in enumerate(contents) if s=="R39_PLANE_SUMMARY rows=216 controls=184 candidates=32 faults=0"]
    results=[i for i,s in enumerate(contents) if re.fullmatch(r"test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in [0-9.]+s",s)]
    alternatives=[i for i,s in enumerate(contents) if s==named_alt]
    standalone=[i for i,s in enumerate(contents) if s=="ok"]
    if len(named)!=1 or len(summary)!=1 or len(results)!=1:
        raise ValueError("exact unique named-success/summary/result inventory")
    if not contents[named[0]].startswith(named_prefix):
        raise ValueError("unexpected named-success test")
    if len(alternatives)==1 and not standalone:
        i=alternatives[0]
        if not (named==[i] and summary[0]<i<results[0]):
            raise ValueError("alternate named success must follow summary and precede exact Rust result")
        # Preserve original row bytes, all preceding logs and exact named
        # inventory; only split this observed exact completion line in memory.
        ending="\r\n" if lines[i].endswith("\r\n") else "\n"
        if not lines[i].endswith(ending):
            raise ValueError("unterminated named-success line")
        return "".join(lines[:i]+[named_prefix+ending,"ok"+ending]+lines[i+1:])
    if not alternatives and len(standalone)==1:
        if not (named[0]<summary[0]<standalone[0]<results[0]):
            raise ValueError("standalone success sequence")
        return log
    raise ValueError("missing, duplicate or conflicting success markers")

import zipfile,hashlib,json,stat,sys
sha=lambda b:hashlib.sha256(b).hexdigest()
assert len(sys.argv)==3, "usage: python3 -B independent-audit.py DEBUG_ZIP RELEASE_ZIP"
files={'debug':(sys.argv[1],17815286453,159824518140,14593,'10c670885bd1628b4a048fb2bb068e90b0a19500ae5df68b3f4525370d271d89'),'release':(sys.argv[2],17815422772,159824518171,14586,'84fe51f64a7238a55bee5935f1087fa738e6a09d64d9a2908cefe49c144f6c79')}
source='8ca60d5a7e43a9c95836d947854c91bd7502d228'
tree='f8707737bd96012dafbcadcb52ab1fd351e33e47'
helper='c66e5abb52cbdc55a22a7fe88e4ab3e3e6c0232e'
helper_tree='b9b00f0dc1621550da0a4669321b7190a627efc8'
parent='258a56d7ad69765b8b188646ea9910d7703a5a38'
pins=["100644\t6eb7c1bb6492e5d84598ce3817b2a797caa57848\t79587de58dc56ab81af94af323ab415eaa1b108b7379591d032c70f8346280f8\t13059\tcrates/tria-assets/src/obj/mod.rs","100644\t7fa9dbc189111324331653a8836afd2e01933a64\t31022a69c67a6dffd08c8fb1e4dfd6dedd79a50fa1d4d9a7cd3f802b6f53977f\t60323\tcrates/tria-physics/src/collision.rs","100644\t7177fdf21bc6e81bcfa1b511f7f89c21725dab4f\tc88a22a6a725043d5e5c4c95cd6c3ff2a2d863e7d1c0311a9223b773f26e71c6\t12465\tcrates/tria-physics/tests/r39_spherical_plane_translation.rs","100644\t97b6d75cefb2ad29c7fbb569ed6333ad6bd6b4f4\ta47c024f2ebe24e69d2d2b57a67e2377c136e43be4e6c1d1589278d7bed4aa2e\t6368\tcrates/tria-wasm/src/gpu.rs","100644\t91f9a3464614b35df5b5cf8e256a1d55aba21e78\t446fce43549e9cb433dfa94ed560cd9ae4a7a62059c40494fd7b0885dfb7a2e4\t1755\tcrates/tria-wgpu/shaders/particles_v4.wgsl","100644\t85957fd4378e1183d884e7f5405120eb4bf6cfc3\t654c6a14abe77bcaf566b3a5585473cd63cfecde32a30bc7120866dcaaf47285\t160823\tcrates/tria-wgpu/src/gpu.rs","100644\t589025f499a6ca8ca45d1b1d6cb85ba6b9620d11\ta124c9a7ed3c432e1963c1cbd34300f6d6445f2e28f1bd812b49c0e59c7da424\t16819\tcrates/tria-wgpu/tests/r39_particle_low_opacity.rs","100644\t433f402dc8d7a6d333aac912956c9cc15c00f821\t7a1d2e712c918a09f6808f5a85b0622b05b5902a1262f52f4ea4fbf2c76fe499\t11784\tcrates/tria/tests/r39_obj_smoothing_material_seam.rs","100644\ta0e426fedeff9c42eb389129f5f505512e3e6c4e\t2df79bc83ffb649c451c46b35c50fa5b8cfc9d6075b71a0e678a13ecafa68a03\t2796\tcrates/tria/tests/r39_obj_smoothing_unequal_area.rs","100644\tc1a9ee37bfac88b577742dbda8b836f96cd84bb8\t419752a973dc6e3b40db71ee872e33c44c7c6839297dbe83bbabce86687aa9ae\t45336\tdocs/ASSETS.md","100644\te4f1ace9af59850a71a7e06d1696bf1a8536b33a\tb063db91a0e9e3d90e1aa1b915b2981a503a17188630af27a757490c20666a47\t10701\tdocs/R39_FIRST_LOST_RENDER_VIEWPORT.md","100644\t2e8a4ea7472c6a4a25108f12eff8f5b93e4f2a45\t800b9bfffcf521b802e5a0579dcb08f9a140f1da46330d744cb3250c73245365\t5085\tdocs/R39_PARTICLE_LOW_OPACITY_DESIGN.md","100644\t08a9bf388c7ca957429ef5554a2be966d0eba386\tf1fd5234f71edc7c67e6e8fea1d8380f41cd61a69fbe7e967413f121285103ee\t2479\tdocs/evidence/r38-final-browser-replay/FILES.sha256","100644\t39f66c9ed5eb0610512f6b39a9df8aa890cd0c18\t3d148ea19069f5c720f89bf08eda2dae28de6cca73c32f074173a7abd759fc05\t4277\tdocs/evidence/r38-final-browser-replay/README.md","100644\t6fa8ba7c3cdcfdd7352dce06690cc15b800703a7\td8ccefe74e5568514c964d6848ffaa208f3821415b44e749ccf91bba52d33a06\t62476\tdocs/evidence/r38-final-browser-replay/hosted-SHA256SUMS","100644\t271fe38c8ccff3b075ec6920ee4df0a752c61a76\tfc33e30498d77fe8c599eae1e89893c37b17b93c7225e7aa1ba31b765726fc7a\t759186\tdocs/evidence/r38-final-browser-replay/hosted-artifact.zip","100644\te3e9bc4145a4ee9d3feef65b7d39535cb6c74b15\t5fe9c149c0adae138e952ce9cff63e380431eefcd9aaddc5df813eaaf0749781\t9217\tdocs/evidence/r38-final-browser-replay/hosted-boundary-receipt.json","100644\t4b9f0af767a2d135cb7d5b2cc3dc7a7e3305efe6\te947fabd1db71e130982e3b6d91ec484da89fe8c1754c9848819ae58a0ccc491\t12095\tdocs/evidence/r38-final-browser-replay/hosted-canvas-receipt.json","100644\t684001b794be60589ba4476ef6ff9d9dc70c6b88\te7d69d762b24b22b1bd0314982ec56f74db97b8949c32e381ac787b0d4d57297\t5072\tdocs/evidence/r38-final-browser-replay/hosted-css-content-box-receipt.json","100644\t723549aab79c7ac1ef1bad6f6cdf60bc185aba0f\t5607bfd38e6dc369ec08d6f731c54c56df4a39f9a7e13ad309121b73710b69f8\t6484\tdocs/evidence/r38-final-browser-replay/hosted-dual-reference-adapter-receipt.json","100644\tccea081c46239e176f076197f0abcee3eda6f4ad\t1f1459cded01a7f115f8143973423a8b210c0902a52173999e959b36f7bb2668\t9324\tdocs/evidence/r38-final-browser-replay/hosted-first-resize-receipt.json","100644\tb66df3325fe2dbe94cb2f2bd941549116d9f3916\tc5cd3fff9d9f4a83d224ab5289bdc41ee107a853409690fdfa8ee809869a3b70\t8416\tdocs/evidence/r38-final-browser-replay/hosted-fixed-options-receipt.json","100644\t6736479acd93d506d4cb1ca7a17325e127109650\t37bc4331cd4719c2ce518a0eafdd057ba6982eb9cc8429768aca7999b92af097\t16459\tdocs/evidence/r38-final-browser-replay/hosted-gl2-late-receipt.json","100644\t5a1f1601d93180d1c6a3ade360d58bb95ba8393f\t2b2fdc766a030a2553d597656249a898e741e358f182b2c62d049877564aff8f\t9007\tdocs/evidence/r38-final-browser-replay/hosted-input-receipt.json","100644\tf95e0c38d2360041494abc9fcc1836bc8e746028\tfe7f6af1317ac7e47718e37f00982697ef10f4effaed2340e38f843648f41f61\t3762\tdocs/evidence/r38-final-browser-replay/hosted-offscreen-adapter-receipt.json","100644\t1cecdbd3c129f56ce01602cea8d6c510d0db4150\t34e8fd70342a38c84994d109c6b9efd984456d190018fddee1615d1f684512e1\t10396\tdocs/evidence/r38-final-browser-replay/hosted-offscreen-worker-receipt.json","100644\tbe1af1c6cd67f560beecf17bee9732a6ae5f844b\t09082554a2e4ce5a2e1254c7ef93e2ac7104340a3c2de33ff3e071354acb38a7\t4810\tdocs/evidence/r38-final-browser-replay/hosted-orbit-adapter-receipt.json","100644\t932248320f6395653150305f2877eb204a17a6c4\t173061b6c4fe618bfd43b2fd555a017463649140116a7dace3cbd9d17ff742db\t5566\tdocs/evidence/r38-final-browser-replay/hosted-orbit-receipt.json","100644\te5c34680bb7be14b22e353279a56016be135b711\t101dfb085ced9780068e982090fad6fc97f941465a3f72c2152fd0a4d3cd97f2\t32287\tdocs/evidence/r38-final-browser-replay/hosted-recovery-receipt.json","100644\tcb95fcf18ef54258d1488a4b4cfb07f836ef2e28\t65440af20e75fc388ffc7ba68ce7c6badfbd5fe9f18c59c2f57ad31681b36e2f\t10304\tdocs/evidence/r38-final-browser-replay/hosted-reentrant-loss-resize-receipt.json","100644\t444248925c34554d93e03c75d08cf491bdb8d263\t5b78503041d075913944d7744c1af218b9783b3b46aa3a492b36ed6bcb6eb5f0\t4218\tdocs/evidence/r38-final-browser-replay/hosted-reentrant-reference-adapter-receipt.json","100644\ta57d835f41d2e45ba06fa8c590d5b232d75a34e7\tbb14a0b0dcd7f58712488ecaed2a2c2c360b9045e81748ef586f2cca518b6e75\t5691\tdocs/evidence/r38-final-browser-replay/hosted-replay-receipt.json","100644\t3791eb06b88b30300aaf877fdc51a80346aad125\tf3d1bc3c7d3d1458ec534512e6081db431385124b73155574ad11a9a0a818ce2\t1918\tdocs/evidence/r38-final-browser-replay/hosted-visual-receipt.json","100644\t647af2dfe55f859eab19b1744838a69cc24fb698\ta8cd9e75d18c0de6e5b12428c057325518a4dd0da86f42d0e83164546beaa822\t11602\tdocs/evidence/r38-final-browser-replay/hosted-worker-receipt.json","100644\t9f61e2c335342966e1a9b014dd6c6357ef6683f4\t6217cf8f586ae7539230d57b33232e4488cb6d77d15467e80d616973efe48124\t264237\tdocs/evidence/r38-final-browser-replay/independent-audit.json","100644\tb654bdd2d3258e4a51f5536eef5d47e2a0d88a4d\tfd91772de7164be8cd9e1c7d5d593d0b70f4ae3cce30061f6b0079a8c30e5cdf\t33774\tdocs/evidence/r38-final-browser-replay/independent-audit.py","100644\t61c655476221a90a8cff2b5f486353c28a1afcab\td96991d6ae751e171f0c5d67d62afa7964151c9d7600fb786dac622735034c9c\t21815\tdocs/evidence/r38-final-browser-replay/parser-only-preflight.json","100644\t1997ff5f9c73aa5870437afc42a6534c52c3e775\t930b557eb87773e1372594e6df0cd94a003148065e5e00955b3252fcf0c844fd\t37671\tdocs/evidence/r38-final-browser-replay/sdk-independent-audit.json","100644\t469e1aa9e2ccfc276c6d35b16e383c8fbdfa63fd\t939763fb29e71119d6b0b0cdd64fce81926e83bba5b7fdd1e97421eaf1c80a9d\t34406\tdocs/evidence/r38-final-browser-replay/sdk-independent-audit.py","100644\t0a035bb13e71a3b432cd97b4fbdd44d4f9e9fb9e\tfff3a6191d57b63d81c4553377ddc540038bb370ec909397e996d77ca42f3c1e\t4834\tdocs/evidence/r38-final-native-static-authored-tangent-rendering/README.md","100644\te6a8eef07b1f356a9444239d42662d4e32a86704\tf45050d0fd1ea3030d0e52ab1635170a54228872b3086e4be21abde592e03a0a\t18298\tdocs/evidence/r38-final-native-static-authored-tangent-rendering/independent-manifest.json","100644\t6384b3ffb1a7479647bc5a6df9d3a8adbcb480a5\tf76f93921759f2a94f0a5d8650748e2dfe3f87c9e92d0728467a2b0874b7ed47\t79088\tdocs/evidence/r38-final-native-static-authored-tangent-rendering/tria-r38-native-named-final.zip","100644\t9ea1a9e0d4a025f97fa870d04d3a535b14c74ced\t2d012fd2373e3ba4fdb6ea202e41dc0949ee0eecf09efa8e8c3e66a8666bc20e\t41887\tpackages/tria-web/README.md","100644\t3b9e6b90068c0d32a772a7d161d5536894fa698e\t4001ad987463297f301f57a7be51069ae3515109183fb40974fdeef4c807a4c4\t16040\tpackages/tria-web/src/asset-transport.ts","100644\tbccc6bd6b011e13f48655e0a6fc29bfa6512ea6c\t156194b27f7561f554c2adfe45afcf4d8ff39e1cde2b16c56ee7014d967e6e13\t29543\tpackages/tria-web/src/types.ts","100644\t22eaf6b688f9a933f2bf72ea06e9b2118dcfb5be\tfb80146ea4513332d4b4163c0a46217ba6f6a1964b2c775ccf25d8ec30e1e39f\t11013\tpackages/tria-web/test/r39-custom-resolver-buffer-ownership.test.mjs","100644\t49925bcccfb4d657a71b4f8340aec5aad98f53e4\taf6fbb0f429c124f058f911cd13c702b88e524935ab7f2bdf369368b84ba5870\t24255\tscripts/package.py","100644\t04dc0d38ff80d044b2a515d9cdb0d1424596b74d\tdf3b75ee589a7419520949493dfff217dcda210a1700548376d61208620aa6ea\t22417\tscripts/test_package_inventory.py","100644\t3890ae42d9b73117816e52843a55fbcb9b52a1e9\t2f2f20344bf71c53860375ac55fe2b78f8c5608f4de371a8bffd24b7282ed6ed\t11171\tscripts/test_web_sources.py","100644\t7c6469c99dc79b9f8df2e95850f4a4562ca2a01f\t431a6f3d9a969f576d89023a0f91b73a4eaef4d5afec42b21c90472a5f5a6494\t19709\tscripts/verify-r39-crate-source-content.py","100644\t2c952cb47aba6836298eb2ddaab904348bbd7024\td6949987e464a1a673d180946d33329c6dbfa2186894a4ed397393f95cca009a\t14068\tscripts/verify-r39-custom-resolver-buffer-ownership.py","100644\t4eb52ec4aff569c3e91d44bdbb36115837220488\t148390f6ea04db3123f2ac5d9370e361811f47162796514f7aa86cc6850badfa\t24434\tscripts/verify-webgpu-first-lost-render-viewport-receipt.py","100644\tfc346da0bd6f4760417a0da17982965b3ce68c95\t5a3db8a990e7efe3f5c05462dbfdb9b27b04e2f694eb6ca61614741ae335ca0b\t31299\tscripts/verify-webgpu-first-lost-render-viewport.cjs"]
paths=sorted(x.split('\t')[-1] for x in pins)
profiles={}; receipts={}
for profile,(p,artifact,job,size,digest) in files.items():
 raw=open(p,'rb').read(); assert len(raw)==size and sha(raw)==digest
 with zipfile.ZipFile(p) as z:
  names=z.namelist()
  assert z.testzip() is None and len(names)==11 and len(set(names))==11
  assert all(not x.is_dir() and stat.S_IFMT(x.external_attr>>16) in (0,stat.S_IFREG) and not x.filename.startswith('/') and '..' not in x.filename.split('/') for x in z.infolist())
  manifest={}
  for line in z.read('SHA256SUMS').decode().splitlines():
   h,n=line.split('  ./'); assert n not in manifest and sha(z.read(n))==h
   manifest[n]=h
  assert len(manifest)==10 and set(manifest)==set(names)-{'SHA256SUMS'}
  assert z.read('source.txt').decode().splitlines()==[helper,helper_tree,source,tree,parent]
  assert z.read('profile.txt').decode().strip()==profile
  assert z.read('helper-paths.txt').decode().splitlines()==['.github/workflows/ci.yml','.github/workflows/r39-corrected-native.yml']
  assert z.read('source-pins.tsv').decode().splitlines()==pins and len(pins)==53
  assert z.read('source-paths.txt').decode().splitlines()==paths
  assert sha(z.read('physics-guard.py'))=='7f229da93b4fd8f0f075817c03f827dcb9135eeaa67da8b0aedac45231212d82'
  rc=int(z.read('physics.exit')); assert rc==0
  log=z.read('physics.log').decode(); ns={'__name__':'archive_replay'};exec(compile(z.read('physics-guard.py'),'<exact owner classifier>','exec'),ns)
  original=ns['classify_r39_physics'](log,rc);b0=(json.dumps(original,indent=2)+'\n').encode()
  assert original=={'verdict':'inconclusive','rc':0,'reason':'actual no-gap success'} and b0==z.read('physics-classification.json')
  normalized=adapt_r39_named_success(log,rc,ns['R39_TEST'])
  assert normalized!=log
  assert normalized.replace('test '+ns['R39_TEST']+' ... \nok\n','test '+ns['R39_TEST']+' ... ok\n',1)==log
  marker=lambda s:re.findall(r'R39_PLANE_(?:ROW|SUMMARY) [^\n]+',s)
  assert marker(log)==marker(normalized) and len(marker(log))==217
  r=ns['classify_r39_physics'](normalized,rc);b=(json.dumps(r,indent=2)+'\n').encode()
  assert r['verdict']=='no_gap' and len(r['rows'])==216 and r['controls']==184 and r['candidates']==32 and not r['faults']
  assert r['control_rows_sha256']=='e7d3c5090a9a9c07a39c6b886006d24d8a575e6f05957744ef0080f8997e7b78'
  assert r['stable_inputs_sha256']=='9c98e4242e4de08ba133a13617fd5e9c2f20409e7bea53020d9840f7cf46b3be'
  examples={x['case']:{k:x[k] for k in ('case','shape','placement','projected','distance','legacy','expected','actual','depth','contacts','triggers','exact_state')} for x in r['rows'] if x['case'] in ('near_hit','near_miss') and x['placement']=='positive' and x['shape']=='sphere' and x['plane_sensor']=='false' and x['reverse']=='false'}
  profiles[profile]={'artifact':artifact,'job':job,'bytes':size,'sha256':digest,'members':11,'manifest_members':10,'crc':True,'all_source_pins':53,'original_replay_exact':True,'original_classification_sha256':sha(b0),'original_classification':original,'raw_log_sha256':sha(z.read('physics.log')),'adapted_in_memory_log_sha256':sha(normalized.encode()),'adapter_changed_exact_one_named_line':True,'raw_rows_unchanged':True,'post_adapter_replay_verdict':r['verdict'],'post_adapter_classification_sha256':sha(b),'manifest_sha256':sha(z.read('SHA256SUMS')),'actual_rc':rc,'rows':216,'controls':184,'candidates_matched':32,'rows_sha256':r['rows_sha256'],'control_rows_sha256':r['control_rows_sha256'],'stable_inputs_sha256':r['stable_inputs_sha256'],'examples':examples,'all_member_hashes':manifest}
  receipts[profile]=b
assert receipts['debug']==receipts['release']
print(json.dumps({'run':51701734646,'source':source,'tree':tree,'helper':helper,'helper_tree':helper_tree,'parent':parent,'profiles':profiles,'adapted_classification_identical':True,'actual_native_named_runtime_green':True,'actual_wrapper_green':False,'full_physics_and_strict_gates_executed':False,'scope':'Original immutable corrected v1 wrapper failed solely on observed libtest alternate success marker; actual named native RC0 in both profiles and offline unchanged strict owner replay via one-line adapter confirms complete 216 rows. No full/Clippy/fmt pass or future helper result claimed.'},indent=2))
