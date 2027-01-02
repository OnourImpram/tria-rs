#!/usr/bin/env python3
"""Independent genuine raw proof. Never starts a browser or fabricates a receipt."""
import hashlib,json,pathlib,struct,subprocess,sys,zlib
h=lambda b:hashlib.sha256(b).hexdigest()
m=lambda b:{'bytes':len(b),'sha256':h(b)}
root,html,binding,d=map(lambda s:pathlib.Path(s).resolve(),sys.argv[1:5]);phase=sys.argv[5];assert phase in ('old','new')
def read(p):
 assert p.is_file() and p.resolve()==p and not p.is_symlink();return p.read_bytes()
def load(p):return json.loads(read(p))
def spans(b):
 pairs=[('scenes',b'const SCENES = [',b'// Exact scene-builder file'),('state',b'let t = 0, yaw =',b'const forcedCpu ='),('replacement',b'function resetCamera() {',b'function resetGpuCanvas() {'),('render',b'function renderFrame() {',b'function tick(now) {'),('shot-handler',b"$('shot').onclick =",b"$('play').onclick =")]
 ans={}
 for n,a,z in pairs:
  assert b.count(a)==b.count(z)==1 and b.index(a)<b.index(z);ans[n]=h(b[b.index(a):b.index(z)])
 return ans
template=read(root/'apps/studio/index.html');built=read(html);assert spans(template)==spans(built)
if phase=='old':assert h(template)=='079229b3542a9a4ee5e6cd0d53ef9da58b1d11350220673ed355684f5a544c47'
source={'template':m(template),'studio':m(built),'segments':spans(template)}
sys.path.insert(0,str(root/'scripts'))
from artifact_inputs import input_snapshot,verify_binding
from package import STUDIO,validate_studio
names=set(subprocess.check_output(['git','-C',str(root),'ls-files','-z']).decode().rstrip('\0').split('\0'));record=load(binding)
assert record['mode']=='fresh_build' and record['inputs']==input_snapshot(root,names,'studio')
verify_binding(root,names,'studio',record,{STUDIO:html});assert record['embedded_wasm_sha256']==validate_studio(html)
assert all(h(read(root/n))==v for n,v in record['inputs']['files'].items())
r=load(d/'receipt.json');assert r['schema']=='tria-r112-studio-png-browser-v1' and r['phase']==phase and r['source']==source
assert r['browser']=='151.0.7922.34' and r['playwright']=='1.62.1'
assert r['signals']=={k:[] for k in ('pageErrors','consoleErrors','external','requestFailed','http')}
assert r['scope']=='trusted page clicks; controlled app RAF scheduling; actual CPU/WASM and genuine PNG download; no GPU or OS claim'
def frame(n,f):
 a=read(d/(n+'.rgba'));assert f['rgba']=={'file':n+'.rgba',**m(a)}
 s=f['state'];assert len(a)==s['width']*s['height']*4 and s['width']>0 and s['height']>0 and set(a[3::4])=={255}
 assert any(a[i:i+4]!=a[:4] for i in range(4,len(a),4))
 assert s['visible'] is True and s['backend']=='CPU · Rust/WASM' and s['playing'] is False and s['renderedScene']==str(s['mode'])
 return s,a
