#!/usr/bin/env python3
"""R80 V3 exact full workspace recovery guard: admitted R79 and failed strict V1/V2 preserved."""
import argparse,collections,difflib,hashlib,json,pathlib,re,subprocess
H=lambda b:hashlib.sha256(b).hexdigest()
BASE='aee7c37ea6ec578dee799097fe0ab5b569d3ded1';BASE_TREE='d8b9a8181076afda566c9b29bdca7289424b5d82'
TEST='945b3df848d97765d74be01420bf1ff7710e8a65';TEST_TREE='97136e91257989af5ece48be139bc3da79e54884'
PRE_FORMAT='bde819bc5e7f62cba13189f6cc0b0e7b6e95d9d6';PRE_FORMAT_TREE='2a5f9b3b77d925d8238afae3d64aa02055bf6455';NORMALIZED='3655496ad184d278b2dc80e9c1e6fb333362ca32';NORMALIZED_TREE='db72a6df632e4ffb3c33490a935333c59c2b65f8';FORMAT_ORIGINAL_SHA='b34ca8c11f0f12ac3055b4bce8d00b0f1125ab0ad0edbcfa453d9796c2490211';FORMAT_ROWS_SHA='b8e3fe8fc417d57cd13fcc9ad6a0f9c703759476e6526036a10e9a1207079172';PRE_NATIVE_SHA='7c9c75f0e3b50b848508f85f35fab88bcfb8eea1cdd7e3b491ff5502c8df171d';CURRENT_NATIVE_SHA='50320b02a3e2bb6b51997bc61b503ee35aa969bf15cf07866d2b4914f95fb975'
REPAIRED='496c803689d9501f67020cc205e3950cb653caec';REPAIRED_TREE='6314a12a0bec46e4a551a12251523f41a5a59739';REPAIRED_NATIVE_SHA='a50a06191445798f2d29c8a473a7b315b4193bc1b26b6ef77cc624b0f7b34fce'
REPAIR_FILES_RAW='{"crates/tria-render/tests/r80_depth_offset_desired.rs":{"new_blob":"2f7518de7da8d82b78cd297e44c353620c0fb908","new_sha256":"b5026bf7430fd8738ea6828e110e5a1066a72a4ae1fe0b59093e559216a6fe61","old_blob":"ab0dfdc376206c7dd871d452cdb4aaef979507fc","old_sha256":"a5fc6ab53c606b343b9ce7f13ddabced338e189e5eaf148b20d6b4e138da279a"},"scripts/r80-studio-local-translation/verify-translation.py":{"new_blob":"b783234f0caf27ae207a0b1615bc81f6c3541f42","new_sha256":"a1b01a78517c1cfce6972cf4c6102946bfd725396b7b62a29695a723a7b2ec31","old_blob":"90af8871cec0904ce77b91c4382ce4b223128a69","old_sha256":"67b6407537556bbe7e9a8a66bb087b890278605ad5c8062a6baee76f6314dfc2"}}'
REPAIR_FILES=json.loads(REPAIR_FILES_RAW) if not REPAIR_FILES_RAW.startswith('__R80_') else {}
REPAIRED_V3='7ce4c3bf4e1c1e64fd8261885da424d79980ddb9';REPAIRED_V3_TREE='ffbd9be25838434bc8c2e2af69a0c83daaaf3a88';REPAIRED_V3_NATIVE_SHA='6935f75cbf3fe91acfb8182a78858387cbc756117f65751faa987a1c67499e9d'
V3_REPAIR_FILES_RAW='{"crates/tria-geometry/tests/r80_sampled_tube_transport.rs":{"new_blob":"70bbf915e21e6da1c2d92e41d87f44a6cf5cdf8d","new_sha256":"9bd97f9e83f2859476853aa89aa03b0a1fd87d10243eb9bc28966efb8da37789","old_blob":"f2e47f1da5a2ced9ba86682177d2b913009360d6","old_sha256":"a7e4c90280383bb2dfa952180608f2bb1510a1b6590d780f56f7d1664a833ff4"},"crates/tria-wasm/src/textures/r80_texture_region_controls.rs":{"new_blob":"4cdd96df26f3a0ad4e6aec3259cb552a8bf7ab37","new_sha256":"56da7c141465c088b09c2ccba721f10ce09cbeb4a607e4423c9cd9bfe849cdf9","old_blob":"782e68d249a9c15c8a85de2ea2bb6d06a5d993e1","old_sha256":"6e7314f909602c1bff9c48fec90d1a73aa9eda45be308a306e7b5af79820338e"}}'
V3_REPAIR_FILES=json.loads(V3_REPAIR_FILES_RAW) if not V3_REPAIR_FILES_RAW.startswith('__R80_') else {}
PRIOR_NATIVE_TREE_SHA='f7966046f0a92c1aab052f498134c6cb583f9650c00cf7f5221f6571be2d3414'
TEST_NATIVE_TREE_SHA='e4a59b6fcec1a9860f68e993e73a1f3f4a02a410710023053a5bc191f3f3e717'
NATIVE_ROOTS=['Cargo.toml', 'Cargo.lock', 'crates/tria', 'crates/tria-animation', 'crates/tria-assets', 'crates/tria-audio', 'crates/tria-camera', 'crates/tria-extras', 'crates/tria-geometry', 'crates/tria-lod', 'crates/tria-math', 'crates/tria-particles', 'crates/tria-physics', 'crates/tria-render', 'crates/tria-scene', 'crates/tria-shader', 'crates/tria-shadows', 'crates/tria-splats', 'crates/tria-text']
PRIOR={'artifact': 17968601807, 'run': 52089286661, 'job': 161063989355, 'bytes': 102500, 'sha256': '20928a1979a9c610ccc74990b41612a0857f997f5289de40204eacc379a65bd7', 'actual_product': '16eb9441e4401d88591f4a0a0eb8a0070370450f', 'actual_tree': '9efa6ba34b86a4c842bd637de804ff666c209a94', 'actual_helper': 'b662a046081a005670496c9f8ab543d0f7c79d18', 'actual_helper_tree': '25c6c5f43e1cf6f19ff19385c0c0c2b916c68bfa', 'debug_sha256': '0c130083dbbb7dc92800c179081489eeaf18b859df98f961a7a477d07fc3e380', 'release_sha256': 'ba5411c111fa725f1019c25a2a4d0e31052143f91224381fd96940788bba7c18', 'receipt_sha256': '31a8c3a8e2d195eb70d581a5eaf759f1116421d4351c4eb617da40a1d1988e64', 'manifest_sha256': '912a5f5f3829d9020ffc1850b5f84558294b5904db40d7563d9ce0f0371ceac9', 'lineage_sha256': '34bbe326a86265e22bf26c888e3d8997e634269c7dda295a5d2fd3fae696816f', 'independent_actual_receipt_sha256': '4d271b42428d95e35259862ed277803e44577af3d44bc62079affc8049ef646c'}
FAILED_V1={'run': 52106817825, 'job': 161120408111, 'artifact': 17974938278, 'archive_bytes': 103272, 'archive_sha256': '6ddd955031f50d629a34b81a23b23b7f49c9d198075f0297d53767936ef3fbf5', 'decoded_log_sha256': '97d7086952e7d09c5a396c65ef1e31306527fd572b2eb6b8a73d04dd1cb9ce11', 'actual_helper': '859e2b2ac799da2b59f128d0f4a7f8fcfe9823d9', 'actual_helper_tree': '93e6f0f160de81465b21cdceda01d0f4af5aca1b', 'independent_receipt_sha256': '7a4361b5073dd58af7fd0cfbd12dded823e2912b054058a484f45d265383c128', 'manifest_sha256': 'f61bb895836225afd467125b362ec9c6cc008e1709d72def655951d26ae89ada', 'receipt_sha256': 'b6a182771ee281180ff63541354f06f02b1238027198080c5a8ad82b591e79a9', 'lineage_sha256': '9b649c54706ade9c78b42597abdd5de15a0c68937902fd91f453d7b873309792', 'clippy_sha256': 'b9c8a316a8d44d0e70568aebb56720bbde56863b917953a6b8c228ba8b1dad85', 'debug_sha256': '87bc9ec3180445fb22a6d6f720a63812d423a5ab93ac955c5f4e977491fb29cd', 'release_sha256': '1531752f5efe30a1137cd9486c503a87d650c1b7ecf17fce5eeac16321753021', 'canonical': 'e278b35d9febc7afaf6d5dfa5d99f6c657a2aa5c3b9efa5240682cfb809580a8'}
FAILED_V2={'run': 52109116109, 'job': 161127722949, 'artifact': 17976552586, 'archive_bytes': 104153, 'archive_sha256': '55b8254d73e8182d423f8d7ea43664514bee16ed16490cea50f21c36a58adf1f', 'decoded_log_sha256': '2f46a13faf364ebd608e57364b2f93d79b9e41bf4bc65928bdf9effec2a6e884', 'actual_helper': 'eb4500d0f1b84c1bcdad2d1f1c21e7d8bdecbec9', 'actual_helper_tree': 'cfcce2abf428ca534ac4e462c3298fccbb28a5b1', 'independent_receipt_sha256': '4e4e9bf4a63b253ca290db02e4243573400f0b802141dee8e7552355ded2c117', 'manifest_sha256': 'faac47afe09ee0fbb188aca94d33fb277bea7f9d7d1c311723e7311bfd85f9d7', 'receipt_sha256': '9f262826356691a65778ef90ce6b159de6ef60c783505dd451e2f62909174cb4', 'lineage_sha256': '83bc634c19247289b50bc3fa5c0ba46437602d30b5fb3114ce360c05198a0c2c', 'clippy_sha256': '70b74f0b6e59001665cae58151ee6ea2cf3ea17b65d10c9d6d9f4ad0464e6cd9', 'debug_sha256': 'f8bfc79330bccf63d3fe0665ab043fbaba7d8b7ed991543367594d2d43629e7f', 'release_sha256': '3f7968a7a8f16b8282db9238e0cf2478ed71e49aaaabab9954d6b23352705a4a', 'canonical': 'e278b35d9febc7afaf6d5dfa5d99f6c657a2aa5c3b9efa5240682cfb809580a8'}
PRIOR_CANONICAL='23b9b4cd57e7c9bd6b6da7aa1ff31d06ab6bbf9c0e9ca7eccbc3258ae72abca8'
NEW_GROUPS={
 ('tria-geometry', 'tests/r80_sampled_tube_transport.rs'):{'r80_desired_axis90_frame','r80_desired_mirror90_frame','r80_desired_near180_frame','r80_desired_near180_wide_dot_rounds','r80_desired_near90_acute_frame','r80_desired_near90_obtuse_frame','r80_prior_exact_antipodal_sample','r80_prior_fine_circle_frame','r80_prior_ordinary_spatial_frame','r80_prior_straight_frame','r80_prior_typed_denials'},
 ('tria', 'tests/r80_pcd_lzf.rs'):{'r80_pcd_lzf_desired_cap','r80_pcd_lzf_desired_literal_f','r80_pcd_lzf_desired_literal_u','r80_pcd_lzf_desired_overlap','r80_pcd_lzf_desired_window','r80_pcd_lzf_legacy_controls','r80_pcd_lzf_legacy_malformed'},
 ('tria-render', 'tests/r80_depth_offset_legacy.rs'):{'r80_legacy_ordinary_coplanar_depth_and_geometry'},
 ('tria-render', 'tests/r80_depth_offset_desired.rs'):{'r80_desired_polygon_depth_offsets_and_atomic_admission'},
 ('tria-render', 'tests/r80_depth_offset_api.rs'):set(),
}
SUPPORT_FILES={'crates/tria-render/tests/r80_depth_offset_support/mod.rs'}|{'crates/tria/fixtures/r80-pcd-lzf/'+name+'.pcd' for name in ('cap','literal-f','literal-u','overlap','window')}
PRODUCT_ADDED={'crates/tria-render/src/depth_offset.rs'}
COUNT_OLD=(1643,0,13,352)
# Expected, not actual, until the complete new profile logs pass.
COUNT_NEW=(1663,0,13,357)
PACKAGES_OLD={'tria': [363, 0, 1, 68], 'tria-animation': [50, 0, 0, 17], 'tria-assets': [215, 0, 0, 30], 'tria-audio': [4, 0, 0, 2], 'tria-camera': [42, 0, 0, 9], 'tria-extras': [9, 0, 0, 2], 'tria-geometry': [218, 0, 0, 40], 'tria-lod': [4, 0, 0, 2], 'tria-math': [21, 0, 0, 3], 'tria-particles': [5, 0, 0, 2], 'tria-physics': [301, 0, 5, 64], 'tria-render': [343, 0, 7, 95], 'tria-scene': [32, 0, 0, 7], 'tria-shader': [7, 0, 0, 2], 'tria-shadows': [3, 0, 0, 2], 'tria-splats': [23, 0, 0, 5], 'tria-text': [3, 0, 0, 2]}
PACKAGES={'tria': [370, 0, 1, 69], 'tria-animation': [50, 0, 0, 17], 'tria-assets': [215, 0, 0, 30], 'tria-audio': [4, 0, 0, 2], 'tria-camera': [42, 0, 0, 9], 'tria-extras': [9, 0, 0, 2], 'tria-geometry': [229, 0, 0, 41], 'tria-lod': [4, 0, 0, 2], 'tria-math': [21, 0, 0, 3], 'tria-particles': [5, 0, 0, 2], 'tria-physics': [301, 0, 5, 64], 'tria-render': [345, 0, 7, 98], 'tria-scene': [32, 0, 0, 7], 'tria-shader': [7, 0, 0, 2], 'tria-shadows': [3, 0, 0, 2], 'tria-splats': [23, 0, 0, 5], 'tria-text': [3, 0, 0, 2]}
HEADER=re.compile(r'^\s*(?:Running (?P<src>.+?) \((?P<exe>[^\n]+)\)|Doc-tests (?P<doc>\S+))\s*$',re.M)
RESULT=re.compile(r'^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out;[^\n]*$',re.M)
def canonical(groups):
 return H('\n'.join(sorted(json.dumps(g,sort_keys=True,separators=(',',':')) for g in groups)).encode())
