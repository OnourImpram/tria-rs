#!/usr/bin/env python3
"""Independent prospective R96 legacy VTK/PLY authored wire and packet bytes."""
import hashlib,json,struct,sys
from pathlib import Path
CAP=8*1024*1024
P=[('-1','-1','-0'),('1','-1','0'),('1','1','0'),('-1','1','0'),('-1','-1','-0')]
N=[('0','-0','1'),('0','0','2'),('0','0','0'),('0.25','0','1'),('-0','1','0.5')]
C=[(255,0,0),(0,255,0),(0,0,255),(255,255,0),(255,0,255)]
MID=[(128,64,192),(10,13,200),(0,255,1),(255,32,128),(7,0,250)]
I=[(0,1,2),(2,3,0)]
TITLE=b'R96 authored ordinary triangle POLYDATA scientific surface'.ljust(160,b' ')
ERR=dict(bytes='VTK source byte limit exceeded',header='VTK invalid legacy header',title='VTK title exceeds 256 bytes',ascii='VTK invalid ASCII syntax',line='VTK control line exceeds 4096 bytes',token='VTK numeric token exceeds 64 bytes',mode='VTK expected ASCII or BINARY',dataset='VTK expected DATASET POLYDATA',points='VTK expected POINTS N float',count='VTK invalid vertex count',pointcap='VTK vertex count exceeds 250000',position='VTK invalid or nonfinite position',positionbody='VTK position payload length mismatch',polygons='VTK expected POLYGONS M S',triangles='VTK invalid triangle count',indexcap='VTK triangle count exceeds 250000',words='VTK polygon word count mismatch',arity='VTK triangle arity must be 3',index='VTK invalid or out-of-range polygon index',polygonbody='VTK polygon payload length mismatch',pointdata='VTK POINT_DATA count mismatch',attribute='VTK invalid or duplicate point attribute',normal='VTK invalid or nonfinite normal',normalbody='VTK normal payload length mismatch',color='VTK color must be finite normalized RGB',colorbody='VTK color payload length mismatch',separator='VTK section separator missing',trailing='VTK unsupported or trailing content')
flat=lambda rows:[v for row in rows for v in row]
f32=lambda v:struct.unpack('<f',struct.pack('<f',v))[0]
def fnv(b):
    h=0xcbf29ce484222325
    for x in b:h=((h^x)*0x100000001b3)&0xffffffffffffffff
    return f'{h:016x}'
def info(b,full=True):
    q=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),fnv=fnv(b))
    if full:q['hex']=b.hex()
    return q
def header(mode,n=5,version='3.0',title=TITLE,sep=b'\n'):
    return sep.join([b'# vtk DataFile Version '+version.encode(),title,mode.encode(),b'DATASET POLYDATA',f'POINTS {n} float'.encode()])+sep
def textrows(a,sep=b'\n'):
    return sep.join(' '.join(map(str,x)).encode()for x in a)+sep
def floats(a,byteorder):
    x=list(map(float,flat(a)));return struct.pack(byteorder+str(len(x))+'f',*x)
def indices(a,e):
    x=flat([(3,*r)for r in a]);return struct.pack(e+str(len(x))+'i',*x)
