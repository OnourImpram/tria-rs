#!/usr/bin/env python3
"""Independent authored PCD scalar records/LZF grammar proof, not a product decoder."""
from pathlib import Path
import hashlib, json, struct, sys
H=lambda b:hashlib.sha256(b).hexdigest()
W=lambda *x:struct.pack('<'+'I'*len(x),*x)
F=lambda x:struct.unpack('<I',struct.pack('<f',x))[0]
def fnv(b):
 h=0xcbf29ce484222325
 for v in b:h=((h^v)*0x100000001b3)&0xffffffffffffffff
 return h
def literal(b):
 assert 1<=len(b)<=32
 return bytes([len(b)-1])+b
def literal_stream(b):return b''.join(literal(b[i:i+32]) for i in range(0,len(b),32))
def match(n,d):
 assert 3<=n<=264 and 1<=d<=8192
 a,d=n-2,d-1
 return bytes([(min(a,7)<<5)|(d>>8)])+ (bytes([a-7]) if a>=7 else b'')+bytes([d&255])
def repeats(n,d):
 q,r=divmod(n,264)
 return match(264,d)*q+(match(r,d) if r else b'')
def header(n,fields,types):
 k=len(fields.split())
 return (f'VERSION .7\nFIELDS {fields}\nSIZE {" ".join(["4"]*k)}\nTYPE {types}\nCOUNT {" ".join(["1"]*k)}\nWIDTH {n}\nHEIGHT 1\nPOINTS {n}\nDATA binary_compressed\n').encode()
def frame(h,payload,n,encoded=None):
 return h+W(len(payload) if encoded is None else encoded,n)+payload
POS=[(1.,-2.,3.),(1.,-2.,3.),(-0.,4.,-5.)]
NORMAL=[(0.,0.,1.),(1.,0.,0.),(0.,2.,0.)]
PACK=[0xff0000,0xff00,0xff]
COLORS=[(1.,0.,0.,1.),(0.,1.,0.,1.),(0.,0.,1.,1.)]
ZERO=(0.,0.,0.)
def expected(shape,i):
 if shape=='literal':return POS[i],NORMAL[i],PACK[i],COLORS[i]
 if shape=='overlap':return (1.,0.,0.),ZERO,0,None
 if shape=='window':return (1.,1.,0.),ZERO,0,None
 assert shape=='cap'
 return ZERO,ZERO,0,(0.,0.,0.,1.)
def word_row(shape,i):
 p,n,rgb,_=expected(shape,i)
 if shape=='literal':return [F(p[2]),rgb,F(p[0]),F(n[1]),F(p[1]),F(n[0]),F(n[2])]
 if shape=='cap':return [*map(F,p),*map(F,n),rgb]
 return [F(p[2]),F(p[0]),F(p[1])]
def streams(shape,n):
 out=bytearray()
 for i in range(n):
  p,normal,_,c=expected(shape,i)
  out.extend(W(*map(F,p),*map(F,normal),0,0,i))
  if c is not None:out.extend(W(*map(F,c)))
 return out
def independent_decode(payload,n):
 # A simple bounded independent mathematical replay for original positive fixtures.
 out=bytearray();i=0;max_dist=0;max_match=0
 while i<len(payload):
  control=payload[i];i+=1
  if control<32:
   k=control+1;assert i+k<=len(payload) and len(out)+k<=n
   out.extend(payload[i:i+k]);i+=k
  else:
   k=control>>5
   if k==7:k+=payload[i];i+=1
   k+=2;d=((control&31)*256)+payload[i]+1;i+=1
   assert 1<=d<=min(len(out),8192) and 3<=k<=264 and len(out)+k<=n
   max_dist=max(max_dist,d);max_match=max(max_match,k)
   for _ in range(k):out.append(out[-d])
 assert i==len(payload) and len(out)==n
 return bytes(out),max_dist,max_match