def parse(raw):
 s=raw.decode();heads=list(HEADER.finditer(s));ends=list(RESULT.finditer(s))
 assert heads and len(heads)+1==len(ends)==len(re.findall(r'(?m)^test result:',s)), 'exact known rustdoc split only'
 groups=[]
 for i,h in enumerate(heads):
  block=s[h.end():heads[i+1].start() if i+1<len(heads) else len(s)]
  sums=list(RESULT.finditer(block));split=h['doc']=='tria_render';assert len(sums)==(2 if split else 1)
  if h['doc']:
   pkg=h['doc'].replace('_','-');src='Doc-tests '+h['doc']
  else:
   exe=h['exe'].replace('\\','/');m=re.search(r'/build/(tria(?:-[a-z]+)?)/[^/]+/out/',exe);assert m is not None,h.groupdict()
   pkg=m[1];src=h['src'].replace('\\','/')
  if split:assert [tuple(map(int,m.groups()[1:])) for m in sums]==[(12,0,0,0,0),(1,0,0,0,0)]
  begin=0
  for sub,m in enumerate(sums):
   passed,failed,ignored,measured,filtered=map(int,m.groups()[1:]);assert m[1]=='ok' and failed==measured==filtered==0
   seg=block[begin:m.start()];begin=m.end()
   names=re.findall(r'(?m)^test (.+?) \.\.\. (ok|ignored|FAILED)(?:[^\n]*)$',seg)
   assert len(names)==len(set(names))==passed+ignored,(pkg,src,passed,ignored)
   assert sum(status=='ok' for _,status in names)==passed and sum(status=='ignored' for _,status in names)==ignored
   assert re.findall(r'(?m)^running (\d+) tests?\s*$',seg)==[str(passed+ignored)],(pkg,src,sub)
   groups.append({'package':pkg,'source':src,'subgroup':sub,'passed':passed,'failed':failed,'ignored':ignored,'measured':measured,'filtered':filtered,'named':[list(x) for x in sorted(names)]})
 assert len({(g['package'],g['source'],g['subgroup']) for g in groups})==len(groups),'duplicate package/target'
 return groups
