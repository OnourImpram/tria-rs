#!/usr/bin/env python3
"""Independent authored R97 VOX file, PLY and owned stream oracle (no Tria or Three runtime)."""
import hashlib
import json
import struct
import sys
from pathlib import Path

CAP=8*1024*1024
CUBE=(255,204,153,102,51,0)
RAMP=(238,221,187,170,136,119,85,68,34,17)
DEFAULT=[(0,0,0,0)]+[(r,g,b,255) for r in CUBE for g in CUBE for b in CUBE if (r,g,b)!=(0,0,0)]+[(c,0,0,255) for c in RAMP]+[(0,c,0,255) for c in RAMP]+[(0,0,c,255) for c in RAMP]+[(c,c,c,255) for c in RAMP]
assert len(DEFAULT)==256
assert hashlib.sha256(b''.join(bytes(x) for x in DEFAULT)).hexdigest()=='cc9800abac4eea5f0dc2b29399d7d6440165026723622ca30ffd77dd71653605'
PALETTE=[(255,0,0,255),(0,255,0,255),(0,0,255,255),(0,0,0,255),(127,51,238,255)]+[(0,0,0,0)]*249+[(255,255,0,255),(9,8,7,6)]
assert len(PALETTE)==256
def u(*a):return struct.pack('<'+'I'*len(a),*a)
def chunk(name,content=b'',children=b''):
    return name+u(len(content),len(children))+content+children
def contents(dims,rows,palette):
    return chunk(b'SIZE',u(*dims))+chunk(b'XYZI',u(len(rows))+b''.join(bytes(x) for x in rows))+(chunk(b'RGBA',b''.join(bytes(x) for x in palette)) if palette is not None else b'')
def vox(dims,rows,palette=None,version=150):
    return b'VOX '+u(version)+chunk(b'MAIN',children=contents(dims,rows,palette))
def pin(b,full=True):
    ans={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'fnv':f'{fnv(b):016x}'}
    if full:ans['hex']=b.hex()
    return ans
def fnv(b):
    h=0xcbf29ce484222325
    for v in b:h=((h^v)*0x100000001b3)&0xffffffffffffffff
    return h
def linear(v):
    x=v/255
    return x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4
def oriented(dims,rows,palette):
    # Independent cell-set difference, sorted by ordinal coordinate and face.
    cells={(x,y,z):c for x,y,z,c in rows}
    assert len(cells)==len(rows)
    colors=DEFAULT if palette is None else [None]+palette
    sides=[]
    for pos in sorted(cells,key=lambda p:(p[2],p[1],p[0])):
        for d in range(3):
            for sign in (-1,1):
                nb=list(pos);nb[d]+=sign
                if tuple(nb) not in cells:sides.append((pos,d,sign,colors[cells[pos]]))
    ps=[];ns=[];cs=[];idx=[]
    for pos,d,sign,c in sides:
        a=list(pos);a[d]+=int(sign>0)
        U=(d+1)%3;V=(d+2)%3
        corners=[]
        for du,dv in ([(0,0),(1,0),(1,1),(0,1)] if sign>0 else [(0,0),(0,1),(1,1),(1,0)]):
            q=a.copy();q[U]+=du;q[V]+=dv
            corners.append((q[0]-dims[0]/2,q[2]-dims[2]/2,dims[1]/2-q[1]))
        n=[0.,0.,0.];n[(0,2,1)[d]]=float(-sign if d==1 else sign)
        i=len(ps);ps.extend(corners);ns.extend([n]*4);cs.extend([c]*4);idx.extend(i+j for j in (0,1,2,0,2,3))
    return sides,ps,ns,cs,idx
def pack_rows(rows,fmt):return b''.join(struct.pack(fmt,*x) for x in rows)
def packet(ps,ns,cs,idx):
    return u(1,0,len(ps),len(idx),4)+pack_rows(ps,'<3f')+pack_rows(ns,'<3f')+bytes(len(ps)*8)+pack_rows([(*map(linear,c[:3]),1.) for c in cs],'<4f')+pack_rows([(v,) for v in idx],'<I')
def ply(ps,ns,cs,idx):
    # Same-host color reference uses ordinary authored bytes, not idealized f64 conversion.
    n=len(ps)
    head=f'ply\nformat binary_little_endian 1.0\nelement vertex {n}\nproperty float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nproperty uchar alpha\nelement face {len(idx)//3}\nproperty list uchar uint vertex_indices\nend_header\n'.encode()
    return head+pack_rows([(*p,*no,*c) for p,no,c in zip(ps,ns,cs)],'<6f4B')+pack_rows([(3,*idx[k:k+3]) for k in range(0,len(idx),3)],'<B3I')
