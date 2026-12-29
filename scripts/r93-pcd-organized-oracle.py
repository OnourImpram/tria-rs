#!/usr/bin/env python3
"""Independent authored ordinary organized PCD wire and expected output fixtures."""
import hashlib,json,struct
from pathlib import Path
FACES=[
([-1.,0.,.5],[0.,0.,1.],0xff0000),
([1.,-0.,.25],[0.,1.,0.],0x00ff00),
([-1.,0.,.5],[1.,0.,0.],0x0000ff),
([.25,.75,-.5],[-1.,0.,0.],0xffffff),
([.5,-.5,.125],[0.,-1.,0.],0xffff00),
([-.25,.625,-.25],[0.,0.,-1.],0x00ffff)]
ASCII=(
"16711680 0.5 0.0 -1.0 1.0 0.0 0.0\n"
"65280 0.25 1.0 1.0 0.0 -0.0 0.0\n"
"255 0.5 0.0 -1.0 0.0 0.0 1.0\n"
"16777215 -0.5 0.0 0.25 0.0 0.75 -1.0\n"
"16776960 0.125 -1.0 0.5 0.0 -0.5 0.0\n"
"65535 -0.25 0.0 -0.25 -1.0 0.625 0.0\n").encode()
MODES=('ascii','binary','binary_compressed')
DIM='PCD requires an unorganized cloud of 1 to 250000 points with WIDTH equal to POINTS'
def header(k,w,h,n=6):
    return (f'VERSION .7\nFIELDS rgb z normal_y x normal_z y normal_x\nSIZE 4 4 4 4 4 4 4\nTYPE U F F F F F F\nCOUNT 1 1 1 1 1 1 1\nWIDTH {w}\nHEIGHT {h}\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS {n}\nDATA {k}\n').encode()
def record(p,n,c):return struct.pack('<I6f',c,p[2],n[1],p[0],n[2],p[1],n[0])
def wire(k,w,h,n=6):
    a=header(k,w,h,n)
    if k=='ascii':return a+ASCII
    rows=[record(*x)for x in FACES]
    if k=='binary':return a+b''.join(rows)
    assert k=='binary_compressed'
    field=b''.join(r[j:j+4]for j in range(0,28,4)for r in rows)
    tokens=b''.join(bytes([len(field[i:i+32])-1])+field[i:i+32]for i in range(0,len(field),32))
    assert len(field)==168 and len(tokens)==174
    return a+struct.pack('<II',len(tokens),len(field))+tokens
