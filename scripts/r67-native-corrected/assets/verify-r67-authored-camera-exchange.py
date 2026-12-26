#!/usr/bin/env python3
"""Strict old additive method gap / corrected raw camera exchange; no runtime here."""
import argparse,hashlib,json,math,re,struct
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H("\n".join(sorted(rows)).encode())
SUMMARY=r"(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out; finished in [0-9.]+s$"
NAME=r"(?m)^test (r67_[a-z0-9_]+) \.\.\. "
MARK=r"R67_CAMERA_[^\r\n]+"
LEGACY={
 "r67_legacy_authored_camera_metadata_and_plain_export":[
  "R67_CAMERA_PRIOR metadata=4 source_bindings=5 selected_bindings=4 shared_definition=true optional_projection=true signed=true names_exact=true",
  "R67_CAMERA_PRIOR ordinary_camera_count=0 ordinary_camera_bindings=0 hierarchy=true mesh=true animation=true deterministic=true selected_scene_only=true"],
 "r67_legacy_explicit_snapshot_last_wins":[
  "R67_CAMERA_PRIOR explicit_last_wins=true perspective_count=1 orthographic_count=1 snapshot_root=true hierarchy=true"],
}
DESIRED={
 "r67_desired_authored_hierarchy_alias_and_animation":[
  "R67_CAMERA_DESIRED resources=4 bindings=4 shared_ordinal=true names_exact=true omitted_fields=true signed=true unbound=true mapped_order=true mesh_camera_node=true",
  "R67_CAMERA_DESIRED hierarchy=true finite_projection=true finite_direction=true animation=true infinite_inactive=true deterministic=true source_unchanged=true"],
 "r67_desired_mapping_admission":[
  "R67_CAMERA_DESIRED duplicate=true foreign=true hidden=true hidden_ancestor=true stale=true replacement_not_adopted=true none_map=true remaining_bindings=3"],
 "r67_desired_snapshot_coexistence_and_replacement":[
  "R67_CAMERA_DESIRED authored_plus_snapshot resources=5 bindings=5 snapshot_index=4 last_wins=true snapshot_root=true authored_preserved=true",
  "R67_CAMERA_DESIRED replacement=true empty_same_legacy=true short_map=true partial_bindings=1 all_definitions=true"],
}
CAMERAS=[
 {"name":'shared β "wide"',"type":"perspective","perspective":{"aspectRatio":1.5,"yfov":0.8,"znear":0.125,"zfar":64}},
 {"name":'shared β "wide"',"type":"perspective","perspective":{"yfov":0.8,"znear":0.05}},
 {"name":"","type":"orthographic","orthographic":{"xmag":-2,"ymag":1.5,"znear":0,"zfar":20}},
 {"type":"orthographic","orthographic":{"xmag":3,"ymag":2,"znear":0.1,"zfar":10}},
]
PERSPECTIVE={"type":"perspective","perspective":{"aspectRatio":1.25,"yfov":0.9,"znear":0.2,"zfar":35}}
ORTHOGRAPHIC={"type":"orthographic","orthographic":{"xmag":3,"ymag":2,"znear":0,"zfar":30}}
BINDINGS={"Shared A":0,"Animated view":0,"Signed ortho with mesh":2,"Infinite view":1}
CHILDREN=["Signed ortho with mesh","Animated view","Shared A","Infinite view"]
SOURCE_SHA="ef4dec933ff5b43e1672743860397b2dacf5b0e4d3617238a684f5a0c369eeb1"
BANK_SHA="4e239cfb20a17eb720c967bbb9b99371619a5891fa06d620ecd53278b1e9c2b8"
RETAINED={
 "r44-asset":{"json_and_glb_preserve_camera_resources_and_source_ordinals","selected_scene_keeps_exact_camera_node_mapping",
 "camera_free_and_unbound_legacy_shapes_are_unchanged","semantic_camera_errors_precede_resource_resolution","typed_camera_fields_reject_malformed_and_overflow",
 "signed_ortho_and_large_fov_metadata_are_not_silently_rewritten","camera_metadata_respects_existing_source_and_json_budgets","generated_mesh_instances_do_not_duplicate_camera_bindings"},
 "r44-native":{"nested_camera_omits_scale_but_keeps_world_position","rolled_orthographic_camera_has_authored_bounds_and_parallel_rays",
 "implicit_aspect_and_unsupported_metadata_are_explicit","live_camera_pose_changes_and_removed_node_does_not_retarget","singular_sheared_pose_does_not_invent_a_camera_rotation",
 "finite_authored_cameras_render_and_pick_exact_reference_geometry","animated_camera_only_node_samples_current_motion",
 "existing_native_perspective_glb_export_round_trips_camera","invalid_native_view_has_typed_error_not_partial_state","large_translation_cannot_silently_rotate_camera_direction"},
 "r53-native":{"r53_prior_authored_orthographic_activates_but_stage_only_export_omits_camera","r53_prior_explicit_perspective_export_keeps_existing_type_and_pose",
 "r53_desired_explicit_orthographic_export_roundtrips_pose_bounds_rays_and_pixels","r53_desired_off_center_bounds_fail_and_explicit_camera_selection_stays_single"},
}
def raw_success(path,exit_path,count):
 raw=path.read_bytes();assert exit_path.read_bytes()==b"0\n",path
 log=raw.decode()
 assert not re.search(r"(?m)^error(?:\[E\d+\])?: |^thread .* panicked at",log)
 assert re.findall(SUMMARY,log)==[("ok",str(count),"0","0","0","0")]
 return raw,log