def totals(groups):
 return (sum(g['passed'] for g in groups),sum(g['failed'] for g in groups),sum(g['ignored'] for g in groups),len(groups))
def packages(groups):
 p=collections.defaultdict(lambda:[0,0,0,0])
 for g in groups:
  v=p[g['package']]
  v[0]+=g['passed'];v[1]+=g['failed'];v[2]+=g['ignored'];v[3]+=1
 return dict(sorted(p.items()))
def git(repo,*args):
 return subprocess.check_output(['git','-C',str(repo),*args])
def parents(repo,commit):
 return git(repo,'show','-s','--format=%P',commit).decode().split()
def bind_v2(repo,product):
 assert all(re.fullmatch('[0-9a-f]{40}',x or '') for x in (PRE_FORMAT,PRE_FORMAT_TREE,NORMALIZED,NORMALIZED_TREE,REPAIRED,REPAIRED_TREE)), 'unbound R80 helper cannot verify runtime'
 assert all(re.fullmatch('[0-9a-f]{64}',x or '') for x in (FORMAT_ORIGINAL_SHA,FORMAT_ROWS_SHA,PRE_NATIVE_SHA,CURRENT_NATIVE_SHA,REPAIRED_NATIVE_SHA))
 assert product==REPAIRED and git(repo,'rev-parse',BASE+'^{tree}',TEST+'^{tree}',PRE_FORMAT+'^{tree}',NORMALIZED+'^{tree}',product+'^{tree}').decode().splitlines()==[BASE_TREE,TEST_TREE,PRE_FORMAT_TREE,NORMALIZED_TREE,REPAIRED_TREE]
 assert parents(repo,TEST)==[BASE] and parents(repo,PRE_FORMAT)==[TEST] and parents(repo,NORMALIZED)==[PRE_FORMAT] and parents(repo,product)==[NORMALIZED]
 assert parents(repo,BASE)==['8fd6b8092151333c07eede2b0e9185e54edaaa2d','d356a2dccc2e3958cf548f953f3e53f3b37dd589']
 chain=[]
 for c,t,n,sha in [(BASE,BASE_TREE,593,PRIOR_NATIVE_TREE_SHA),(TEST,TEST_TREE,604,TEST_NATIVE_TREE_SHA),(PRE_FORMAT,PRE_FORMAT_TREE,605,PRE_NATIVE_SHA),(NORMALIZED,NORMALIZED_TREE,605,CURRENT_NATIVE_SHA),(product,REPAIRED_TREE,605,REPAIRED_NATIVE_SHA)]:
  b=git(repo,'ls-tree','-r',c,'--',*NATIVE_ROOTS);assert len(b.splitlines())==n and H(b)==sha
  chain.append(dict(commit=c,tree=t,native_inventory_entries=n,native_inventory_sha256=sha))
 additions={f'crates/{pkg}/{test}' for pkg,test in NEW_GROUPS}|SUPPORT_FILES
 assert len(additions)==11 and set(git(repo,'diff','--name-only','--diff-filter=A',BASE,TEST,'--',*NATIVE_ROOTS).decode().splitlines())==additions
 assert not git(repo,'diff','--name-only','--diff-filter=DMR',BASE,TEST,'--',*NATIVE_ROOTS)
 assert set(git(repo,'diff','--name-only','--diff-filter=A',TEST,PRE_FORMAT,'--',*NATIVE_ROOTS).decode().splitlines())==PRODUCT_ADDED
 assert set(git(repo,'diff','--name-only','--diff-filter=A',BASE,product,'--',*NATIVE_ROOTS).decode().splitlines())==additions|PRODUCT_ADDED
 assert not git(repo,'diff','--name-only','--diff-filter=ADR',PRE_FORMAT,product,'--',*NATIVE_ROOTS)
 assert len(REPAIR_FILES)==2
 delta=git(repo,'diff','--name-status',NORMALIZED,product).decode().splitlines()
 assert set(delta)=={'M\t'+n for n in REPAIR_FILES} and len(delta)==2
 for n,m in REPAIR_FILES.items():
  assert H(git(repo,'show',NORMALIZED+':'+n))==m['old_sha256'] and H(git(repo,'show',product+':'+n))==m['new_sha256']
  assert git(repo,'rev-parse',NORMALIZED+':'+n,product+':'+n).decode().splitlines()==[m['old_blob'],m['new_blob']]
 assert git(repo,'diff','--check',NORMALIZED,product)==b''
 if subprocess.run(['git','-C',str(repo),'cat-file','-e',PRIOR['actual_product']+'^{commit}'],capture_output=True).returncode==0:
  assert git(repo,'ls-tree','-r',PRIOR['actual_product'],'--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',BASE,'--',*NATIVE_ROOTS)
 return {'product':product,'product_tree':REPAIRED_TREE,'failed_v1_product':NORMALIZED,'failed_v1_tree':NORMALIZED_TREE,'repair_files':REPAIR_FILES,'preformat_product':PRE_FORMAT,'preformat_tree':PRE_FORMAT_TREE,'actual_formatter_original_sha256':FORMAT_ORIGINAL_SHA,'actual_formatter_rows_sha256':FORMAT_ROWS_SHA,'test_only':TEST,'test_only_tree':TEST_TREE,'accepted_prior':BASE,'accepted_prior_tree':BASE_TREE,'source_chain':chain,'prior_native_inventory_entries':593,'prior_native_inventory_sha256':PRIOR_NATIVE_TREE_SHA,'test_native_inventory_entries':604,'test_native_inventory_sha256':TEST_NATIVE_TREE_SHA,'current_native_inventory_entries':605,'current_native_inventory_sha256':REPAIRED_NATIVE_SHA}
