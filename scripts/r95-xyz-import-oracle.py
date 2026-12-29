#!/usr/bin/env python3
"""Independent authored R95 XYZ test inputs and wire oracles; no product import."""
from pathlib import Path
import hashlib,json,struct,sys
P=[[-1.,0.,.5],[1.,-0.,.25],[-1.,0.,.5],[.25,.75,-.5],[.5,-.5,.125]]
R=["-1 0 5e-1","+1 -.0 .25","-1 0 0.5",".25 +.75 -.5","+.5 -5e-1 1.25e-1"]
ENDS=[[255,0,0],[0,255,0],[0,0,255],[255,255,0],[255,0,255]]
MID=[[12,64,128],[1,7,250],[0,255,32],[100,200,33],[17,255,0]]
CAP=8*1024*1024
ERR={"bytes":"XYZ source byte limit exceeded","line":"XYZ physical line exceeds 4096 bytes","ascii":"XYZ input must be ASCII text with LF or CRLF","shape":"XYZ requires uniform rows of 3 or 6 fields","position":"XYZ position must be a finite decimal f32","rgb":"XYZ RGB must be unsigned decimal bytes","points":"XYZ requires 1 to 250000 points"}
def f32(a):return struct.pack('<'+'f'*len(a),*a)
def u32(a):return struct.pack('<'+'I'*len(a),*a)
def rgb24(c):return (c[0]<<16)|(c[1]<<8)|c[2]
def fnv(b):
 h=0xcbf29ce484222325
 for x in b:h=((h^x)*0x100000001b3)&0xffffffffffffffff
 return f'{h:016x}'
def pair(b):return dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),fnv=fnv(b))
def record(b):return {**pair(b),"hex":b.hex()}
def xyz(rgb):
 rows=[r+((" "+" ".join(f"{x:03d}" if i==0 else str(x) for x in rgb[i])) if rgb is not None else "")for i,r in enumerate(R)]
 return (" \t# ordinary local cloud\r\n \t\r\n "+rows[0]+"\r\n"+rows[1]+"\t \n"+rows[2]+"\n"+rows[3]+"\r\n"+rows[4]).encode('ascii')
def pcd(rgb):
 fields='x y z normal_x normal_y normal_z'+(' rgb' if rgb is not None else '')
 n=7 if rgb is not None else 6
 h=("# Tria.rs\nVERSION .7\nFIELDS "+fields+"\nSIZE "+" ".join(['4']*n)+"\nTYPE "+" ".join(['F']*6+(['U']if rgb is not None else []))+"\nCOUNT "+" ".join(['1']*n)+"\nWIDTH 5\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS 5\nDATA binary\n").encode()
 return h+b''.join(f32(row+[0.]*3)+(u32([rgb24(rgb[i])])if rgb is not None else b'')for i,row in enumerate(P))
def pkt(rgba=None):
 return u32([1,2,5,5,4 if rgba is not None else 0])+f32(sum(P,[]))+f32([0.]*25)+(f32(sum(rgba,[]))if rgba is not None else b'')+u32(list(range(5)))
def linear(x):
 x=x/255
 return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
def padding(n):
 b=bytearray(b'0 0 -0\n')
 while n-len(b)>=4097:b.extend(b'#'+b'x'*4095+b'\n')
 r=n-len(b)
 if r:b.extend(b'#'+b'x'*(r-1))
 assert len(b)==n
 return bytes(b)
def build():
 cases=[
 ('empty',b'','points'),('comments',b' \t# comment\r\n\t\n','points'),
 ('bare-cr',b'0 0 0\r1 0 0','ascii'),('final-cr',b'0 0 0\r','ascii'),
 ('comment-cr',b'# a\rb\n0 0 0','ascii'),('bom',b'\xef\xbb\xbf0 0 0','ascii'),
 ('nul',b'0 0 \x00','ascii'),('comment-nul',b'# x\x00\n0 0 0','ascii'),
 ('formfeed',b'0\x0c0 0','ascii'),('vertical-tab',b'0\x0b0 0','ascii'),
 ('delete',b'# x\x7f\n0 0 0','ascii'),('utf8-comment',b'# \xc3\xa9\n0 0 0','ascii'),
 ('invalid-utf8',b'0 0 \xff','ascii'),('short',b'0 0','shape'),
 ('extra',b'0 0 0 1','shape'),('alpha',b'0 0 0 1 2 3 4','shape'),
 ('mixed-forward',b'0 0 0\n1 2 3 0 0 0','shape'),('mixed-reverse',b'0 0 0 0 0 0\n1 2 3','shape'),
 ('inline',b'0 0 0 # tail','shape'),('header',b'XYZRGB\n0 0 0','shape'),
 ('nan',b'NaN 0 0','position'),('inf',b'0 inf 0','position'),('overflow',b'0 0 1e999','position'),
 ('hex',b'0x1 0 0','position'),('underscore',b'1_0 0 0','position'),('exponent',b'1e+ 0 0','position'),
 ('comma',b'1,0 0 0','position'),('dot',b'. 0 0','position'),('late',b'0 0 0\n1 1 1\n! 0 0','position'),
 ('rgb-negative',b'0 0 0 -1 0 0','rgb'),('rgb-plus',b'0 0 0 +1 0 0','rgb'),
 ('rgb-fraction',b'0 0 0 1.0 0 0','rgb'),('rgb-exp',b'0 0 0 1e1 0 0','rgb'),
 ('rgb-over',b'0 0 0 256 0 0','rgb'),('rgb-malformed',b'0 0 0 00x 0 0','rgb'),
 ('rgb-huge',b'0 0 0 99999999999999999999 0 0','rgb')]
 plain=xyz(None);end=xyz(ENDS);mid=xyz(MID)
 ply=("ply\nformat ascii 1.0\nelement vertex 5\nproperty float x\nproperty float y\nproperty float z\nend_header\n"+'\n'.join(R)+'\n').encode()
 one=b"0 0 -0\n"
 limits={'singleton':record(one),'comment4096':pair(b'#'+b'x'*4095+b'\r\n'+one),'comment4097':pair(b'#'+b'x'*4096+b'\r\n'+one),'data4096':pair(b'0 0 -0'+b' '*(4096-6)),'data4097':pair(b'0 0 -0'+b' '*(4097-6)),'250000':pair(one*250000),'250001':pair(one*250001)}
 for n in [CAP-1,CAP,CAP+1]:limits[str(n)]=pair(padding(n))
 positives={}
 for name,w,c in [('plain',plain,None),('endpoints',end,ENDS),('midtones',mid,MID)]:
  positives[name]={'xyz':record(w),'pcd':record(pcd(c)),'positions':f32(sum(P,[])).hex(),'rgb':c,'linearMathematical':None if c is None else [[linear(v)for v in rgb]for rgb in c]}
 positives['plain']['packet']=record(pkt());positives['endpoints']['packet']=record(pkt([[float(v!=0)for v in rgb]+[1.]for rgb in ENDS]))
 return dict(schema='r95-xyz-import-authored-oracle-v1',positions=P,positives=positives,ply=record(ply),denials=[dict(name=n,wire=record(b),error=ERR[k])for n,b,k in cases],errors=ERR,limits=limits,officialMidtoneTolerance=2e-7)
if __name__=='__main__':
 print(json.dumps(build(),sort_keys=True,indent=2,allow_nan=False))
