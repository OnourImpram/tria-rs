#!/usr/bin/env python3
"""Independent R62 actual strict15 and retained/new native WASM host tests."""
import hashlib,json,pathlib,re,sys
p=pathlib.Path(sys.argv[1]);H=lambda b:hashlib.sha256(b).hexdigest()
names=['studio-host','core-wasm','gpu-wasm','gpu-webgl','wasm-all','studio-wasm','wasm-base','wasm-assets','core-native','core-fmt','wasm-host-assets','wasm-host-base','wasm-native-clippy','wasm-native-base-clippy','wasm-fmt']
rows=(p/'exit.tsv').read_text().splitlines()
assert rows==[f'{name}\t0' for name in names],rows
logs={n:(p/f'{n}.log').read_bytes() for n in names}
assert logs['core-fmt']==logs['wasm-fmt']==b''
expected={
 'r60_decoded_texture_packet_is_exact_bounded_and_owned':'R60_RAW_TEXTURE_SNAPSHOT owned=true top_first=true budget=true stale=true identity=true',
 'r60_readback_reports_explicit_linear_level_zero_without_mutating_sampling_view':'R60_RAW_TEXTURE_SAMPLER explicit_level_zero=true wrap_preserved=true update_preserved=true explicit_linear_clears=true peer_unchanged=true',
 'r60_compressed_placeholder_cannot_be_returned_as_decoded_rgba':'R60_RAW_COMPRESSED rejected_placeholder=true owner_healthy=true unchanged=true',
}
new_expected={
 'r62_normal_bridge_shared_identity_and_base_streams':'R62_RAW_NORMALS identity=same peer=exact indexed=true unused_bits=true streams=true no_new_ids=true',
 'r62_normal_bridge_skin_and_position_morph_retained_dependent_streams_atomic':'R62_RAW_NORMALS skin=true position_and_empty_morph=true dependent_rejections=5 stale_rejections=2 exact_atomic=true',
 'r62_normal_bridge_keeps_normal_policy_and_retires_only_successful_cache_entry':'R62_RAW_NORMALS explicit_policy=true computed_policy=true successful_cache_retired=true rejected_cache_retained=true',
}
pattern=r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
report={}
for n,count in [('studio-host',11),('wasm-host-assets',106),('wasm-host-base',81)]:
 s=logs[n].decode();results=re.findall(pattern,s)
 assert results and all(x[0]=='ok' for x in results)
 sums=[sum(int(r[i]) for r in results) for i in range(1,6)]
 assert sums==[count,0,0,0,0] and len(results)==(3 if n=='studio-host' else 4),(n,sums)
 row={'actual_passed':count,'summary_groups':len(results),'log_sha256':H(logs[n])}
 if n.startswith('wasm-'):
  for name,marker in expected.items():
   assert s.count(marker)==1,(n,marker)
   assert len(re.findall(r'test textures::r60_readback_tests::'+name+r'\s+\.\.\.',s))==1,(n,name)
  markers=re.findall(r'R60_[^\r\n]+',s)
  assert sorted(markers)==sorted(expected.values()),(n,markers)
  row['retained_R60_exact_markers']=sorted(markers)
  for name,marker in new_expected.items():
   assert s.count(marker)==1,(n,marker)
   assert len(re.findall(r'test geometry::r62_normals_tests::'+name+r'\s+\.\.\.',s))==1,(n,name)
  new_markers=re.findall(r'R62_[^\r\n]+',s)
  assert sorted(new_markers)==sorted(new_expected.values()),(n,new_markers)
  row['new_R62_exact_markers']=sorted(new_markers)
 report[n]=row
print(json.dumps({'actual_all15_exits_zero':True,'strict_host':report,'logs_sha256':{n:H(b) for n,b in logs.items()},'fmt_both_empty':True},indent=2,sort_keys=True))
