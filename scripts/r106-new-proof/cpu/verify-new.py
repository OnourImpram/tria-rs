#!/usr/bin/env python3
from pathlib import Path
import sys,re,struct,hashlib,json
p=Path(sys.argv[1])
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
supp=None
for profile in ('debug','release'):
 d=p/profile
 log=(d/'combined.log').read_text()
 rc=int((d/'exit').read_text())
 hits=re.findall(r'R106_LINE_WORK workers=(\d+) bands=(\d+) steps=(\d+) probes=(\d+)',log)
 assert len(hits)==4,hits
 observed=sorted(tuple(map(int,r)) for r in hits)
 expected=[(1,1,620,0),(2,8,620,130),(8,32,620,516),(17,64,620,1028)]
 assert observed==expected,observed
 assert rc==0 and re.search(r'test result: ok\. 5 passed; 0 failed; 0 ignored;',log)
 assert 'R106_LINE_INTENDED_WORK_ONLY' not in log and 'panicked at' not in log
 assert 'public_raw_and_debug_dispatch_controls ... ok' in log
 assert 'represented_row_intervals_match_exhaustive_indices ... ok' in log
 assert 'non_dyadic_unequal_w_clipped_and_blend_pixels_match_direct ... ok' in log
 assert 'error[E' not in log and 'could not compile' not in log
 files={f.name for f in d.glob('*.bin')}
 expected_files={f'{n}-{k}.bin' for n in (1,2,8,17) for k in ('hdr','depth')}
 assert files==expected_files|{'supplement-hdr.bin','supplement-depth.bin'}
 for n in (1,2,8,17):
  assert (d/f'{n}-hdr.bin').read_bytes()==hdr
  assert (d/f'{n}-depth.bin').read_bytes()==depth
 data=tuple((d/f'supplement-{k}.bin').read_bytes() for k in ('hdr','depth'))
 assert tuple(map(len,data))==(w*h*16,w*h*4)
 assert data[0]!=struct.pack('<4f',0,0,0,1)*(w*h)
 assert data[1]!=struct.pack('<f',1)*(w*h)
 if supp is None:supp=data
 else:assert data==supp
 rows.append(dict(profile=profile,observed=observed,rawFiles=len(files)))
receipt=dict(status='PASS',mode='new',rows=rows,hdrSha256=hashlib.sha256(hdr).hexdigest(),depthSha256=hashlib.sha256(depth).hexdigest(),supplementSha256=[hashlib.sha256(x).hexdigest() for x in supp])
if len(sys.argv)>2:
 import zipfile
 old=Path(sys.argv[2])
 assert hashlib.sha256(old.read_bytes()).hexdigest()=='5e2e20ae36cdab6ccb3c0ee4ba1521c062070689bf0e44227728d42b9a9f2288'
 with zipfile.ZipFile(old) as z:
  assert z.testzip() is None
  for profile in ('debug','release'):
   for n in (1,2,8,17):
    for k in ('hdr','depth'):
     f=f'{profile}/{n}-{k}.bin'
     assert z.read(f)==(p/f).read_bytes(),f
 receipt['exactOldByteJoin']=16
print(json.dumps(receipt,sort_keys=True))
