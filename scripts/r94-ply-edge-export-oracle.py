#!/usr/bin/env python3
"""Independent complete R94 edge wire and packet byte oracle (no Tria code)."""
import hashlib,json,struct
P=[(-.875,-.5,.25),(-.375,.5,.25),(.375,-.5,.25),(.875,.5,.25),(9.,9.,-.0)]
N=[(1.,0.,0.),(0.,1.,0.),(0.,0.,1.),(0.,0.,-1.),(0.,0.,0.)]
UV=[(0.,.75),(.25,.25),(.5,.75),(.75,.25),(1.,.5)]
C=[(1.,0.,0.,1.),(0.,1.,0.,.5),(0.,0.,1.,.25),(1.,1.,1.,1.),(1.,0.,1.,0.)]
E=[1,0,0,1,3,2,3,2,2,2]
def header(n,e,color):
    return ("ply\nformat binary_little_endian 1.0\ncomment Tria.rs\n"
        f"element vertex {n}\n"+''.join('property float '+x+'\n'for x in ('x','y','z','nx','ny','nz','s','t'))+
        (''.join('property float '+x+'\n'for x in ('red','green','blue','alpha'))if color else'')+
        f"element edge {e}\nproperty uint vertex1\nproperty uint vertex2\nend_header\n").encode()
def positions(edit):
    p=P.copy()
    if edit:p[3]=(1.125,.5,.25)
    return p
def wire(color,edit):
    # Exact f32 endpoint of the historical float sRGB transfer formula.
    return header(5,5,color)+b''.join(
        struct.pack('<8f',*p,*n,u,1-v)+(struct.pack('<3If',*(0x3f7fffff if x else 0 for x in c[:3]),c[3])if color else b'')
        for p,n,(u,v),c in zip(positions(edit),N,UV,C,strict=True))+struct.pack('<10I',*E)
def packet(color,edit):
    return struct.pack('<5I',1,1,5,10,4 if color else 0)+b''.join(
        struct.pack('<3f',*p)for p in positions(edit))+b''.join(struct.pack('<3f',*n)for n in N)+b''.join(struct.pack('<2f',*uv)for uv in UV) + (
        b''.join(struct.pack('<4f',*c)for c in C)if color else b'')+struct.pack('<10I',*E)
def fnv(b):
    h=0xcbf29ce484222325
    for x in b:h=((h^x)*0x100000001b3)&0xffffffffffffffff
    return f'{h:016x}'
def pair(b,full=True):
    r=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),fnv=fnv(b))
    if full:r['hex']=b.hex()
    return r
def build():
    forms={'plain':(False,False),'colored':(True,False),'edited':(True,True)}
    large=lambda n,e:header(n,e,False)+bytes(n*32+e*8)
    return dict(wires={k:pair(wire(*a))for k,a in forms.items()},packets={k:pair(packet(*a))for k,a in forms.items()},boundary=dict(file=pair(large(250000,48540),False),index=pair(large(1,375000),False)),official=dict(
      positionBits=b''.join(struct.pack('<3f',*p)for p in P).hex(),normalBits=b''.join(struct.pack('<3f',*n)for n in N).hex(),
      fileUvBits=b''.join(struct.pack('<2f',u,1-v)for u,v in UV).hex(),
      # Three r188 ColorManagement uses its own double-precision inverse
      # of the stored f32 0x3f7fffff endpoint.
      linearRgbBits=b''.join(struct.pack('<3I',*(0x3f7ffffe if x else 0 for x in c[:3]))for c in C).hex()))
if __name__=='__main__':print(json.dumps(build(),sort_keys=True,indent=2))