def runtime(path,exit_path,expected):
 raw,log=raw_success(path,exit_path,len(expected))
 heads=list(re.finditer(NAME,log));assert len(heads)==len(expected) and {m[1] for m in heads}==set(expected)
 rows=[]
 for i,m in enumerate(heads):
  stop=heads[i+1].start() if i+1<len(heads) else re.search(SUMMARY,log).start()
  body=log[m.end():stop];assert re.findall(MARK,body)==expected[m[1]]
  assert re.findall(r"(?m)^(ok|FAILED)\s*$",body)==["ok"]
  rows.extend(expected[m[1]])
 assert sorted(rows)==sorted(re.findall(MARK,log))
 return {"tests":len(expected),"markers":len(rows),"marker_sha256":D(rows),"raw_sha256":H(raw),"raw_bytes":len(raw)}

def missing(path,stderr,exit_path,fixture):
 assert exit_path.read_bytes()==b"101\n"
 messages=[json.loads(line) for line in path.read_text().splitlines() if line.strip()]
 errors=[m for m in messages if m.get("reason")=="compiler-message" and m["message"]["level"]=="error"]
 assert len(errors)==1,errors
 e=errors[0];d=e["message"]
 assert d["code"]["code"]=="E0599" and all(x in d["message"] for x in ("no method named","asset_cameras","GlbExport"))
 assert e["target"]["name"]=="r67_gltf_authored_camera_export_desired" and "test" in e["target"]["kind"]
 assert e["target"]["src_path"].replace("\\","/").endswith("crates/tria/tests/r67_gltf_authored_camera_export_desired.rs")
 spans=[s for s in d["spans"] if s["is_primary"]];assert len(spans)==1
 span=spans[0];name=span["file_name"].replace("\\","/")
 assert name.endswith("crates/tria/tests/r67_gltf_authored_camera_export_desired.rs") or name=="tests/r67_gltf_authored_camera_export_desired.rs"
 lines=[i for i,t in enumerate(fixture.read_text().splitlines(),1) if "builder.asset_cameras(parsed, nodes)" in t]
 assert len(lines)==1 and span["line_start"]==span["line_end"]==lines[0]
 assert any("builder.asset_cameras(parsed, nodes)" in r["text"] for r in span["text"])
 assert "could not compile" in stderr.read_text()
 assert [m.get("success") for m in messages if m.get("reason")=="build-finished"]==[False]
 return {"classification":"exact_missing_additive_api","code":"E0599","message":d["message"],"primary_line":lines[0],"json_sha256":H(path.read_bytes()),"stderr_sha256":H(stderr.read_bytes())}

def read_glb(raw):
 assert len(raw)>=20 and raw[:4]==b"glTF"
 version,total,jlen=struct.unpack_from("<III",raw,4)
 assert version==2 and total==len(raw) and jlen%4==0 and raw[16:20]==b"JSON"
 assert 20+jlen<=len(raw)
 end=20+jlen;j=json.loads(raw[20:end]);bin=b""
 if end<len(raw):
  assert len(raw)>=end+8
  n=struct.unpack_from("<I",raw,end)[0];assert n%4==0 and raw[end+4:end+8]==b"BIN\0" and end+8+n==len(raw)
  bin=raw[end+8:]
 assert j["asset"]["version"]=="2.0"
 return j,bin

