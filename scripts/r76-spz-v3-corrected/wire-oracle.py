#!/usr/bin/env python3
"""Independent tiny authored SPZ v3 wire and geometry oracle, no asset downloads."""
from pathlib import Path
import argparse,gzip,hashlib,json,math,struct
POS=[[-.5,-.25,0],[.5,.25,.125]]
SCALE=[[128,144,136],[136,128,144]]
RGB=[[255,128,0],[0,255,128]]
COEFF={(0,1,0):160,(0,5,2):96,(0,11,1):144,(1,0,2):64,(1,1,0):192,(1,8,1):176}
def count(d):return (d+1)**2-1
def coefficient(i,b,c):return COEFF.get((i,b,c),128)
def sha(b):return hashlib.sha256(b).hexdigest()
def bits(v):return struct.pack("<f",v)
def wire(d,aa):
 out=bytearray(struct.pack("<4sIIBBBB",b"NGSP",3,2,d,12,int(aa),0))
 for p in POS:
  for x in p:out.extend(int(x*4096).to_bytes(3,"little",signed=True))
 out.extend(b"\xff\xff");out.extend(bytes(sum(RGB,[])));out.extend(bytes(sum(SCALE,[])));out.extend(struct.pack("<II",0xc0000000,0xc0000000))
 assert len(out)==56
 for i in range(2):
  for b in range(count(d)):
   out.extend(bytes(coefficient(i,b,c) for c in range(3)))
 return bytes(out)
def ply(d):
 props=["x","y","z","f_dc_0","f_dc_1","f_dc_2"]+[f"f_rest_{i}" for i in range(3*count(d))]+["opacity","scale_0","scale_1","scale_2","rot_0","rot_1","rot_2","rot_3"]
 h=("ply\nformat binary_little_endian 1.0\nelement vertex 2\n"+"".join(f"property float {p}\n" for p in props)+"end_header\n").encode()
 dc=[[3.3333333,.013071895,-3.3333333],[-3.3333333,3.3333333,.013071895]];logs=[[-2,-1,-1.5],[-1.5,-2,-1]]
 out=bytearray(h)
 for i in range(2):
  row=POS[i]+dc[i]+[(coefficient(i,b,c)-128)/128 for c in range(3) for b in range(count(d))]+[math.inf]+logs[i]+[1,0,0,0]
  assert len(row)==len(props)
  out.extend(b"".join(bits(v) for v in row))
 return bytes(out)
def expected():
 rs=[];ref=[]
 for d in range(4):
  a,b=wire(d,False),wire(d,True);p=ply(d);rs.append([d,len(a),sha(a),sha(b),sha(p)])
  for aa,raw in ((False,a),(True,b)):
   # r188 computes covariance from identity rotation and independent scales;
   # color is a separate clamped byte representation, not native linear RGB.
   cov=[]
   for s in SCALE:
    x,y,z=[math.exp(q/16-10)**2 for q in s];cov.extend([x,0,0,y,0,z])
   rgba=[]
   for c in RGB:
    rgba.extend([max(0,min(255,round((.5+.2820947917738781*((v/255-.5)/.15))*255))) for v in c]+[255])
   bands={}
   for band in range(1,d+1):
    begin=band*band-1;end=(band+1)**2-1;n=3*(end-begin);stride=((n+3)//4)*4
    bands[str(band)]=sum([[coefficient(i,j,k) for j in range(begin,end) for k in range(3)]+[128]*(stride-n) for i in range(2)],[])
   ref.append(dict(degree=d,antialiased=aa,wireSha256=sha(raw),positions=sum(POS,[]),covariance=cov,rgba=rgba,shPackedBytes=bands))
 return dict(scope="independently authored tiny valid SPZ v3 wire; r188 ordered centers, represented covariance, byte RGB/alpha, packed SH and authored metadata only",wireRows=rs,reference=ref)
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path,required=True);a=p.parse_args();a.out.mkdir(parents=True,exist_ok=False)
 for d in range(4):
  for aa in [False,True]:
   (a.out/f"d{d}-aa{int(aa)}.spz").write_bytes(gzip.compress(wire(d,aa),compresslevel=0,mtime=0))
  (a.out/f"d{d}.ply").write_bytes(ply(d))
 (a.out/"wire-oracle.json").write_text(json.dumps(expected(),sort_keys=True,indent=2)+"\n")
if __name__=="__main__":main()
