#!/usr/bin/env python3
"""Independent explicit LE wire and semantic reference; no Tria import or execution."""
import argparse,hashlib,json,struct
from pathlib import Path
P=[[-.75,-.5,0],[.75,-.5,0],[.25,.75,0]]
N=[0,0,1]
FILE_UV=[[.125,.75],[.875,.75],[.25,.125]]
RGB=[[1,0,0],[0,1,0],[0,0,1]]
ALPHA=[.25,.5,1]
SCOPE="identity one ordinary indexed Mesh: xyz/unit normals/file-oriented UV/ordered triangles/RGB endpoints; identity Points: xyz/unit normals/RGB endpoints and no faces (r188 omits point UV); no alpha/world/byte/render parity"
def digest(b):return hashlib.sha256(b).hexdigest()
def fnv(b):
 h=0xcbf29ce484222325
 for x in b:h=((h^x)*0x100000001b3)&((1<<64)-1)
 return h
def make(point=False,edited=False):
 prefix=b"ply\nformat binary_little_endian 1.0\ncomment Tria.rs\nelement vertex 3\n"+b"".join(f"property float {k}\n".encode() for k in "x y z nx ny nz s t".split())
 face=b"element face 1\nproperty list uchar uint vertex_indices\n"
 p=[r[:] for r in P]
 if edited:p[1][0]=.625
 return prefix+(b"" if point else face)+b"end_header\n"+b"".join(struct.pack("<8f",*x,*N,*uv) for x,uv in zip(p,FILE_UV))+(b"" if point else struct.pack("<B3I",3,0,1,2))
def main():
 p=argparse.ArgumentParser();p.add_argument("--out",required=True,type=Path);a=p.parse_args()
 a.out.mkdir();rows={}
 for n,point,edited,length,h in [
  ("triangle",False,False,383,"840cfbb74e433c1a3d595f3d0fb980a986b0265529b331642811bbfabf093776"),
  ("point",True,False,315,"0595c08ef32ceb94b7dbe5fbc8927a99e9f882c30a6fc4fbb3897eee1ea0d7f5"),
  ("edited",False,True,383,"f8b327c3c2700d0def02c171cd2b753eb640c43c078985e8d86058fbc619a87d")]:
  b=make(point,edited);assert len(b)==length and digest(b)==h;(a.out/(n+".ply")).write_bytes(b)
  rows[n]=dict(bytes=length,sha256=h,fnv=fnv(b))
 oracle=dict(scope=SCOPE,positions=sum(P,[]),normals=N*3,fileUv=sum(FILE_UV,[]),indices=[0,1,2],rgb=sum(RGB,[]),alpha=ALPHA,wire=rows,
  gold={n:rows[n]["sha256"] for n in rows}|dict(triangleBytes=383,pointBytes=315,coloredBytes=512))
 (a.out/"wire-oracle.json").write_text(json.dumps(oracle,sort_keys=True,indent=2)+"\n");print("exact original triangle383, point315, edited383")
if __name__=="__main__":main()