def rgbtext(a):return [[str(f32(v/255))for v in r]for r in a]
def vtk(mode,norm=False,col=None,version='3.0',sep=b'\n',reverse=False,wrap=False,eof=False):
    binary=mode=='BINARY';h=header(mode,version=version,sep=sep)
    if binary:h+=floats(P,'>')+sep
    elif wrap:h+=textrows([flat(P)[:2],flat(P)[2:7],flat(P)[7:]],sep)
    else:h+=textrows(P,sep)
    h+=b'POLYGONS 2 8'+sep
    if binary:h+=indices(I,'>')+sep
    elif wrap:h+=textrows([(3,0),(1,2,3,2),(3,0)],sep)
    else:h+=textrows([(3,*x)for x in I],sep)
    if norm or col is not None:
        h+=b'POINT_DATA 5'+sep
        attrs=[]
        if norm:attrs.append(b'NORMALS authored float'+sep+(floats(N,'>')+sep if binary else textrows(N,sep)))
        if col is not None:
            a=[tuple(v//255 for v in r)for r in col] if col==C else rgbtext(col)
            attrs.append(b'COLOR_SCALARS authored_rgb 3'+sep+(bytes(flat(col))+sep if binary else textrows(a,sep)))
        if reverse:attrs.reverse()
        h+=b''.join(attrs)
    return h[:-len(sep)]if eof else h
def ply(norm,col):
    h=b'ply\nformat binary_little_endian 1.0\nelement vertex 5\n'
    h+=b'property float x\nproperty float y\nproperty float z\nproperty float nx\nproperty float ny\nproperty float nz\n'
    if col is not None:h+=b'property uchar red\nproperty uchar green\nproperty uchar blue\n'
    h+=b'element face 2\nproperty list uchar uint vertex_indices\nend_header\n'
    for i,p in enumerate(P):h+=struct.pack('<6f',*map(float,(*p,*(N[i]if norm else ('0','0','0')))))+(bytes(col[i])if col is not None else b'')
    h+=b''.join(struct.pack('<B3I',3,*r)for r in I);return h
def linear(v):
    x=v/255;return x/12.92 if x<=0.04045 else ((x+0.055)/1.055)**2.4
def packet(norm,col):
    c0=col is not None;h=struct.pack('<5I',1,0,5,6,4 if c0 else 0)+floats(P,'<')+(floats(N,'<')if norm else bytes(60))+bytes(40)
    if c0:h+=struct.pack('<20f',*flat([tuple(linear(v)for v in c)+(1.,)for c in col]))
    return h+struct.pack('<6I',*flat(I))
def generate():
    cases={}
    configs=[('ascii-plain','ASCII',False,None,{}),('ascii-normal','ASCII',True,None,{}),('ascii-color','ASCII',True,C,{}),('binary-plain','BINARY',False,None,{}),('binary-normal','BINARY',True,None,{}),('binary-color','BINARY',True,C,{}),('ascii-midtone','ASCII',True,MID,{}),('binary-midtone','BINARY',True,MID,{}),('ascii-wrapped-v2','ASCII',True,C,dict(version='2.0',wrap=True,reverse=True,eof=True)),('binary-crlf-eof','BINARY',True,C,dict(sep=b'\r\n',reverse=True,eof=True)),('ascii-color-only','ASCII',False,C,{}),('binary-color-only','BINARY',False,C,{})]
    for tag,mode,norm,col,opts in configs:
        b=vtk(mode,norm,col,**opts)
        cases[tag]=dict(wire=info(b),ply=info(ply(norm,col)),packet=info(packet(norm,col))if col is None or col==C else None,normal=norm,colors=col,linearMathematical=None if col is None else [[linear(v)for v in row]for row in col],mode=mode)
    plain=vtk('ASCII');normal=vtk('ASCII',True);colored=vtk('ASCII',True,C);bp=vtk('BINARY');bn=vtk('BINARY',True);bc=vtk('BINARY',True,C)
    hn=header('ASCII');pp=textrows(P);pol=b'POLYGONS 2 8\n';idx=textrows([(3,*r)for r in I]);nd=b'POINT_DATA 5\nNORMALS authored float\n';nr=textrows(N);rgb=b'COLOR_SCALARS authored_rgb 3\n';cr=textrows([(1,0,0),(0,1,0),(0,0,1),(1,1,0),(1,0,1)])
    def r(b,a,c):assert b.count(a)==1,(a,b.count(a));return b.replace(a,c,1)
    den=[]
    def bad(n,b,k):den.append(dict(name=n,wire=info(b),error=ERR[k]))
    for n,b,k in [
      ('empty',b'','header'),('bad-magic',r(plain,b'# vtk DataFile',b'# vtx DataFile'),'header'),('modern-version',r(plain,b'Version 3.0',b'Version 5.1'),'header'),('invalid-mode',r(plain,b'\nASCII\n',b'\nTEXT\n'),'mode'),('dataset',r(plain,b'DATASET POLYDATA',b'DATASET UNSTRUCTURED_GRID'),'dataset'),('title-bom',r(plain,TITLE,b'\xef\xbb\xbf'+TITLE),'ascii'),('bare-cr',r(plain,b'POLYGONS 2 8\n',b'POLYGONS 2 8\r'),'ascii'),('title-control',r(plain,TITLE,b'adversarial\x00title'),'ascii'),('points-double',r(plain,b'POINTS 5 float',b'POINTS 5 double'),'points'),('points-zero',r(plain,b'POINTS 5 float',b'POINTS 0 float'),'count'),('points-negative',r(plain,b'POINTS 5 float',b'POINTS -1 float'),'count'),('points-fraction',r(plain,b'POINTS 5 float',b'POINTS 5.0 float'),'count'),('points-overflow',r(plain,b'POINTS 5 float',b'POINTS 18446744073709551616 float'),'count'),('point-short',hn+textrows(P[:-1])+pol+idx,'positionbody'),('point-extra',hn+pp+b'0 0 0\n'+pol+idx,'positionbody'),('position-nan',plain.replace(b'-1 -1 -0\n',b'NaN -1 -0\n',1),'position'),('position-overflow',r(plain,b'1 -1 0\n',b'1e100 -1 0\n'),'position'),('position-bad-decimal',r(plain,b'1 -1 0\n',b'1e+ -1 0\n'),'position'),('missing-polygons',hn+pp,'polygons'),('strip',r(plain,b'POLYGONS 2 8',b'TRIANGLE_STRIPS 2 8'),'polygons'),('polygon-zero',r(plain,b'POLYGONS 2 8',b'POLYGONS 0 0'),'triangles'),('polygon-negative',r(plain,b'POLYGONS 2 8',b'POLYGONS -2 8'),'triangles'),('polygon-overflow',r(plain,b'POLYGONS 2 8',b'POLYGONS 18446744073709551616 8'),'triangles'),('polygon-words',r(plain,b'POLYGONS 2 8',b'POLYGONS 2 7'),'words'),('polygon-words-overflow',r(plain,b'POLYGONS 2 8',b'POLYGONS 2 18446744073709551616'),'words'),('arity-zero',r(plain,b'3 0 1 2',b'0 0 1 2'),'arity'),('arity-four',r(plain,b'3 0 1 2',b'4 0 1 2'),'arity'),('index-negative',r(plain,b'3 0 1 2',b'3 -1 1 2'),'index'),('index-range',r(plain,b'3 0 1 2',b'3 5 1 2'),'index'),('index-fraction',r(plain,b'3 0 1 2',b'3 0.0 1 2'),'index'),('index-overflow',r(plain,b'3 0 1 2',b'3 4294967296 1 2'),'index'),('polygon-short',hn+pp+pol+b'3 0 1 2\n3 2 3\n','polygonbody'),('polygon-extra',plain+b'3 0 1 2\n','polygonbody'),('point-data-count',r(normal,b'POINT_DATA 5',b'POINT_DATA 4'),'pointdata'),('no-fields',plain+b'POINT_DATA 5\n','attribute'),('cell-data',plain+b'CELL_DATA 2\n','trailing'),('normal-type',r(normal,b'NORMALS authored float',b'NORMALS authored double'),'attribute'),('normal-bad',r(normal,b'0 -0 1\n',b'0 NaN 1\n'),'normal'),('normal-short',hn+pp+pol+idx+nd+textrows(N[:-1]),'normalbody'),('normal-extra',normal+b'0 0 1\n','normalbody'),('duplicate-normal',normal+b'NORMALS again float\n'+nr,'attribute'),('color-arity',r(colored,b'COLOR_SCALARS authored_rgb 3',b'COLOR_SCALARS authored_rgb 4'),'attribute'),('color-negative',r(colored,b'1 0 0\n',b'-0.25 0 0\n'),'color'),('color-over',r(colored,b'1 0 0\n',b'1.5 0 0\n'),'color'),('color-nan',r(colored,b'1 0 0\n',b'NaN 0 0\n'),'color'),('color-short',colored[:-6],'colorbody'),('color-extra',colored+b'1 0 0\n','colorbody'),('duplicate-color',colored+rgb+cr,'attribute'),('unknown-point-field',normal+b'SCALARS pressure float\n','attribute'),('trailing-unknown',plain+b'FIELD FieldData 1\n','trailing'),('binary-position-short',header('BINARY')+floats(P,'>')[:-1],'positionbody'),('binary-position-nan',header('BINARY')+struct.pack('>I',0x7fc00000)+floats(P,'>')[4:]+b'\n'+pol+indices(I,'>')+b'\n','position'),('binary-position-delimiter',header('BINARY')+floats(P,'>')+pol+indices(I,'>')+b'\n','separator'),('binary-polygon-short',header('BINARY')+floats(P,'>')+b'\n'+pol+indices(I,'>')[:-1],'polygonbody'),('binary-arity',r(bp,indices(I,'>'),struct.pack('>8i',4,0,1,2,3,2,3,0)),'arity'),('binary-index-negative',r(bp,indices(I,'>'),struct.pack('>8i',3,-1,1,2,3,2,3,0)),'index'),('binary-normal-short',bn[:-3],'normalbody'),('binary-color-short',bc[:-3],'colorbody'),('binary-polygon-trailing',bp+b'UNKNOWN\n','trailing')
    ]:bad(n,b,k)
    # A cap sample is built from compact literal/repeat recipes; full large bytes are hashed independently.
    limits={}
    tiny=header('ASCII',n=3,title=b'R96 cap')+b'0 0 -0\n'*3+b'POLYGONS 1 4\n3 0 1 2\n'
    def limit(name,parts,nv,ni,k=None):
        b=b''.join(bytes.fromhex(h)*r for h,r in parts)
        limits[name]=dict(input=info(b,False),parts=parts,vertices=nv,indices=ni,error=None if k is None else ERR[k])
    def one(b):return [(b.hex(),1)]
    limit('tiny',one(tiny),3,3)
    for s in (CAP-1,CAP,CAP+1):limit(str(s),one(tiny)+[('0a',s-len(tiny))],3 if s<=CAP else 0,3 if s<=CAP else 0,None if s<=CAP else 'bytes')
    maxh=header('BINARY',n=250000,title=b'R96 maximum surface')
    limit('max-counts',one(maxh)+[(struct.pack('>3f',0.,0.,-0.).hex(),250000)]+one(b'\nPOLYGONS 250000 1000000\n')+[(struct.pack('>4i',3,0,1,2).hex(),250000)]+one(b'\n'),250000,750000)
    limit('point-cap',one(header('BINARY',n=250001,title=b'R96 cap')),0,0,'pointcap')
    limit('triangle-cap',one(r(tiny,b'POLYGONS 1 4\n3 0 1 2\n',b'POLYGONS 250001 1000004\n')),0,0,'indexcap')
    for s in (256,257):limit('title-'+str(s),one(r(tiny,b'R96 cap',b'x'*s)),3 if s==256 else 0,3 if s==256 else 0,None if s==256 else 'title')
    for s in (4096,4097):limit('line-'+str(s),one(r(tiny,b'POINTS 3 float',b'POINTS 3 float'.ljust(s,b' '))),3 if s==4096 else 0,3 if s==4096 else 0,None if s==4096 else 'line')
    for s in (64,65):limit('token-'+str(s),one(tiny.replace(b'0 0 -0\n',b'0 0 -'+b'0'*(s-1)+b'\n',1)),3 if s==64 else 0,3 if s==64 else 0,None if s==64 else 'token')
    return dict(schema='R96 independently authored legacy VTK triangle wire/packet test prospectus',positions=[list(map(float,x))for x in P],normals=[list(map(float,x))for x in N],indices=flat(I),errors=ERR,positives=cases,denials=den,limits=limits,official=['ascii-plain','ascii-normal','ascii-color','binary-plain','binary-normal'],rgbTolerance=2e-7)
if __name__=='__main__':
    out=Path(sys.argv[1]);out.write_text(json.dumps(generate(),sort_keys=True,separators=(',',':'))+'\n')
