#!/usr/bin/env python3
"""Strict retained raw OLD/NEW observer; verifies logical Vec capacity, not timing/RSS."""
import argparse
import hashlib
import json
import re
import struct
from pathlib import Path

def sha(v):
    return hashlib.sha256(v).hexdigest()

N=32768
PREFIX='raster::r114_raw_point_picker_tests::'
CONTROL=PREFIX+'r114_raw_point_picker_legacy_and_validation_controls'
TARGET=PREFIX+'r114_static_raw_point_picker_uses_compact_projection'
SENTINEL='R114_PICK_TARGET: dense static raw point query requested redundant storage'

def bits(v):
    return '%08x' % struct.unpack('<I',struct.pack('<f',v))[0]

def hit(case,x,y,z,occ,vertex,uv):
    world=','.join(map(bits,(2*(x+0.5)/128-1,1-2*(y+0.5)/256,z)))
    return f'R114_PICK_HIT case={case} draw=0 occurrence={occ} vertex={vertex} world={world} depth={bits(z)} uv={bits(uv[0])},{bits(uv[1])}'

def work(case,kind,n=0):
    t=(1,n,n,1,n,n,88) if kind=='legacy' else ((0,0,0,1,n,n,28) if kind=='compact' else (0,)*7)
    names=('tuple_buffers','tuples','tuple_capacity','projection_buffers','projected','projection_capacity','projection_stride')
    return 'R114_PICK_WORK case='+case+' '+' '.join(f'{k}={v}' for k,v in zip(names,t))

def expected(phase):
    control=[hit('dormant-hit',2,3,.5,0,0,(-0.,1.)),work('dormant-hit','legacy',1),
             'R114_PICK_MISS case=dormant-miss',work('dormant-miss','legacy',1),
             hit('posed-hit',3,3,.5,0,0,(-0.,1.)),work('posed-hit','legacy',1),
             'R114_PICK_MISS case=posed-miss',work('posed-miss','legacy',1),
             hit('draw-tie',2,3,.5,0,0,(-0.,1.)),work('draw-tie','legacy',1),
             'R114_PICK_MISS case=styled',work('styled','none'),
             'R114_PICK_MISS case=hidden',work('hidden','none'),
             'R114_PICK_MISS case=outside',work('outside','none'),
             'R114_PICK_CONTROL invalid_size=Size','R114_PICK_CONTROL unindexed_transform=Transform']
    target=[]
    for case,x,y,z,occ,v,uv in [('tie',0,0,.5,0,N,(-0.,1.)),('nearest',1,0,.25,N+2,N+1,(1.,0.)),
                                ('clip',2,0,.5,3,2,(.5,.25)),('unused',3,0,.5,4,3,(.5,.25)),
                                ('edge',127,255,.5,N,N-1,(.5,.25))]:
        target.extend([hit(case,x,y,z,occ,v,uv),work(case,'legacy' if phase=='old' else 'compact',N+7)])
    target.append(f'R114_PICK_COMPLETE cases=5 vertices={N+7}')
    return control,target

def verify(phase,out,err,status):
    assert phase in ('old','new')
    old=phase=='old'
    if status!=(101 if old else 0):raise ValueError('wrong native exit')
    out=out.decode('utf-8');err=err.decode('utf-8')
    if len(re.findall(r'^running 2 tests$',out,re.M))!=1:raise ValueError('wrong selected native count')
    titles=[m for m in re.finditer(r'^test (\S+) \.\.\. ',out,re.M)]
    if [m[1] for m in titles]!=[CONTROL,TARGET]:raise ValueError('wrong test titles/order')
    groups=[]
    for i,m in enumerate(titles):
        suffix=out[m.end():titles[i+1].start() if i+1<len(titles) else len(out)]
        marker=[l for l in suffix.splitlines() if l.startswith('R114_PICK_')]
        state=re.findall(r'^(ok|FAILED)$',suffix,re.M)
        if state!=['FAILED' if old and i==1 else 'ok']:
            raise ValueError('wrong individual test status')
        groups.append(marker)
    if groups!=list(expected(phase)):raise ValueError('wrong literal hit/work/control row')
    if not re.search(r'^test result: '+(r'FAILED\. 1 passed; 1 failed' if old else r'ok\. 2 passed; 0 failed')+r'; 0 ignored; 0 measured; \d+ filtered out;',out,re.M):
        raise ValueError('wrong selected summary')
    panics=re.findall(r"^thread '([^']+)'(?: \(\d+\))? panicked at ",err,re.M)
    if old:
        if panics!=[TARGET] or err.count(SENTINEL)!=1 or out.count(TARGET)!=2:raise ValueError('wrong original target panic')
    elif panics or SENTINEL in err or out.count(TARGET)!=1:
        raise ValueError('unexpected NEW panic')
    if re.search(r'(?m)^error(?:\[E\d+\])?: (?!test failed)',err) or 'NOT RUN' in out+err:
        raise ValueError('compile failure or incomplete test')
    literals=[l for g in groups for l in g if not l.startswith('R114_PICK_WORK')]
    return {'phase':phase,'status':status,'selected':2,'healthyTests':1,'targetTests':1,
            'controls':len(groups[0]),'targets':5,'denseVertices':N+7,
            'observedLogicalBytesPerDenseQuery':(128 if old else 28)*(N+7),
            'actualMarkerSha256':sha(('\n'.join(sum(groups,[]))+'\n').encode()),
            'literalBehaviorSha256':sha(('\n'.join(literals)+'\n').encode())}

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--phase',choices=['old','new'],required=True)
    p.add_argument('--stdout',type=Path,required=True);p.add_argument('--stderr',type=Path,required=True)
    p.add_argument('--exit',type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(verify(a.phase,a.stdout.read_bytes(),a.stderr.read_bytes(),int(a.exit.read_text().strip())),sort_keys=True,separators=(',',':')))
if __name__=='__main__':main()
