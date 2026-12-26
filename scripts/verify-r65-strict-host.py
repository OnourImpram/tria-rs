#!/usr/bin/env python3
"""Independent R65 actual strict15, exact R64 retained/native texture-clone host tests."""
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
r62_expected={
 'r62_normal_bridge_shared_identity_and_base_streams':'R62_RAW_NORMALS identity=same peer=exact indexed=true unused_bits=true streams=true no_new_ids=true',
 'r62_normal_bridge_skin_and_position_morph_retained_dependent_streams_atomic':'R62_RAW_NORMALS skin=true position_and_empty_morph=true dependent_rejections=5 stale_rejections=2 exact_atomic=true',
 'r62_normal_bridge_keeps_normal_policy_and_retires_only_successful_cache_entry':'R62_RAW_NORMALS explicit_policy=true computed_policy=true successful_cache_retired=true rejected_cache_retained=true',
}
r63_expected={
 'r63_material_clone_distinct_handles_and_independent_values':'R63_RAW_CLONE handles=distinct initial_allocation=shared all_six_texture_slots=true independent_values=true source_retired=true texture_lifetime=true',
 'r63_material_clone_rebinds_shared_texture_and_retains_hidden_view':'R63_RAW_CLONE texture_rebind=both shared_aliases=true secondary_uv=true explicit_level_zero=true peer_detach_independent=true',
 'r63_material_clone_stale_atomic_and_custom_shader_handle':'R63_RAW_CLONE stale_rejections=2 no_id_consumption=true shader_handle=shared no_new_shaders=true source_retired=true',
}
# Bound to the exact four source tests in normalized R65, not a forecasted summary.
r65_expected={
 'textures::r65_clone_controls::r65_texture_clone_legacy_controls':'R65_RAW_TEXTURE_CLONE_CONTROL independent_outer=true shared_rgba=true isolated_sampler_update=true compressed_placeholder_denied=true stored_mip_healthy=true',
 'textures::r65_clone_tests::r65_texture_clone_native_identity_and_views':'R65_RAW_TEXTURE_CLONE distinct_ids=true distinct_outer=true shared_rgba=true exact_hidden_metadata=true no_automatic_rebind=true release_unbound=true',
 'textures::r65_clone_tests::r65_texture_clone_native_independent_edits_and_release':'R65_RAW_TEXTURE_CLONE isolated_sampler=true isolated_pixels=true preserved_selector=true explicit_override_local=true two_slot_ids=true release_after_own_users=true',
 'textures::r65_clone_tests::r65_texture_clone_native_admission_and_no_id_consumption':'R65_RAW_TEXTURE_CLONE stale_rejections=2 compressed_denied=true stored_mip_denied=true atomic=true no_id_consumption=true owner_healthy=true',
}
# Exact retained historical names and rows derived independently from the
# genuine R64 strict original, SHA256 dca4d48cf5738e5d0c42741eaf9a62ee84358d9d214028affde4a753c93ff34d.
# Canonical inventory is sorted LF join without trailing newline.
prior={
 'studio-host':(11,'143d02156d70aed935d526c631923685531ba5d0efb4151e11885d261ed8a0b9',0,'e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855'),
 'wasm-host-assets':(109,'2edfe54fc6dd3bcd96fbb3214e8cbff8cab46230757fa8a16e7e72b55e8412f1',17,'f6614acf662c53022d4232bc005d9e38a03283adebb62b26e2c545f5c3e546cb'),
 'wasm-host-base':(84,'c927f758008ffad56b4d2b4528646a15c9df21166f5329c1ce85895312c16ac7',16,'adb5f922b832716758b259e96df328a29b78a2fac6b510c5289910583f426a2f'),
}
pattern=r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
report={}
for n,count in [('studio-host',11),('wasm-host-assets',113),('wasm-host-base',88)]:
 s=logs[n].decode();results=re.findall(pattern,s)
 assert results and all(x[0]=='ok' for x in results)
 sums=[sum(int(r[i]) for r in results) for i in range(1,6)]
 assert sums==[count,0,0,0,0] and len(results)==(3 if n=='studio-host' else 4),(n,sums)
 row={'actual_passed':count,'summary_groups':len(results),'log_sha256':H(logs[n])}
 # Preserve every prior native test identity, not merely the three recent marker groups.
 observed_names=re.findall(r'\btest ([A-Za-z0-9_:]+)\s+\.\.\.',s)
 assert len(observed_names)==len(set(observed_names))==count,(n,len(observed_names))
 expected_new=set(r65_expected) if n.startswith('wasm-') else set()
 assert expected_new <= set(observed_names),(n,expected_new-set(observed_names))
 prior_names=[name for name in observed_names if name not in expected_new]
 retained_markers=re.findall(r'R(?:47|48|54|58|59|60|62|63|64)_[^\r\n]+',s)
 n0,h0,m0,mh0=prior[n]
 assert len(prior_names)==n0 and H('\n'.join(sorted(prior_names)).encode())==h0,(n,prior_names)
 assert len(retained_markers)==m0 and H('\n'.join(sorted(retained_markers)).encode())==mh0,(n,retained_markers)
 row.update({'prior_named_test_rows':n0,'prior_named_test_sha256':h0,'retained_historical_marker_rows':m0,'retained_historical_marker_sha256':mh0,'summary_passed_by_group':[int(v[1]) for v in results]})
 if n=='studio-host':
  assert [int(v[1]) for v in results]==[6,5,0],(n,results)
  assert not re.findall(r'R65_[^\r\n]+',s),(n,'unexpected R65 marker')
 if n.startswith('wasm-'):
  for name,marker in expected.items():
   assert s.count(marker)==1,(n,marker)
   assert len(re.findall(r'test textures::r60_readback_tests::'+name+r'\s+\.\.\.',s))==1,(n,name)
  markers=re.findall(r'R60_[^\r\n]+',s)
  assert sorted(markers)==sorted(expected.values()),(n,markers)
  row['retained_R60_exact_markers']=sorted(markers)
  for name,marker in r62_expected.items():
   assert s.count(marker)==1,(n,marker)
   assert len(re.findall(r'test geometry::r62_normals_tests::'+name+r'\s+\.\.\.',s))==1,(n,name)
  r62_markers=re.findall(r'R62_[^\r\n]+',s)
  assert sorted(r62_markers)==sorted(r62_expected.values()),(n,r62_markers)
  row['retained_R62_exact_markers']=sorted(r62_markers)
  for name,marker in r63_expected.items():
   assert s.count(marker)==1,(n,marker)
   assert len(re.findall(r'test materials::r63_clone_tests::'+name+r'\s+\.\.\.',s))==1,(n,name)
  r63_markers=re.findall(r'R63_[^\r\n]+',s)
  assert sorted(r63_markers)==sorted(r63_expected.values()),(n,r63_markers)
  assert [int(v[1]) for v in results]==([109,2,2,0] if n=='wasm-host-assets' else [86,0,2,0]),(n,results)
  row['new_R63_exact_markers']=sorted(r63_markers)
  for test_name,marker in r65_expected.items():
   assert s.count(marker)==1,(n,marker)
   assert len(re.findall(r'test '+re.escape(test_name)+r'\s+\.\.\.',s))==1,(n,test_name)
  r65_markers=re.findall(r'R65_[^\r\n]+',s)
  assert sorted(r65_markers)==sorted(r65_expected.values()),(n,r65_markers)
  row['new_R65_exact_markers']=sorted(r65_markers)
  row['new_R65_named_tests']=sorted(expected_new)
  row['new_R65_marker_sha256']=H('\n'.join(sorted(r65_markers)).encode())
 report[n]=row
print(json.dumps({'actual_all15_exits_zero':True,'strict_host':report,'logs_sha256':{n:H(b) for n,b in logs.items()},'fmt_both_empty':True},indent=2,sort_keys=True))