def pos(dims,rows,palette=None,version=150):
    sides,ps,ns,cs,idx=oriented(dims,rows,palette)
    p=packet(ps,ns,cs,idx)
    mid=any(c not in (0,255) for v in cs for c in v[:3])
    return dict(dims=dims,rows=rows,version=version,wire=pin(vox(dims,rows,palette,version)),ply=pin(ply(ps,ns,cs,idx)),packet=pin(p) if not mid else None,positions=ps,normals=ns,colors=cs,indices=idx,faces=[(*x,d,sign,*c) for x,d,sign,c in sides],midtones=mid)
def bound_input(tag):
    if tag=='volume-exact':return vox((256,256,64),[(255,255,63,1)])
    if tag=='volume-over':return vox((256,256,65),[(255,255,64,1)])
    if tag.startswith('voxels-'):
        over=tag.endswith('over')
        rows=[(x,y,z,1) for z in range(25) for y in range(100) for x in range(100)]
        if over:rows.append((0,0,25,1))
        return vox((100,100,26 if over else 25),rows)
    if tag.startswith('faces-'):
        # 10,415 isolated even lattice positions; pair in reserved top plane.
        cells=[(x,y,z,1) for z in range(0,64,2) for y in range(0,64,2) for x in range(0,64,2)][:10415]
        cells.extend([(0,0,62,1),(1,0,62,1)])
        if tag.endswith('over'):cells.append((4,0,62,1))
        return vox((64,64,64),cells)
    if tag=='source-exact':return bytes(CAP)
    if tag=='source-over':return bytes(CAP+1)
    raise ValueError(tag)
def unpack_vox(b):
    sx,sy,sz=struct.unpack_from('<3I',b,32);n=struct.unpack_from('<I',b,56)[0]
    return (sx,sy,sz),[tuple(b[k:k+4]) for k in range(60,60+4*n,4)]