def bind(repo,product):
 previous=bind_v2(repo,REPAIRED)
 assert all(re.fullmatch('[0-9a-f]{40}',x) for x in (REPAIRED_V3,REPAIRED_V3_TREE))
 assert re.fullmatch('[0-9a-f]{64}',REPAIRED_V3_NATIVE_SHA)
 assert product==REPAIRED_V3 and git(repo,'rev-parse',product+'^{tree}').decode().strip()==REPAIRED_V3_TREE and parents(repo,product)==[REPAIRED]
 assert len(V3_REPAIR_FILES)==2
 delta=git(repo,'diff','--name-status',REPAIRED,product).decode().splitlines()
 assert set(delta)=={'M\t'+n for n in V3_REPAIR_FILES} and len(delta)==2
 for n,m in V3_REPAIR_FILES.items():
  assert H(git(repo,'show',REPAIRED+':'+n))==m['old_sha256'] and H(git(repo,'show',product+':'+n))==m['new_sha256']
  assert git(repo,'rev-parse',REPAIRED+':'+n,product+':'+n).decode().splitlines()==[m['old_blob'],m['new_blob']]
 assert git(repo,'diff','--check',REPAIRED,product)==b''
 b=git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 assert len(b.splitlines())==605 and H(b)==REPAIRED_V3_NATIVE_SHA
 assert git(repo,'diff','--name-only',REPAIRED,product,'--',*NATIVE_ROOTS).decode().splitlines()==['crates/tria-geometry/tests/r80_sampled_tube_transport.rs']
 return dict(previous,product=product,product_tree=REPAIRED_V3_TREE,failed_v2_product=REPAIRED,failed_v2_tree=REPAIRED_TREE,repair_files_v3=V3_REPAIR_FILES,current_native_inventory_sha256=REPAIRED_V3_NATIVE_SHA,source_chain=previous['source_chain']+[dict(commit=product,tree=REPAIRED_V3_TREE,native_inventory_entries=605,native_inventory_sha256=REPAIRED_V3_NATIVE_SHA)])
