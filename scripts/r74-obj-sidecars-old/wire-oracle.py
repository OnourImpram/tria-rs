#!/usr/bin/env python3
"""Pure original R74 OBJ wire, independent analytic stream and exact fixture byte check."""
import argparse,hashlib,json,re
from pathlib import Path
OBJ="""mtllib ../materials/demo.mtl second.mtl absent.mtl
o Plate
v -0.75 -0.5 0.25 1 0 0
v 0.75 -0.5 0.25 0 1 0
v -0.75 0.5 0.25 0 0 1
vt 0.125 0.25
vt 0.75 0.5
vt 0.25 0.875
vn 0 0 1
usemtl Painted
f 1/1/1 2/2/1 3/3/1
o Rail
v -0.75 0.75 0.25 1 1 1
v 0.75 0.75 0.25 1 1 1
usemtl Plain
l 4 5
o Marks
v -0.5 -0.75 0.25 1 1 1
v 0.5 -0.75 0.25 1 1 1
usemtl Plain
p 6 7
"""
MTL="""newmtl Painted
Kd 0.75 0.5 0.25
Ke 0.25 0.125 0.0625
d 1
Pr 0.5
Pm 0
map_Kd -s 2 0.5 1 -o 0.125 0.25 0 ./tile image.tga
map_Ke -o 0.25 0.125 0 emissive Ç.tga
norm -s 1 1 1 normal.tga
"""
SECOND="""newmtl Plain
Kd 0.25 0.5 0.75
Pr 0.5
Pm 0
map_Kd -clamp on not-present.tga
"""
DIFFUSE=[[255,0,0],[0,255,0],[0,0,255],[255,255,255]]
EMISSIVE=[[0,0,0],[64,128,255],[255,64,0],[32,255,128]]
NORMAL=[[128,128,255],[160,128,250],[128,160,250],[96,128,250]]
def sha(b):return hashlib.sha256(b).hexdigest()
def rec(b):return dict(bytes=len(b),sha256=sha(b),hex=b.hex())
def tga(rows):
 # Independent 18-byte TGA header by field offsets; BGR, top-origin, no alpha.
 head=bytearray(18);head[2]=2;head[12:14]=(2).to_bytes(2,"little");head[14:16]=(2).to_bytes(2,"little");head[16]=24;head[17]=32
 return bytes(head)+bytes(x for r,g,b in rows for x in (b,g,r))
def main():
 p=argparse.ArgumentParser();p.add_argument("--repo",type=Path,required=True);a=p.parse_args()
 rust=(a.repo/"crates/tria-wasm/src/models/r74_obj_sidecars_controls.rs").read_text()
 js=(a.repo/"packages/tria-web/test/r74-obj-sidecars.test.mjs").read_text()
 for name,want in (("OBJ",OBJ),("MTL",MTL),("SECOND",SECOND)):
  r=re.findall(rf'pub\(super\) const {name}: &str = ("(?:\\.|[^"\\])*");',rust)
  j=re.findall(rf'const {name}=("(?:\\.|[^"\\])*");',js)
  assert len(r)==len(j)==1 and json.loads(r[0])==json.loads(j[0])==want,name
 for name,want in (("DIFFUSE",DIFFUSE),("EMISSIVE",EMISSIVE),("NORMAL",NORMAL)):
  r=re.findall(rf'pub\(super\) const {name}: \[\[u8; 3\]; 4\] = (\[\[.*?\]\]);',rust)
  j=re.findall(rf'\b{name}=(\[\[.*?\]\])',js)
  assert len(r)==len(j)==1 and json.loads(r[0])==json.loads(j[0])==want,name
 rows=[
 ("../materials/demo.mtl",MTL.encode()),("second.mtl",SECOND.encode()),
 ("./tile image.tga",tga(DIFFUSE)),("emissive Ç.tga",tga(EMISSIVE)),("normal.tga",tga(NORMAL)),("tile image.tga",tga([[0,0,0]]*4))]
 report=dict(classification="pure_original_R74_OBJ_MTL_wire_and_analytic_reference",obj=rec(OBJ.encode()),mtl=rec(MTL.encode()),second=rec(SECOND.encode()),sidecars={n:rec(b) for n,b in rows},
  wireMarker=dict(obj=sha(OBJ.encode()),mtl=sha(MTL.encode()),second=sha(SECOND.encode()),files=[[n,len(b),sha(b)] for n,b in rows]),
  geometry=[dict(name="Plate",kind="Mesh",material="Painted",positions=[-.75,-.5,.25,.75,-.5,.25,-.75,.5,.25],normal=[0,0,1]*3,rawUv=[.125,.25,.75,.5,.25,.875],topLeftUv=[.125,.75,.75,.5,.25,.125],rgb=[1,0,0,0,1,0,0,0,1],indices=[0,1,2]),dict(name="Rail",kind="LineSegments",material="Plain",positions=[-.75,.75,.25,.75,.75,.25],indices=[0,1]),dict(name="Marks",kind="Points",material="Plain",positions=[-.5,-.75,.25,.5,-.75,.25],indices=[0,1])],
  officialLibraries=["../materials/demo.mtl second.mtl absent.mtl"],nativeRequests=["../materials/demo.mtl","./tile image.tga","emissive Ç.tga","normal.tga","second.mtl","absent.mtl"],
  officialMtl={"Painted":{"name":"Painted","kd":[.75,.5,.25],"ke":[.25,.125,.0625],"d":"1","pr":"0.5","pm":"0","map_kd":"-s 2 0.5 1 -o 0.125 0.25 0 ./tile image.tga","map_ke":"-o 0.25 0.125 0 emissive Ç.tga","norm":"-s 1 1 1 normal.tga"},"Plain":{"name":"Plain","kd":[.25,.5,.75],"pr":"0.5","pm":"0","map_kd":"-clamp on not-present.tga"}},
  nativeMapTransforms={"baseColor":{"scale":[2,.5],"offset":[.125,.25]},"emissive":{"scale":[1,1],"offset":[.25,-.125]},"normal":{"scale":[1,1],"offset":[0,0]}},pixels={n:[x for c in pixels for x in (*c,255)] for n,pixels in (("diffuse",DIFFUSE),("emissive",EMISSIVE),("normal",NORMAL))})
 print(json.dumps(report,sort_keys=True,indent=2,ensure_ascii=True))
if __name__=="__main__":main()
