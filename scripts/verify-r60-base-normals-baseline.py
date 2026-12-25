#!/usr/bin/env python3
"""Frozen R60 old positive and missing additive-method baseline guard.
No actual R60 run yet. Requires genuine raw logs/JSON/exits/files after approval.
"""
import hashlib,json,math,pathlib,re,struct,sys
p=pathlib.Path(sys.argv[1])
H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H("\n".join(sorted(rows)).encode())
summary=r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
fword=lambda x:struct.unpack("<I",struct.pack("<f",x))[0]
shared=list(map(fword,[0.,2/math.sqrt(5),1/math.sqrt(5)]))
second=list(map(fword,[0.,4/math.sqrt(17),1/math.sqrt(17)]))
first=list(map(fword,[0.,0.,1.]))
used=[shared,shared,first,second]
flat=[first]*3+[second]*3
geom_expected=[
 "R60_LEGACY_BASE base_only_documented=true manual_rich_copy=true source_exact=true queries_exact=true",
 "R60_LEGACY_CORNERS expansion=true independent_faces=true attributes_exact=true",
 *[f"R60_LEGACY_SCALE scale_bits={fword(scale):08x} generated_exact=true unused_zero=true" for scale in (2.**-60,1.,2.**60)]
]
def fnv(b):
 h=0xcbf29ce484222325
 for x in b:h=((h^x)*0x100000001b3)&((1<<64)-1)
 return f"{h:016x}"
receipt={}
for profile in ("debug","release"):
 row={}
 for pkg,count,legacy_count in (("geometry",7,3),("render",1,1)):
  prefix=f"{profile}-{pkg}"
  s=(p/f"{prefix}-legacy.log").read_text()
  assert (p/f"{prefix}-legacy.exit").read_text().strip()=="0"
  assert re.findall(summary,s)==[("ok",str(legacy_count),"0","0","0","0")]
  markers=re.findall(r"R60_[^\r\n]+",s)
  if pkg=="geometry":
   words=[m for m in markers if m.startswith("R60_NORMAL_WORDS ")]
   flats=[m for m in markers if m.startswith("R60_NORMAL_FLAT_WORDS ")]
   assert len(words)==len(flats)==1
   assert json.loads(words[0].removeprefix("R60_NORMAL_WORDS "))==used
   assert json.loads(flats[0].removeprefix("R60_NORMAL_FLAT_WORDS "))==flat
   assert sorted(m for m in markers if m not in words+flats)==sorted(geom_expected)
   assert len(markers)==7
  else:
   assert len(markers)==2 and "R60_LEGACY_NORMAL_RENDER explicit_manual=true" in markers
   m=[x for x in markers if x.startswith("R60_NORMAL_RENDER ")]
   assert len(m)==1
   q=re.fullmatch(r"R60_NORMAL_RENDER covered=(\d+) changed=(\d+) rgba_reference_exact=true depth_exact=true worker_exact=true picks_exact=true source_exact=true rgba=([0-9a-f]{16}) depth=([0-9a-f]{16})",m[0])
   assert q and min(int(q[1]),int(q[2]))>100
   rgba=(p/f"{profile}-raw"/"r60-smooth-normal.rgba").read_bytes()
   depth=(p/f"{profile}-raw"/"r60-smooth-normal.depth-f32le").read_bytes()
   assert len(rgba)==len(depth)==129*97*4 and rgba[3::4]==bytes([255])*(129*97)
   assert fnv(rgba)==q[3] and fnv(depth)==q[4]
   d=struct.unpack("<"+"f"*(129*97),depth)
   assert all(math.isfinite(v) and 0.<=v<=1. for v in d)
   assert sum(v<1. for v in d)==int(q[1])
   assert all(rgba[i*4:i*4+4]==bytes([0,0,0,255]) for i,v in enumerate(d) if v==1.)
   row["raw"]={"rgba_sha256":H(rgba),"depth_sha256":H(depth),"covered":int(q[1]),"authored_changed":int(q[2])}
  assert (p/f"{prefix}-missing.exit").read_text().strip()=="101"
  records=[json.loads(l) for l in (p/f"{prefix}-missing.jsonl").read_text().splitlines() if l.strip()]
  messages=[x for x in records if x.get("reason")=="compiler-message" and x["message"]["level"]=="error"]
  assert all(x.get("target",{}).get("name")=="r60_base_normals" for x in messages)
  errors=[x["message"] for x in messages]
  terminal=[x for x in errors if x["code"] is None and re.fullmatch(r"aborting due to \d+ previous errors?",x["message"]) and not x["spans"]]
  assert len(terminal)<=1
  errors=[x for x in errors if x not in terminal]
  assert len(errors)==count,(profile,pkg,len(errors),[x["message"] for x in errors])
  if terminal:assert int(re.search(r"\d+",terminal[0]["message"])[0])==len(errors)
  for x in errors:
   assert x["code"] and x["code"]["code"]=="E0599" and "no method named `recomputed_smooth_normals` found" in x["message"]
   assert any(y["is_primary"] and y["file_name"]==f"crates/tria-{pkg}/tests/r60_base_normals.rs" for y in x["spans"])
  assert [x["success"] for x in records if x.get("reason")=="build-finished"]==[False]
  row[pkg]={"legacy_pass":legacy_count,"markers":sorted(markers),"marker_sha_no_lf":D(markers),"expected_E0599":count,"missing_exit":101}
 receipt[profile]=row
assert receipt["debug"]==receipt["release"]
print(json.dumps({"classification":"additive_missing_checked_base_normal_API_existing_legacy_manual_positives","profiles":receipt},indent=2,sort_keys=True))