def source_pin(repo,expected_helper,pins):
 identity=bind(repo,pins['product']);assert identity==pins;product=identity['product']
 assert git(repo,'rev-parse','HEAD','HEAD^','HEAD~1^{tree}','HEAD~2','HEAD~2^{tree}','HEAD~3','HEAD~3^{tree}','HEAD~4','HEAD~4^{tree}','HEAD~5','HEAD~5^{tree}','HEAD~6','HEAD~6^{tree}').decode().splitlines()==[expected_helper,product,REPAIRED_V3_TREE,REPAIRED,REPAIRED_TREE,NORMALIZED,NORMALIZED_TREE,PRE_FORMAT,PRE_FORMAT_TREE,TEST,TEST_TREE,BASE,BASE_TREE]
 assert parents(repo,'HEAD')==[product] and not git(repo,'status','--porcelain','--untracked-files=no')
 assert git(repo,'ls-tree','-r','HEAD','--',*NATIVE_ROOTS)==git(repo,'ls-tree','-r',product,'--',*NATIVE_ROOTS)
 diff=git(repo,'diff','--name-status','HEAD^','HEAD').decode().splitlines()
 assert diff and all(len(x.split('\t'))==2 and (x.split('\t')[1]=='.github/workflows/ci.yml' or x.split('\t')[1].startswith(('.github/workflows/r80-','scripts/r80-','scripts/verify-r80-'))) for x in diff),diff
 assert git(repo,'show','HEAD:AGENTS.md')==git(repo,'show',product+':AGENTS.md')
 return dict(identity,actual_helper=expected_helper,actual_helper_tree=git(repo,'rev-parse','HEAD^{tree}').decode().strip(),helper_only_delta=diff)