names=('z rgb x normal_y y normal_x normal_z','z x y','x y z normal_x normal_y normal_z rgb')
cols=[word_row('literal',i) for i in range(3)]
literal_raw=b''.join(W(*(row[j] for row in cols)) for j in range(7))
zero4=W(0);one4=W(F(1.))
samples=[
 ('literal-u','literal',3,names[0],'F U F F F F F',literal_stream(literal_raw),literal_raw,'f6aa9bc3b27e9f95e6ad29fbd3a8a83380b59481f8506d71cd19c92f1ba14581',8975977144063311383,3421065933711542486),
 ('literal-f','literal',3,names[0],'F F F F F F F',literal_stream(literal_raw),literal_raw,'b41850d2ba300a166d0e09aef62c9ca81865e40077ec0419c7b826084ba2ed33',7621563642664034568,3421065933711542486),
 ('overlap','overlap',33,names[1],'F F F',literal(b'\0')+match(3,1)+match(128,1)+literal(one4)+match(128,4)+match(132,264),zero4*33+one4*33+zero4*33,'b9ebcc257f77ff8f5a429b4b589a73f5919b5074449aa1d301689d2e47b1288c',16785768237320673642,17574557177413280952),
 ('window','window',2048,names[1],'F F F',literal(b'\0')+repeats(8191,1)+literal(one4)+repeats(8188,4)+repeats(8192,8192),zero4*2048+one4*4096,'29e8f79d78d3617fee97a11e49cda57a8bac02086ef5f9633c103a08b1e14157',12482760209431434395,7913606993954467621),
 ('cap','cap',250000,names[2],'F F F F F F U',literal(b'\0')+repeats(6999999,1),b'\0'*7000000,'2db11e2bdd1c35a197cda42564560e88374d865387bc6547fcc38732465b9be4',75015782241186277,1214115062753314181)
]
if len(sys.argv)!=3 or sys.argv[1] not in ('write','verify'):raise SystemExit('usage: wire-oracle.py write|verify FIXTURE_DIR')
dest=Path(sys.argv[2]);assert dest.is_dir()
rows=[];wires={};headers={};payloads={};raws={}
for name,shape,n,fields,types,encoded,raw,sha,wire_fnv,stream_fnv in samples:
 h=header(n,fields,types); p=frame(h,encoded,len(raw)); assert H(p)==sha and fnv(p)==wire_fnv
 a,d,l=independent_decode(encoded,len(raw));assert a==raw
 if name=='window':assert d==8192 and l==264
 if name=='cap':assert len(a)==7000000 and l==264
 fixture=dest/(name+'.pcd')
 if sys.argv[1]=='write':assert not fixture.exists();fixture.write_bytes(p)
 assert fixture.read_bytes()==p
 expected_stream=streams(shape,n);assert fnv(expected_stream)==stream_fnv
 aos=h.replace(b'DATA binary_compressed\n',b'DATA binary\n')+b''.join(W(*word_row(shape,i)) for i in range(n))
 rows.append(dict(case=name,points=n,bytes=len(p),sha256=sha,headerBytes=len(h),compressedBytes=len(encoded),decodedBytes=len(raw),decodedSha256=H(raw),maxDistance=d,maxMatch=l,wireFnv=wire_fnv,streamBytes=len(expected_stream),streamFnv=stream_fnv,streamSha256=H(expected_stream),aosBytes=len(aos),aosSha256=H(aos),aosFnv=fnv(aos)))
 if name!='cap':
  positions=b''.join(W(*map(F,expected(shape,i)[0])) for i in range(n))
  normals=b''.join(W(*map(F,expected(shape,i)[1])) for i in range(n)) if shape=='literal' else None
  colors=b''.join(W(*map(F,expected(shape,i)[3][:3])) for i in range(n)) if shape=='literal' else None
  def meta(b):return None if b is None else dict(bytes=len(b),sha256=H(b))
  rows[-1]['referenceAttributes']=dict(position=meta(positions),normal=meta(normals),color=meta(colors))
 wires[name]=p;headers[name]=h;payloads[name]=encoded;raws[name]=raw
