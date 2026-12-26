#!/usr/bin/env python3
"""Independent original PLY binary wires and ordered expected streams; no renderer/runtime."""
import argparse,ast,hashlib,json,re,struct
from pathlib import Path
def h(b):return hashlib.sha256(b).hexdigest()
def need(b,m):
 if not b:raise ValueError(m)
POS=[[-.75,-.5,0],[.75,-.5,0],[-.25,.75,0]];RAW_UV=[[.125,.25],[.75,.5],[.25,.875]]
TOP_UV=[[u,1-v] for u,v in RAW_UV];NORMAL=[0,0,1];RGB=[[255,0,0],[0,255,0],[0,0,255]];RGBA=[[1,0,0,1],[0,1,0,1],[0,0,1,1]]
TRI=[0,1,2];EDGES=[0,1,1,2,1,0,0,1]
ASCII=b"-0.75 -0.5 0 0 0 1 0.125 0.25 255 0 0\n0.75 -0.5 0 0 0 1 0.75 0.5 0 255 0\n-0.25 0.75 0 0 0 1 0.25 0.875 0 0 255\n"
SEAM=b"ply\nformat ascii 1.0\nelement vertex 4\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nelement face 2\nproperty list uchar int vertex_indices\nproperty list uchar float texcoord\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\nend_header\n-0.75 -0.5 0 0 0 1\n0.75 -0.5 0 0 0 1\n0.75 0.5 0 0 0 1\n-0.75 0.5 0 0 0 1\n3 0 1 2 6 0 0 1 0 1 1 255 0 0 255\n3 0 2 3 6 0.25 0 1 1 0 1 0 255 0 128\n"
SPLAT=b"ply\nformat ascii 1.0\nelement vertex 1\nproperty float x\nproperty float y\nproperty float z\nproperty float f_dc_0\nproperty float f_dc_1\nproperty float f_dc_2\nproperty float opacity\nproperty float scale_0\nproperty float scale_1\nproperty float scale_2\nproperty float rot_0\nproperty float rot_1\nproperty float rot_2\nproperty float rot_3\nend_header\n0 0 0 0 0 0 1 -2 -2 -2 1 0 0 0\n"
STL=b"solid prior\nfacet normal 0 0 1\nouter loop\nvertex -0.75 -0.5 0\nvertex 0.75 -0.5 0\nvertex -0.25 0.75 0\nendloop\nendfacet\nendsolid prior\n"
def wire(enc,mode,alias=True):
 header=['ply','format '+{'ascii':'ascii','le':'binary_little_endian','be':'binary_big_endian'}[enc]+' 1.0','element vertex 3']
 header+=['property float '+n for n in ('px py pz normalx normaly normalz tx ty' if alias else 'x y z nx ny nz u v').split()]
 header+=['property uchar '+n for n in ('diffuse_r diffuse_g diffuse_b' if alias else 'red green blue').split()]
 if mode=='triangles':header+=['element face 1','property list uchar int vertex_indices']
 if mode=='lines':header+=['element edge 4','property int vertex1','property int vertex2']
 prefix=('\n'.join(header+['end_header',''])).encode()
 if enc=='ascii':return prefix+ASCII+{'triangles':b'3 0 1 2\n','lines':b'0 1\n1 2\n1 0\n0 1\n','points':b''}[mode]
 endian='<' if enc=='le' else '>'
 body=b''.join(struct.pack(endian+'8f3B',*p,*NORMAL,*uv,*c) for p,uv,c in zip(POS,RAW_UV,RGB))
 if mode=='triangles':body+=b'\x03'+struct.pack(endian+'3i',*TRI)
 if mode=='lines':body+=struct.pack(endian+'8i',*EDGES)
 return prefix+body
def array(text,name):
 m=re.search(r'\b'+re.escape(name)+r'\s*(?::[^=\n]+)?\s*=\s*(\[)',text);need(m is not None,name)
 start=m.start(1);depth=0
 for i,c in enumerate(text[start:],start):
  if c=='[':depth+=1
  if c==']':
   depth-=1
   if depth==0:return ast.literal_eval(text[start:i+1])
 raise ValueError(name)
def rust_bytes(text,name):
 m=re.search(r'\b'+name+r'\s*:\s*&\[u8\]\s*=\s*(b"(?:\\.|[^"\\])*")',text);need(m is not None,name);return ast.literal_eval(m[1])
def js_bytes(text,name):
 m=re.search(r'\b'+name+r'\s*=\s*Buffer.from\(("(?:\\.|[^"\\])*")\)',text);need(m is not None,name);return json.loads(m[1]).encode()
def main():
 p=argparse.ArgumentParser();p.add_argument('--repo',type=Path,required=True);a=p.parse_args();r=a.repo
 rust=(r/'crates/tria-wasm/src/geometry/r75_ply_controls.rs').read_text();js=(r/'packages/tria-web/test/r75-ply-geometry.test.mjs').read_text();budget=(r/'crates/tria-geometry/tests/r75_ply_bounded.rs').read_text()
 for name,val in [('POS',POS),('RAW_UV',RAW_UV),('UV',TOP_UV),('RGB',RGB),('RGBA',RGBA),('TRI',TRI),('EDGE',EDGES)]:need(array(rust,name)==array(js,name)==val,'exact authored array '+name)
 for rn,jn,b in [('SEAM','SEAM',SEAM),('SPAT','SPLAT',SPLAT),('STL','STL',STL)]:need(rust_bytes(rust,rn)==js_bytes(js,jn)==b,'exact authored bytes '+rn)
 need(rust_bytes(budget,'SEAM')==SEAM,'same bounded combined seam')
 need('b"'+ASCII.decode().replace('\n','\\n')+'"' in rust and json.dumps(ASCII.decode()) in js,'exact ASCII body both')
 cases=[]
 def add(enc,mode,b):
  cases.append(dict(encoding=enc,mode=mode,hex=b.hex(),bytes=len(b),sha256=h(b)))
 for enc in ('ascii','le','be'):
  for mode in ('triangles','lines','points'):add(enc,mode,wire(enc,mode))
 add('canonical','triangles',wire('ascii','triangles',False));add('seam','triangles',SEAM)
 out=dict(classification='pure_R75_original_PLY_wire_and_analytic_controls',cases=cases,wireMarker=[[x['encoding'],x['mode'],x['bytes'],x['sha256']] for x in cases],positions=POS,normals=[NORMAL]*3,rawUV=RAW_UV,nativeUV=TOP_UV,rgb=RGB,rgba=RGBA,triangleIndices=TRI,edgeIndices=EDGES,gaussian=dict(bytes=len(SPLAT),sha256=h(SPLAT)),stl=dict(bytes=len(STL),sha256=h(STL)),seam=dict(vertices=6,indices=[0,1,2,4,5,3],scalarReads=54,sourceVertices=4),budgetTriangle=dict(scalarReads=13,indices=3,vertices=3))
 print(json.dumps(out,sort_keys=True,indent=2,ensure_ascii=False))
if __name__=='__main__':main()