def historical(root):
 b=(root/'manifest.json').read_bytes();assert H(b)==PRIOR['manifest_sha256'];m=json.loads(b)
 actual={p.name:dict(bytes=p.stat().st_size,sha256=H(p.read_bytes())) for p in root.iterdir() if p.is_file() and p.name!='manifest.json'}
 assert all(p.is_file() for p in root.iterdir()) and actual==m and len(m)==16
 for n in ('clippy','debug','fmt','guard','lineage','release','versions'):assert (root/(n+'.exit')).read_bytes()==b'0\n'
 for n in ('fmt','guard','lineage'):assert (root/(n+'.log')).read_bytes()==b''
 assert H((root/'receipt.json').read_bytes())==PRIOR['receipt_sha256'] and H((root/'lineage.json').read_bytes())==PRIOR['lineage_sha256']
 r=json.loads((root/'receipt.json').read_bytes());lineage=json.loads((root/'lineage.json').read_bytes());assert r['source']==lineage
 assert r['classification']=='R79_actual_full_workspace_strict_pass' and r['strict_all_actual_pass'] is True
 assert lineage['product']==PRIOR['actual_product'] and lineage['product_tree']==PRIOR['actual_tree'] and lineage['actual_helper']==PRIOR['actual_helper'] and lineage['actual_helper_tree']==PRIOR['actual_helper_tree']
 assert lineage['current_native_inventory_entries']==593 and lineage['current_native_inventory_sha256']==PRIOR_NATIVE_TREE_SHA
 prior={}
 for profile in ('debug','release'):
  raw=(root/(profile+'.log')).read_bytes();groups=parse(raw);assert H(raw)==PRIOR[profile+'_sha256'] and totals(groups)==COUNT_OLD and packages(groups)==PACKAGES_OLD and canonical(groups)==PRIOR_CANONICAL
  row=r['profiles'][profile];assert (row['passed'],row['failed'],row['ignored'],row['groups'])==COUNT_OLD and row['canonical_full_named_sha256']==PRIOR_CANONICAL and row['sha256']==H(raw) and row['packages']==PACKAGES_OLD
  prior[profile]=groups
 assert sorted(prior['debug'],key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(prior['release'],key=lambda g:(g['package'],g['source'],g['subgroup']))
 return prior,dict(PRIOR,package_qualified_named_sha256=PRIOR_CANONICAL,downloaded_members_exact=True,manifest_files=16,prior_exits_all_actual_zero=True)
def failed_v1(root):
 b=(root/'manifest.json').read_bytes();assert H(b)==FAILED_V1['manifest_sha256'];m=json.loads(b)
 actual={p.name:dict(bytes=p.stat().st_size,sha256=H(p.read_bytes())) for p in root.iterdir() if p.is_file() and p.name!='manifest.json'}
 assert all(p.is_file() for p in root.iterdir()) and actual==m and len(m)==16
 for n in ('clippy','debug','fmt','guard','lineage','release','versions'):
  assert (root/(n+'.exit')).read_bytes()=={'clippy':b'101\n','guard':b'1\n'}.get(n,b'0\n')
 for n in ('fmt','guard','lineage'):assert (root/(n+'.log')).read_bytes()==b''
 assert H((root/'receipt.json').read_bytes())==FAILED_V1['receipt_sha256'] and H((root/'lineage.json').read_bytes())==FAILED_V1['lineage_sha256']
 r=json.loads((root/'receipt.json').read_bytes());lineage=json.loads((root/'lineage.json').read_bytes());assert r['source']==lineage
 assert r['classification']=='R80_actual_full_workspace_tests_pass_strict_failed' and r['strict_all_actual_pass'] is False
 assert lineage['product']==NORMALIZED and lineage['product_tree']==NORMALIZED_TREE and lineage['actual_helper']==FAILED_V1['actual_helper'] and lineage['actual_helper_tree']==FAILED_V1['actual_helper_tree']
 assert lineage['current_native_inventory_entries']==605 and lineage['current_native_inventory_sha256']==CURRENT_NATIVE_SHA
 assert r['historical_actual']['package_qualified_named_sha256']==PRIOR_CANONICAL
 assert r['strict']['clippy']['exit']==101 and r['strict']['fmt']['exit']==0
 clippy=(root/'clippy.log').read_bytes();assert H(clippy)==FAILED_V1['clippy_sha256']
 assert b'crates/tria-render/tests/r80_depth_offset_desired.rs:429:29' in clippy and b'clippy::type-complexity' in clippy
 prior={}
 for profile in ('debug','release'):
  raw=(root/(profile+'.log')).read_bytes();groups=parse(raw)
  assert H(raw)==FAILED_V1[profile+'_sha256'] and totals(groups)==COUNT_NEW and packages(groups)==PACKAGES and canonical(groups)==FAILED_V1['canonical']
  row=r['profiles'][profile];assert (row['passed'],row['failed'],row['ignored'],row['groups'])==COUNT_NEW and row['canonical_full_named_sha256']==FAILED_V1['canonical'] and row['sha256']==H(raw) and row['packages']==PACKAGES
  assert row['retained_canonical_sha256']==PRIOR_CANONICAL
  assert {(g['package'],g['source']):set(g['names']) for g in row['new_groups']}==NEW_GROUPS
  prior[profile]=groups
 assert sorted(prior['debug'],key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(prior['release'],key=lambda g:(g['package'],g['source'],g['subgroup']))
 return prior,dict(FAILED_V1,downloaded_members_exact=True,manifest_files=16,strict_clippy_exit=101,provider_guard_exit=1,prior_runtime_both_pass=True,strict_pass=False)
def failed_v2(root,failed_v1_receipt):
 b=(root/'manifest.json').read_bytes();assert H(b)==FAILED_V2['manifest_sha256'];m=json.loads(b)
 actual={p.name:dict(bytes=p.stat().st_size,sha256=H(p.read_bytes())) for p in root.iterdir() if p.is_file() and p.name!='manifest.json'}
 assert all(p.is_file() for p in root.iterdir()) and actual==m and len(m)==16
 for n in ('clippy','debug','fmt','guard','lineage','release','versions'):
  assert (root/(n+'.exit')).read_bytes()=={'clippy':b'101\n','guard':b'1\n'}.get(n,b'0\n')
 for n in ('fmt','guard','lineage'):assert (root/(n+'.log')).read_bytes()==b''
 assert H((root/'receipt.json').read_bytes())==FAILED_V2['receipt_sha256'] and H((root/'lineage.json').read_bytes())==FAILED_V2['lineage_sha256']
 r=json.loads((root/'receipt.json').read_bytes());lineage=json.loads((root/'lineage.json').read_bytes());assert r['source']==lineage
 assert r['classification']=='R80_V2_actual_full_workspace_tests_pass_strict_failed' and r['strict_all_actual_pass'] is False
 assert lineage['product']==REPAIRED and lineage['product_tree']==REPAIRED_TREE and lineage['actual_helper']==FAILED_V2['actual_helper'] and lineage['actual_helper_tree']==FAILED_V2['actual_helper_tree']
 assert lineage['current_native_inventory_entries']==605 and lineage['current_native_inventory_sha256']==REPAIRED_NATIVE_SHA
 assert r['historical_actual']['package_qualified_named_sha256']==PRIOR_CANONICAL
 assert r['V1_named_runtime_exact'] is True and r['historical_failed_strict_V1']==failed_v1_receipt
 assert r['strict']['clippy']['exit']==101 and r['strict']['fmt']['exit']==0
 clippy=(root/'clippy.log').read_bytes();assert H(clippy)==FAILED_V2['clippy_sha256']
 assert b'crates/tria-geometry/tests/r80_sampled_tube_transport.rs:263:30' in clippy and b'clippy::chunks-exact-to-as-chunks' in clippy
 prior={}
 for profile in ('debug','release'):
  raw=(root/(profile+'.log')).read_bytes();groups=parse(raw)
  assert H(raw)==FAILED_V2[profile+'_sha256'] and totals(groups)==COUNT_NEW and packages(groups)==PACKAGES and canonical(groups)==FAILED_V2['canonical']
  row=r['profiles'][profile];assert (row['passed'],row['failed'],row['ignored'],row['groups'])==COUNT_NEW and row['canonical_full_named_sha256']==FAILED_V2['canonical'] and row['sha256']==H(raw) and row['packages']==PACKAGES
  assert row['retained_canonical_sha256']==PRIOR_CANONICAL
  assert {(g['package'],g['source']):set(g['names']) for g in row['new_groups']}==NEW_GROUPS
  prior[profile]=groups
 assert sorted(prior['debug'],key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(prior['release'],key=lambda g:(g['package'],g['source'],g['subgroup']))
 return prior,dict(FAILED_V2,downloaded_members_exact=True,manifest_files=16,strict_clippy_exit=101,provider_guard_exit=1,prior_runtime_both_pass=True,strict_pass=False)
def map_doc(n,repo,product,maps,shifts):
 m=re.fullmatch(r'(.+?[.]rs)( - .*?[(]line )([0-9]+)([)].*)',n)
 if not m:return n
 path=m[1];line=int(m[3])
 if path=='crates/tria/src/lib.rs' and ' - AgentsGuide (line ' in n:
  # rustdoc reports line offsets into an included AGENTS.md (far beyond
  # lib.rs's physical lines). Both the include and the source anchor are
  # exact from prior actual accepted source; no generic unmapped exception.
  old=git(repo,'show',BASE+':'+path).decode().splitlines();new=git(repo,'show',product+':'+path).decode().splitlines()
  anchor=['#[doc = include_str!("../../../AGENTS.md")]','struct AgentsGuide;']
  for token in anchor:assert old.count(token)==new.count(token)==1
  old_anchor=old.index(anchor[0])+1;new_anchor=new.index(anchor[0])+1
  assert old_anchor==128 and old.index(anchor[1])==old.index(anchor[0])+1 and new.index(anchor[1])==new.index(anchor[0])+1
  previous=line-(new_anchor-old_anchor)
  assert previous in (237,298),('included AGENTS doctest anchor',line,previous)
  old_doc=git(repo,'show',BASE+':AGENTS.md');new_doc=git(repo,'show',product+':AGENTS.md')
  assert old_doc==new_doc and H(old_doc)=='80f180ed5819bf3381266069a235de75da287f1b11c939e8c7dc65a004aae1af'
  if previous!=line:shifts.append({'source':path,'current_line':line,'prior_line':previous})
  return m[1]+m[2]+str(previous)+m[4]
 if path not in maps:
  old=git(repo,'show',BASE+':'+path).decode().splitlines();new=git(repo,'show',product+':'+path).decode().splitlines()
  maps[path]={j+k+1:i+k+1 for i,j,count in difflib.SequenceMatcher(a=old,b=new,autojunk=False).get_matching_blocks() for k in range(count)}
 assert line in maps[path],('unverified prior doc source anchor',n)
 previous=maps[path][line]
 if previous!=line:shifts.append({'source':path,'current_line':line,'prior_line':previous})
 return m[1]+m[2]+str(previous)+m[4]
def retained(groups,repo,product,prior):
 out=[];added={};maps={};shifts=[]
 for g in groups:
  key=(g['package'],g['source'])
  if key in NEW_GROUPS:
   assert key not in added and set(map(tuple,g['named']))=={(n,'ok') for n in NEW_GROUPS[key]} and g['passed']==len(NEW_GROUPS[key]) and g['ignored']==0 and g['subgroup']==0
   added[key]=sorted(NEW_GROUPS[key]);continue
  g=dict(g);names=[list(x) for x in g['named']]
  if g['source'].startswith('Doc-tests '):names=[[map_doc(n,repo,product,maps,shifts),status] for n,status in names]
  g['named']=sorted(names);out.append(g)
 assert set(added)==set(NEW_GROUPS)
 assert totals(out)==COUNT_OLD and canonical(out)==PRIOR_CANONICAL,('retained prior canonical',canonical(out),totals(out))
 assert sorted(out,key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(prior,key=lambda g:(g['package'],g['source'],g['subgroup']))
 return {'retained_canonical_sha256':canonical(out),'new_groups':[{'package':p,'source':s,'names':v} for (p,s),v in sorted(added.items())],'verified_doc_anchor_shifts':shifts}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--phase',choices=('prior','bind','inputs','joined'),required=True);p.add_argument('--repo',type=pathlib.Path);p.add_argument('--prior',type=pathlib.Path);p.add_argument('--v1',type=pathlib.Path);p.add_argument('--v2',type=pathlib.Path);p.add_argument('--evidence',type=pathlib.Path);p.add_argument('--helper');p.add_argument('--product');p.add_argument('--pins',type=pathlib.Path);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 r=a.repo;e=a.evidence
 if a.phase=='bind':
  assert a.repo and a.product and not a.helper and not a.pins and e is None and a.prior is None and a.v1 is None and a.v2 is None
  a.out.write_text(json.dumps(bind(r,a.product),sort_keys=True,indent=2)+'\n');return
 assert a.prior and a.v1 and a.v2
 prior,history=historical(a.prior)
 v1groups,failed=failed_v1(a.v1)
 v2groups,failed2=failed_v2(a.v2,failed)
 assert sorted(v1groups['debug'],key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(v2groups['debug'],key=lambda g:(g['package'],g['source'],g['subgroup']))
 if a.phase=='prior':
  assert not a.repo and not a.helper and not a.pins and not a.product and e is None
  a.out.write_text(json.dumps({'admitted_R79':history,'failed_strict_R80_V1':failed,'failed_strict_R80_V2':failed2},sort_keys=True,indent=2)+'\n');return
 assert a.repo and e is not None and a.helper and a.pins and not a.product
 identity=source_pin(r,a.helper,json.loads(a.pins.read_bytes()));product=identity['product']
 if a.phase=='inputs':
  a.out.write_text(json.dumps(identity,sort_keys=True,indent=2)+'\n');return
 assert json.loads((e/'lineage.json').read_bytes())==identity
 assert (e/'lineage.exit').read_bytes()==b'0\n' and (e/'versions.exit').read_bytes()==b'0\n'
 v=(e/'versions.log').read_text();assert 'rustc 1.101.0 (4fe83d837 2026-12-22)' in v and 'cargo 1.101.0 (6b5fa4792 2026-12-16)' in v and 'rustfmt 1.' in v and 'clippy 0.1.101' in v
 profiles={}
 for profile in ('debug','release'):
  assert (e/f'{profile}.exit').read_bytes()==b'0\n';raw=(e/f'{profile}.log').read_bytes();groups=parse(raw);assert totals(groups)==COUNT_NEW
  per=packages(groups);assert per==PACKAGES,(per,PACKAGES)
  assert canonical(groups)==FAILED_V1['canonical']
  assert sorted(groups,key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(v1groups[profile],key=lambda g:(g['package'],g['source'],g['subgroup']))==sorted(v2groups[profile],key=lambda g:(g['package'],g['source'],g['subgroup']))
  record=retained(groups,r,product,prior[profile])
  profiles[profile]={'passed':COUNT_NEW[0],'failed':COUNT_NEW[1],'ignored':COUNT_NEW[2],'groups':COUNT_NEW[3],'filtered':0,'logBytes':len(raw),'sha256':H(raw),'canonical_full_named_sha256':canonical(groups),'packages':per,**record}
 assert profiles['debug']['canonical_full_named_sha256']==profiles['release']['canonical_full_named_sha256']
 strict={n:{'exit':int((e/f'{n}.exit').read_text()),'bytes':(e/f'{n}.log').stat().st_size,'sha256':H((e/f'{n}.log').read_bytes())} for n in ('fmt','clippy')};good=all(row['exit']==0 for row in strict.values())
 diagnostic=None
 if strict['clippy']['exit']!=0:
  q=e/'clippy-keep-going.log';ex=e/'clippy-keep-going.exit'
  assert q.is_file() and ex.is_file()
  diagnostic={'command':'cargo clippy --locked --workspace --all-features --all-targets --keep-going -- -D warnings','exit':int(ex.read_text()),'bytes':q.stat().st_size,'sha256':H(q.read_bytes()),'not_used_to_determine_strict_success':True}
 else:
  assert not (e/'clippy-keep-going.log').exists() and not (e/'clippy-keep-going.exit').exists()

 result={'classification':'R80_V3_actual_full_workspace_strict_pass' if good else 'R80_V3_actual_full_workspace_tests_pass_strict_failed','source':identity,'historical_actual':history,'historical_failed_strict_V1':failed,'historical_failed_strict_V2':failed2,'V1_named_runtime_exact':True,'V2_named_runtime_exact':True,'profiles':profiles,'strict':strict,'conditional_clippy_diagnostic':diagnostic,'strict_all_actual_pass':good,'scope':'Actual root locked all-features workspace, both profiles; separate GPU/WASM/Studio/game workspaces excluded. Every retained package-qualified named status exact to immutable R79 downloaded actual logs after precisely five new groups (twenty tests and one zero-test compile-only target) removed and exact unchanged doc source line mapping; all current full named states also exactly match V1 and V2 runtime, and both strict failures preserved without waiver. No broad performance claim.'}
 a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
 if not good:raise SystemExit(1)
if __name__=='__main__':main()