# Exact independently authored malformed rows: complete negative fixtures are safe and bounded.
negative={}
def add(n,b):
 assert n not in negative;negative[n]=dict(case=n,bytes=len(b),wireFnv=fnv(b),sha256=H(b))
h=headers['literal-u'];a=wires['literal-u'];p=payloads['literal-u'];raw=raws['literal-u'];hb=len(h)
for cut in range(8):add(f'prefix-{cut}',a[:hb+cut])
for name,cl,ul in [('encoded-zero-mismatch',0,84),('encoded-max',0xffffffff,84),('decoded-zero',87,0),('decoded-short',87,83),('decoded-long',87,85),('decoded-max',87,0xffffffff)]:
 add(name,frame(h,p,ul,cl))
add('encoded-empty',frame(h,b'',84))
add('encoded-short',a[:-1]);add('encoded-trailing',a+b'\0')
one=header(1,'z x y','F F F')
grammar=[
 ('literal-truncated',bytes([3,0,0])),
 ('literal-overrun',bytes([12])+bytes(13)),
 ('backref-no-history',bytes([0x20,0])),
 ('backref-too-far',bytes([0,0,0x20,1])),
 ('backref-window-no-history',bytes([0,0,0x3f,255])),
 ('short-offset-missing',bytes([0,0,0x20])),
 ('extended-length-missing',bytes([0,0,0xe0])),
 ('extended-offset-missing',bytes([0,0,0xe0,0])),
 ('backref-output-overrun',bytes([0,0,0xe0,3,0])),
 ('underfill',bytes([0,0,0x20,0])),
 ('full-plus-token',bytes([0,0,0xe0,2,0,0,0])),
 ('nonfinite-position',literal(W(0x7fc00000,0,0))),
 ('infinite-position',literal(W(0,0x7f800000,0)))
]
for n,b in grammar:add(n,frame(one,b,12))
for n,hi,offset,word in [('nonfinite-normal',h,36,0x7f800000),('rgb-high-byte-u',h,12,0xffff0000),('rgb-high-byte-f',headers['literal-f'],12,0xffff0000)]:
 x=bytearray(raw);x[offset:offset+4]=W(word);add(n,frame(hi,literal_stream(x),84))
for n,needle,repl in [('unknown-field',b'FIELDS z rgb x normal_y y normal_x normal_z',b'FIELDS z label x normal_y y normal_x normal_z'),('duplicate-field',b'FIELDS z rgb x normal_y y normal_x normal_z',b'FIELDS z rgb x normal_y y z normal_z'),('organized',b'HEIGHT 1',b'HEIGHT 2'),('width-mismatch',b'WIDTH 3',b'WIDTH 4'),('nonidentity-viewpoint',b'DATA binary_compressed',b'VIEWPOINT 1 0 0 1 0 0 0\nDATA binary_compressed'),('wrong-count',b'COUNT 1 1 1 1 1 1 1',b'COUNT 1 1 1 2 1 1 1')]:
 assert h.count(needle)==1;add(n,h.replace(needle,repl)+a[hb:])
partial=raw[:60]+raw[72:];assert len(partial)==72
add('partial-normal',frame(header(3,'z rgb x normal_y y normal_z','F U F F F F'),literal_stream(partial),72))
cap=wires['cap'];ch=headers['cap'];cv=ch.replace(b'WIDTH 250000',b'WIDTH 250001').replace(b'POINTS 250000',b'POINTS 250001')
add('point-cap-plus-one',cv+cap[len(ch):])
add('decoded-cap-plus-one',frame(ch,payloads['cap'],7000001))
pad=b'#'+b' '*(16384-len(h)-1)+b'\n';assert len(pad)+len(h)==16385;add('header-cap-plus-one',pad+a)
add('file-cap-plus-one',a+b'\0'*(8*1024*1024+1-len(a)))
out=dict(scope='Independent original wire and analytic field-major stored-stream oracle, not product/native runtime',positive=rows,negative=list(negative.values()))
print(json.dumps(out,indent=2,sort_keys=True))