a,initial=frame('initial',r['first']);b,replacement=frame('replacement',r['replacement']);c,healthy=frame('healthy-frame',r['final'])
assert a['mode']==0 and b['mode']==c['mode']==1 and a['exhibit']!=b['exhibit']==c['exhibit']
assert initial!=replacement==healthy and b['renderSerial']>a['renderSerial'] and c['renderSerial']>b['renderSerial']
assert len({s['href'] for s in (a,b,c)})==len({s['timeOrigin'] for s in (a,b,c)})==1
held,req,switched=(r[k] for k in ('held','requested','switched'))
assert held['held']==req['held']==switched['held']==1
assert held['mode']==req['mode']==0 and switched['mode']==1 and req['exhibit']==a['exhibit']!=switched['exhibit']==b['exhibit']
assert held['renderSerial']==req['renderSerial']==switched['renderSerial']==a['renderSerial']
assert req['encodes']==switched['encodes']==0
assert r['events']['clicks']==[{'trusted':True,'id':'shot','index':-1,'mode':0},{'trusted':True,'id':'','index':1,'mode':1},{'trusted':True,'id':'shot','index':-1,'mode':1}]
assert len(r['events']['encodes'])==(2 if phase=='old' else 1)
assert all(e['canvas']=='cpu' and e['mode']==1 and e['type']=='image/png' for e in r['events']['encodes'])
assert b['encodes']==(1 if phase=='old' else 0) and c['encodes']==b['encodes']+1
# Decode actual browser-written PNG losslessly without any image libraries.
# Browser CPU canvas outputs 8-bit RGB/RGBA non-interlaced PNG.
def rgba_png(b):
 assert b[:8]==b'\x89PNG\r\n\x1a\n'
 off=8;chunks=[];header=None;end=False
 while off<len(b):
  n=struct.unpack('>I',b[off:off+4])[0];k=b[off+4:off+8];v=b[off+8:off+8+n];crc=struct.unpack('>I',b[off+8+n:off+12+n])[0];assert zlib.crc32(k+v)&0xffffffff==crc
  off+=12+n
  if k==b'IHDR':assert header is None;header=struct.unpack('>IIBBBBB',v)
  if k==b'IDAT':chunks.append(v)
  if k==b'IEND':assert not v and off==len(b);end=True;break
 assert end and header and chunks
 w,ht,depth,kind,comp,filt,interlace=header;assert depth==8 and kind in (2,6) and comp==filt==interlace==0
 stride=w*(4 if kind==6 else 3);bpp=4 if kind==6 else 3;raw=zlib.decompress(b''.join(chunks));assert len(raw)==ht*(stride+1)
 prev=bytearray(stride);out=bytearray()
 for y in range(ht):
  ft=raw[y*(stride+1)];assert ft in range(5);row=bytearray(raw[y*(stride+1)+1:(y+1)*(stride+1)])
  for i,x in enumerate(row):
   a=row[i-bpp] if i>=bpp else 0;b0=prev[i];c0=prev[i-bpp] if i>=bpp else 0
   if ft==1:k=a
   elif ft==2:k=b0
   elif ft==3:k=(a+b0)//2
   elif ft==4:
    q=a+b0-c0;pa,pb,pc=abs(q-a),abs(q-b0),abs(q-c0);k=a if pa<=pb and pa<=pc else b0 if pb<=pc else c0
   else:k=0
   row[i]=(x+k)&255
  prev=row
  if kind==6:out+=row
  else:
   for i in range(0,len(row),3):out+=row[i:i+3]+b'\xff'
 return w,ht,bytes(out)
def download(n,o,expected,state):
 b=read(d/(n+'.png'));assert o=={'filename':'Tria-Studio-physical-pbr-matrix.png','file':n+'.png',**m(b)}
 w,ht,raw=rgba_png(b);assert (w,ht)==(state['width'],state['height']) and raw==expected;return b
good=download('healthy',r['healthy'],healthy,c)
expected={'receipt.json','initial.rgba','replacement.rgba','healthy-frame.rgba','healthy.png'}
if phase=='old':assert download('stale',r['stale'],replacement,b)==good;expected.add('stale.png')
else:assert r['stale'] is None
assert {p.name for p in d.iterdir()}==expected
print(json.dumps({'schema':'tria-r112-studio-png-independent-v1','phase':phase,'source':source,'binding':m(read(binding)),'compilerInputs':len(record['inputs']['files']),'compilerInputSha256':record['inputs']['sha256'],'oldRed':int(phase=='old'),'fixed':int(phase=='new'),'healthy':1,'rawFiles':len(expected),'scope':r['scope']},indent=2,sort_keys=True))