def floats(j,b,i,kind,count):
 a=j["accessors"][i];assert a["componentType"]==5126 and a["type"]==kind and a["count"]==count
 v=j["bufferViews"][a["bufferView"]];assert v["buffer"]==0
 n={"SCALAR":1,"VEC3":3}[kind]*count
 offset=v.get("byteOffset",0)+a.get("byteOffset",0)
 assert offset+4*n<=v.get("byteOffset",0)+v["byteLength"]<=len(b)
 assert v.get("byteStride",4*n//count)==4*n//count
 return struct.unpack_from("<"+"f"*n,b,offset)

def near(a,b):
 assert len(a)==len(b) and all(math.isclose(x,y,rel_tol=0,abs_tol=2e-5) for x,y in zip(a,b)),(a,b)

def structure(j,bin,removed=False,animated=False):
 nodes=j["nodes"];names=[n["name"] for n in nodes];assert len(names)==len(set(names))
 by={n["name"]:n for n in nodes};assert "Alternate view" not in by
 expected=set(CHILDREN)|{"Rig","Ordinary locator"}
 if removed:expected.remove("Shared A");expected.add("Replacement")
 assert expected<=set(by) and set(by)-expected<={"sun","camera"}
 rig=by["Rig"];assert [names[i] for i in rig["children"]]==([n for n in CHILDREN if n!="Shared A"] if removed else CHILDREN)
 near(rig["translation"],[2,1,3]);near(rig["rotation"],[0,2**-0.5,0,2**-0.5])
 roots=[names[i] for i in j["scenes"][j["scene"]]["nodes"]]
 expected_roots=["Rig","Ordinary locator"]+(["Replacement"] if removed else [])+([x for x in ("sun","camera") if x in by])
 assert roots==expected_roots,(roots,expected_roots)
 for n,xyz in [("Animated view",[0,0,3]),("Signed ortho with mesh",[1,0,2]),("Shared A",[0,0,2])]:
  if n in by:near(by[n]["translation"],xyz)
 mesh=j["meshes"][by["Signed ortho with mesh"]["mesh"]];assert len(mesh["primitives"])==1
 near(floats(j,bin,mesh["primitives"][0]["attributes"]["POSITION"],"VEC3",3),(0,0,0,1,0,0,0,1,0))
 if animated:
  assert len(j["animations"])==1
  a=j["animations"][0];assert a["name"]=="Dolly" and len(a["channels"])==1
  c=a["channels"][0];assert c["target"]=={"node":names.index("Animated view"),"path":"translation"}
  sm=a["samplers"][c["sampler"]];assert sm.get("interpolation","LINEAR")=="LINEAR"
  near(floats(j,bin,sm["input"],"SCALAR",2),(0,1))
  near(floats(j,bin,sm["output"],"VEC3",2),(0,0,3,2,0,3))
 else:assert "animations" not in j
 return {n["name"]:n["camera"] for n in nodes if "camera" in n}

def raw_witness(rawdir,phase):
 expected={"source.gltf","camera.bin","legacy-plain.glb","legacy-perspective.glb","legacy-orthographic.glb"}
 if phase=="corrected":expected|={"authored.glb","authored-plus-perspective.glb","authored-partial.glb","authored-unmapped.glb"}
 assert {p.name for p in rawdir.iterdir()}==expected
 source=(rawdir/"source.gltf").read_bytes();bank=(rawdir/"camera.bin").read_bytes()
 assert len(source)==1687 and H(source)==SOURCE_SHA and len(bank)==68 and H(bank)==BANK_SHA
 assert json.loads(source)["cameras"]==CAMERAS
 rows={}
 for n in sorted(expected-{"source.gltf","camera.bin"}):
  raw=(rawdir/n).read_bytes();j,b=read_glb(raw)
  got=structure(j,b,n=="authored-unmapped.glb",n in {"legacy-plain.glb","authored.glb"})
  if n=="legacy-plain.glb":assert "cameras" not in j and got=={}
  elif n in ("legacy-perspective.glb","legacy-orthographic.glb"):assert j["cameras"]==[PERSPECTIVE if n=="legacy-perspective.glb" else ORTHOGRAPHIC] and got=={"camera":0}
  elif n=="authored.glb":assert j["cameras"]==CAMERAS and got==BINDINGS
  elif n=="authored-plus-perspective.glb":assert j["cameras"]==CAMERAS+[PERSPECTIVE] and got=={**BINDINGS,"camera":4}
  elif n=="authored-partial.glb":assert j["cameras"]==CAMERAS and got=={"Shared A":0}
  else:assert j["cameras"]==CAMERAS and got=={k:v for k,v in BINDINGS.items() if k!="Shared A"}
  rows[n]={"bytes":len(raw),"sha256":H(raw),"camera_count":len(j.get("cameras",[])),"bindings":got,
           "camera_json":j.get("cameras",[]),"nodes":[x["name"] for x in j["nodes"]]}
 return {"source_bytes":len(source),"source_sha256":H(source),"buffer_sha256":H(bank),"glb":rows}

def retained(e,label,names):
 raw,log=raw_success(e/(label+".log"),e/(label+".exit"),len(names))
 found=re.findall(r"(?m)^test ([A-Za-z0-9_]+) \.\.\. ",log)
 assert len(found)==len(names) and set(found)==names
 rows=re.findall(r"R53_ORTHO/[^\r\n]+",log)
 if label=="r53-native":
  assert len(rows)==10
  assert sorted(x for x in rows if x.startswith("R53_ORTHO/desired"))==[
   f"R53_ORTHO/desired case={i} camera_count=1 pose=true projection_exact=true pick=true pixels_diff=0 depth_diff=0" for i in range(4)]
  assert "R53_ORTHO/perspective legacy_explicit=true camera_count=1 pose=true" in rows
  assert "R53_ORTHO/limits asymmetric_rejected=2 last_explicit_selection=true single_binding=true" in rows
  matches=[re.fullmatch(r"R53_ORTHO/source case=([0-3]) active=true stage_only_camera_count=0 render_diff=0 covered=(\d+)",x) for x in rows if x.startswith("R53_ORTHO/source")]
  assert len(matches)==4 and all(matches) and {m[1] for m in matches}==set("0123") and all(0<int(m[2])<=113*79 for m in matches)
 else:assert not rows
 return {"tests":len(names),"names":sorted(names),"markers":len(rows),"marker_sha256":D(rows),"raw_sha256":H(raw)}

def official(e):
 assert (e/"official.exit").read_bytes()==b"0\n"
 raw=(e/"official.log").read_bytes();r=json.loads(raw)
 assert r["classification"]=="official_r188_finite_authored_multi_camera_export" and r["revision"]=="188"
 assert r["archiveSha256"]=="6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9"
 assert r["exporterBlob"]=="0e39f51964593a4cc9e7a708b52c4a44cc02fc54" and re.fullmatch(r"[0-9a-f]{64}",r["exporterSha256"])
 assert r["children"]==["Finite ortho","Animated view","Shared A"] and len(r["cases"])==3
 by={x["name"]:x for x in r["cases"]}
 assert set(by)=={"Shared A","Animated view","Finite ortho"} and {x["resource"] for x in by.values()}=={0,1,2}
 for n,eye,local in [("Shared A",[4,1,3],[0,0,2]),("Animated view",[5,1,3],[0,0,3]),("Finite ortho",[4,1,2],[1,0,2])]:
  row=by[n];near(row["eye"],eye);near(row["local"],local)
  if n=="Finite ortho":
   assert row["type"]=="orthographic";p=row["projection"];near([p[k] for k in ("xmag","ymag","znear","zfar")],[2,1.5,0,20])
  else:
   assert row["type"]=="perspective";p=row["projection"];near([p[k] for k in ("aspectRatio","yfov","znear","zfar")],[1.5,0.8,0.125,64])
 return {"sha256":H(raw),"reference":r}

def main():
 p=argparse.ArgumentParser();p.add_argument("--phase",choices=("old","corrected"),required=True);p.add_argument("--dir",type=Path,required=True);p.add_argument("--fixture",type=Path,required=True)
 a=p.parse_args();profiles={}
 for mode in ("debug","release"):
  e=a.dir/mode;legacy=runtime(e/"legacy.log",e/"legacy.exit",LEGACY)
  desired=(missing(e/"desired.jsonl",e/"desired.stderr",e/"desired.exit",a.fixture) if a.phase=="old" else runtime(e/"desired.log",e/"desired.exit",DESIRED))
  profiles[mode]={"legacy":legacy,"desired":desired,"raw":raw_witness(e/"raw",a.phase),"retained":{k:retained(e,k,v) for k,v in RETAINED.items()}}
 assert profiles["debug"]["legacy"]["marker_sha256"]==profiles["release"]["legacy"]["marker_sha256"]
 if a.phase=="corrected":assert profiles["debug"]["desired"]["marker_sha256"]==profiles["release"]["desired"]["marker_sha256"]
 for k in RETAINED:assert profiles["debug"]["retained"][k]["marker_sha256"]==profiles["release"]["retained"][k]["marker_sha256"]
 for n in profiles["debug"]["raw"]["glb"]:
  x,y=(profiles[m]["raw"]["glb"][n] for m in ("debug","release"))
  assert all(x[k]==y[k] for k in ("camera_count","bindings","camera_json","nodes")),n
 print(json.dumps({"classification":"guarded_missing_additive_camera_export" if a.phase=="old" else "authored_camera_exchange_green",
                   "profiles":profiles,"official":official(a.dir),"legacy_marker_digest":D([r for v in LEGACY.values() for r in v]),
                   "desired_expected_marker_digest":D([r for v in DESIRED.values() for r in v])},indent=2,sort_keys=True))
if __name__=="__main__":main()