def change(b,at,value):return b[:at]+value+b[at+len(value):]
def document():
    d=(2,3,4);l=[(0,0,0,1),(1,0,0,2),(0,1,0,3),(0,1,1,1)]
    positives={
      'single-default':pos((1,1,1),[(0,0,0,1)]),
      'same-adjacent':pos((2,1,1),[(0,0,0,1),(1,0,0,1)],PALETTE,200),
      'different-adjacent':pos((2,1,1),[(0,0,0,1),(1,0,0,2)],PALETTE),
      'asymmetric-l':pos(d,l,PALETTE),
      'asymmetric-reversed':pos(d,list(reversed(l)),PALETTE,200),
      'disconnected':pos((4,3,3),[(3,2,2,6),(0,0,0,1)]),
      'hollow':pos((3,3,3),[(x,y,z,1 if z==0 else 2) for z in range(3) for y in range(3) for x in range(3) if (x,y,z)!=(1,1,1)],PALETTE),
      'black':pos((1,1,1),[(0,0,0,4)],PALETTE),
      'palette255':pos((1,1,1),[(0,0,0,255)],PALETTE),
      'midtone':pos((1,1,1),[(0,0,0,5)],PALETTE),
      'default-ramp':pos((1,2,1),[(0,0,0,216),(0,1,0,255)])
    }
    base=vox((1,1,1),[(0,0,0,1)]); custom=vox((1,1,1),[(0,0,0,1)],PALETTE)
    mk=lambda body:b'VOX '+u(150)+chunk(b'MAIN',children=body)
    size=chunk(b'SIZE',u(1,1,1)); xy=chunk(b'XYZI',u(1)+bytes((0,0,0,1))); rgba=chunk(b'RGBA',b''.join(bytes(v) for v in PALETTE))
    rows=[]
    add=lambda name,wire,error:rows.append(dict(name=name,wire=pin(wire),error=error))
    for name,wire,error in [
      ('empty',b'', 'VOX invalid header'),('bad-magic',change(base,0,b'bad!'),'VOX invalid header'),('bad-version',change(base,4,u(149)),'VOX unsupported version'),('truncated-header',base[:7],'VOX invalid header'),
      ('no-main',change(base,8,b'JUNK'),'VOX invalid MAIN chunk'),('main-content',change(base,12,u(1)),'VOX invalid MAIN chunk'),('main-short',change(base,16,u(len(base)-21)),'VOX MAIN extent mismatch'),('main-long',change(base,16,u(0xffffffff)),'VOX MAIN extent mismatch'),('trailing',base+b'!','VOX MAIN extent mismatch'),
      ('leaf-header',mk(b'ABCD'),'VOX truncated chunk header'),('leaf-extent',mk(b'SIZE'+u(0xffffffff,0)),'VOX chunk extent mismatch'),('leaf-children',mk(chunk(b'SIZE',u(1,1,1),b'!')+xy),'VOX nested chunks unsupported'),
      ('size-len',mk(chunk(b'SIZE',u(1,1))+xy),'VOX invalid SIZE chunk'),('size-missing',mk(xy),'VOX invalid chunk sequence'),('xy-missing',mk(size),'VOX invalid chunk sequence'),('size-duplicate',mk(size+size+xy),'VOX invalid chunk sequence'),('xy-duplicate',mk(size+xy+xy),'VOX invalid chunk sequence'),('rgba-early',mk(size+rgba+xy),'VOX invalid chunk sequence'),('rgba-duplicate',mk(size+xy+rgba+rgba),'VOX invalid chunk sequence'),
      ('unknown',mk(size+xy+chunk(b'JUNK')),'VOX unsupported chunk'),('pack',mk(chunk(b'PACK',u(1))+size+xy),'VOX unsupported chunk'),('scene',mk(size+xy+chunk(b'nTRN')),'VOX unsupported chunk'),('material',mk(size+xy+chunk(b'MATL')),'VOX unsupported chunk'),('remap',mk(size+xy+chunk(b'IMAP')),'VOX unsupported chunk'),
      ('dim-zero',vox((0,1,1),[]),'VOX dimension limit'),('dim-over',vox((257,1,1),[(0,0,0,1)]),'VOX dimension limit'),('dim-u32',vox((0xffffffff,1,1),[(0,0,0,1)]),'VOX dimension limit'),('zero-voxels',vox((1,1,1),[]),'VOX voxel count limit'),('too-many-for-volume',vox((1,1,1),[(0,0,0,1),(0,0,0,1)]),'VOX voxel count exceeds volume'),
      ('xy-short',mk(size+chunk(b'XYZI',u(1)+b'\0'*3)),'VOX XYZI extent mismatch'),('xy-long',mk(size+chunk(b'XYZI',u(1)+b'\0'*5)),'VOX XYZI extent mismatch'),('xy-no-count',mk(size+chunk(b'XYZI',b'\0')),'VOX invalid XYZI chunk'),('xy-count-over',mk(size+chunk(b'XYZI',u(0xffffffff))),'VOX voxel count limit'),
      ('x-out',vox((1,1,1),[(1,0,0,1)]),'VOX coordinate out of range'),('y-out',vox((1,1,1),[(0,1,0,1)]),'VOX coordinate out of range'),('z-out',vox((1,1,1),[(0,0,1,1)]),'VOX coordinate out of range'),('color-zero',vox((1,1,1),[(0,0,0,0)]),'VOX zero palette index'),
      ('duplicate-late',vox((2,2,1),[(0,0,0,1),(1,0,0,1),(0,0,0,2)]),'VOX duplicate voxel'),('duplicate-same',vox((2,1,1),[(0,0,0,1),(0,0,0,1)]),'VOX duplicate voxel'),
      ('rgba-short',mk(size+xy+chunk(b'RGBA',b'\0'*1023)),'VOX RGBA extent mismatch'),('rgba-long',mk(size+xy+chunk(b'RGBA',b'\0'*1025)),'VOX RGBA extent mismatch'),('alpha0',change(custom,79,b'\x00'),'VOX nonopaque palette entry'),('alpha254',change(custom,79,b'\xfe'),'VOX nonopaque palette entry')
    ]:add(name,wire,error)
    limits={}
    for tag,error in [('volume-exact',None),('volume-over','VOX volume limit'),('voxels-exact',None),('voxels-over','VOX voxel count limit'),('faces-exact',None),('faces-over','VOX exposed face limit'),('source-exact','VOX invalid header'),('source-over','VOX source byte limit')]:
        b=bound_input(tag); q=dict(wire=pin(b,False),error=error)
        if error is None:
            dim,vs=unpack_vox(b);sides,ps,ns,cs,idx=oriented(dim,vs,None)
            q.update(vertices=len(ps),indices=len(idx),packet=pin(packet(ps,ns,cs,idx),False))
        limits[tag]=q
    assert limits['faces-exact']['vertices']==250000
    assert limits['voxels-exact']['vertices']==120000
    return dict(positives=positives,denials=rows,limits=limits,official=['single-default','same-adjacent','different-adjacent','asymmetric-l','disconnected','palette255','default-ramp'])
if __name__=='__main__':
    result=json.dumps(document(),sort_keys=True,separators=(',',':'))+'\n'
    if len(sys.argv)==2:assert Path(sys.argv[1]).read_text()==result
    else:sys.stdout.write(result)