def pair(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def fnv(b):
    h=0xcbf29ce484222325
    for x in b:h=((h^x)*0x100000001b3)&0xffffffffffffffff
    return f'{h:016x}'
def obj(b):return {**pair(b),'fnv':fnv(b),'hex':b.hex()}
def replace(b,a,z):
    a,z=a.encode(),z.encode();assert b.count(a)==1,(a,b.count(a));return b.replace(a,z)
def denials():
    a=wire('ascii',3,2);flat=wire('ascii',6,1);wrong=[]
    for label,base,old,new in (
      ('zero-width',a,'WIDTH 3','WIDTH 0'),('zero-height',a,'HEIGHT 2','HEIGHT 0'),
      ('zero-points',a,'POINTS 6','POINTS 0'),('old-height-mismatch',flat,'HEIGHT 1','HEIGHT 2'),
      ('old-width-mismatch',flat,'WIDTH 6','WIDTH 7'),('short-grid',a,'WIDTH 3','WIDTH 2'),
      ('wrong-points',a,'POINTS 6','POINTS 5'),('huge-count',a,'WIDTH 3\nHEIGHT 2','WIDTH 500\nHEIGHT 501'),
      ('oversize-row',a,'WIDTH 3','WIDTH 250001'),('u32-multiply',a,'WIDTH 3','WIDTH 4294967295')):
        b=replace(base,old,new)
        if label=='huge-count':b=replace(b,'POINTS 6','POINTS 250500')
        wrong.append((label,b,DIM))
    for label,old,new,msg in (
      ('missing-width','WIDTH 3\n','','WIDTH, HEIGHT and POINTS are required'),
      ('missing-height','HEIGHT 2\n','','WIDTH, HEIGHT and POINTS are required'),
      ('missing-points','POINTS 6\n','','WIDTH, HEIGHT and POINTS are required'),
      ('negative-width','WIDTH 3','WIDTH -3','invalid dimension'),
      ('fractional-height','HEIGHT 2','HEIGHT 2.0','invalid dimension'),
      ('decimal-overflow','WIDTH 3','WIDTH 18446744073709551616','invalid dimension'),
      ('duplicate-width','WIDTH 3','WIDTH 3\nWIDTH 3','duplicate header declaration'),
      ('plus-width','WIDTH 3','WIDTH +3','invalid dimension')):
        wrong.append((label,replace(a,old,new),'PCD '+msg))
    return wrong
def body_denials():
    a=wire('ascii',3,2);b=wire('binary',3,2);c=wire('binary_compressed',3,2);p=len(header('binary_compressed',3,2));q=len(header('binary',3,2))
    first=ASCII.splitlines(keepends=True)[0];last=ASCII.splitlines(keepends=True)[-1]
    x=bytearray(b);struct.pack_into('<I',x,q+12,0x7f800000)
    d=bytearray(c);struct.pack_into('<I',d,p+4,169)
    e=bytearray(c);struct.pack_into('<I',e,p,175)
    return [
      ('ascii-short',a[:-len(last)],'PCD ASCII point count mismatch'),
      ('ascii-extra',a+first,'PCD ASCII row field or point count mismatch'),
      ('ascii-nan',replace(a,'-1.0 1.0','NaN 1.0'),'PCD nonfinite float field'),
      ('ascii-high-rgb',replace(a,'16711680','4278190080'),'PCD rgb must contain only the low 24 packed RGB bits'),
      ('binary-short',b[:-1],'PCD binary body size mismatch'),
      ('binary-extra',b+b'\0','PCD binary body size mismatch'),
      ('binary-inf',bytes(x),'PCD nonfinite position or normal'),
      ('lzf-prefix',c[:p+7],'PCD compressed size prefix is truncated'),
      ('lzf-decoded',bytes(d),'PCD compressed decoded size mismatch'),
      ('lzf-encoded',bytes(e),'PCD compressed payload size mismatch'),
      ('lzf-history',c[:p]+struct.pack('<II',2,168)+bytes([32,0]),'PCD compressed backreference exceeds available history'),
      ('lzf-underfill',c[:p]+struct.pack('<II',2,168)+bytes([0,0]),'PCD compressed payload does not fill declared output'),
      ('nonidentity-viewpoint',replace(a,'VIEWPOINT 0 0 0 1 0 0 0','VIEWPOINT 1 0 0 1 0 0 0'),'PCD only omitted or identity VIEWPOINT is supported'),
      ('unknown-field',replace(a,'normal_x','label'),'PCD unsupported FIELDS entry'),
      ('wrong-count',replace(a,'COUNT 1 1 1 1 1 1 1','COUNT 2 1 1 1 1 1 1'),'PCD requires scalar SIZE 4 fields and COUNT 1 (or omitted COUNT)')]
def color(c):return [float(bool(c&0xff0000)),float(bool(c&0x00ff00)),float(bool(c&0x0000ff)),1.]
def pack_floats(rows):return b''.join(struct.pack('<f',x)for r in rows for x in r)
def expected_packet():
    return struct.pack('<5I',1,2,6,6,4)+pack_floats([p for p,n,c in FACES])+pack_floats([n for p,n,c in FACES])+bytes(48)+pack_floats([color(c)for p,n,c in FACES])+struct.pack('<6I',*range(6))
def export(positions=None):
    if positions is None:
        h=b'# Tria.rs\nVERSION .7\nFIELDS x y z normal_x normal_y normal_z rgb\nSIZE 4 4 4 4 4 4 4\nTYPE F F F F F F U\nCOUNT 1 1 1 1 1 1 1\nWIDTH 6\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS 6\nDATA binary\n'
        return h+b''.join(struct.pack('<6fI',*p,*n,c)for p,n,c in FACES)
    h=b'# Tria.rs\nVERSION .7\nFIELDS x y z normal_x normal_y normal_z\nSIZE 4 4 4 4 4 4\nTYPE F F F F F F\nCOUNT 1 1 1 1 1 1\nWIDTH 250000\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\nPOINTS 250000\nDATA binary\n'
    return h+b''.join(struct.pack('<6f',*p,0.,0.,0.)for p in positions)
def expected():
    w={f'{k}-{a}x{b}':obj(wire(k,a,b))for k in MODES for a,b in [(6,1),(3,2),(2,3)]}
    wrong=[{'name':n,'wire':obj(b),'error':e}for n,b,e in denials()]
    bodies=[{'name':n,'wire':obj(b),'error':e,'oldError':DIM}for n,b,e in body_denials()]
    overflow={str(bits):obj(replace(wire('ascii',3,2),'WIDTH 3',f'WIDTH {(1<<bits)-1}'))for bits in (32,64)}
    positions=[FACES[i%6][0]for i in range(250000)]
    h=b'VERSION .7\nFIELDS x y z\nSIZE 4 4 4\nTYPE F F F\nWIDTH 500\nHEIGHT 500\nPOINTS 250000\nDATA binary\n'
    big=h+pack_floats(positions);out=export(positions)
    return {'schema':'r93-organized-pcd-authored-oracle-v1','scope':'consistent organized ordinary PCD v0.7 flattened in file order; no organized metadata exported, no nonidentity viewpoint or new PCD syntax','wires':w,'positionsBits':pack_floats([p for p,n,c in FACES]).hex(),'normalsBits':pack_floats([n for p,n,c in FACES]).hex(),'colorsBits':pack_floats([color(c)for p,n,c in FACES]).hex(),'packet':obj(expected_packet()),'export':obj(export()),'dimensionDenials':wrong,'organizedBodyDenials':bodies,'nativeOverflow':overflow,'max':{'input':{**pair(big),'fnv':fnv(big)},'flattenedExport':{**pair(out),'fnv':fnv(out)},'points':250000,'width':500,'height':500}}
if __name__=='__main__':print(json.dumps(expected(),sort_keys=True,indent=2))
