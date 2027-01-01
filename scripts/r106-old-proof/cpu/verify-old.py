#!/usr/bin/env python3
from pathlib import Path
import sys,re,struct,hashlib,json
p=Path(sys.argv[1]); mode=sys.argv[2] if len(sys.argv)>2 else 'old'
w,h=128,512
hdr=bytearray(struct.pack('<4f',0,0,0,1)*(w*h))
depth=bytearray(struct.pack('<f',1)*(w*h))
def dep(x,y,z): struct.pack_into('<f',depth,4*(y*w+x),z)
def pix(x,y,c=(1,1,1,1)): struct.pack_into('<4f',hdr,16*(y*w+x),*c)
for y in (420,430):
 for x in range(w): dep(x,y,.25)
for y in (1,9,65,509,400,420,430):
 for x in range(16,81):
  pix(x,y)
  if y not in (420,430): dep(x,y,.5)
for s in range(65):
 for y in (128+s,256+s):
  pix(32+s,y);dep(32+s,y,.25)
pix(10,210,(.5,0,0,1))
for s in range(33): pix(48+s,440);dep(48+s,440,s/64)
rows=[]
for profile in ('debug','release'):
 d=p/profile
 log=(d/'combined.log').read_text()
 rc=int((d/'exit').read_text())
 hits=re.findall(r'R106_LINE_WORK workers=(\d+) bands=(\d+) steps=(\d+) probes=(\d+)',log)
 assert len(hits)==4,hits
 observed=sorted(tuple(map(int,r)) for r in hits)
 expected=[(1,1,620,0),(2,8,4960,0),(8,32,19840,0),(17,64,39680,0)]
 assert mode=='old',mode
 assert observed==expected,observed
 assert rc==101 and re.search(r'test result: FAILED\. 2 passed; 1 failed; 0 ignored;',log)
 assert len(re.findall(r'R106_LINE_INTENDED_WORK_ONLY',log))==1
 assert len(re.findall(r"panicked at",log))==1
 assert 'public_raw_and_debug_dispatch_controls ... ok' in log
 assert 'single_band_literal_controls' in log
 assert 'error[E' not in log and 'could not compile' not in log
 files={f.name for f in d.glob('*.bin')}
 assert files=={f'{n}-{k}.bin' for n in (1,2,8,17) for k in ('hdr','depth')}
 for n in (1,2,8,17):
  assert (d/f'{n}-hdr.bin').read_bytes()==hdr
  assert (d/f'{n}-depth.bin').read_bytes()==depth
 rows.append(dict(profile=profile,observed=observed,rawFiles=len(files)))
print(json.dumps(dict(status='PASS',mode=mode,rows=rows,hdrSha256=hashlib.sha256(hdr).hexdigest(),depthSha256=hashlib.sha256(depth).hexdigest()),sort_keys=True))
