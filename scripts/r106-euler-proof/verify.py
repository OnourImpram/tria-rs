"""Strict R106 actual Rust/official Three evidence verification (no native rebuild)."""
import argparse
import hashlib
import json
import math
import re
import struct
from pathlib import Path

ORDERS = dict(XYZ=((0,1,2), 2, 6), YXZ=((1,0,2), 2, 7),
              ZXY=((2,0,1), 1, 5), ZYX=((2,1,0), 0, 2),
              YZX=((1,2,0), 0, 1), XZY=((0,2,1), 1, 3))
CASES = dict(gap=(.001,0x3f7ffff8,False,1e-4),
             boundary=(1/2048,0x3f7ffffe,False,1e-4),
             ordinary=(.6,None,False,1e-5),
             outer=(.002,0x3f7fffde,False,1e-4),
             inner=(.0003,0x3f7fffff,True,5e-4),
             singular=(0,0x3f800000,True,1e-5),
             clamp=(0,0x3f800001,True,1e-5))
PIN = '1ef0d4bd26e43c263223bbfef06263d2b44b18e1821072e06064d08680660f27'
TARGET = {'gap','boundary'}
PATTERN = re.compile(r'R106_EULER (\w+) (\w+) (-?1) ((?:[a-f0-9]{8} ){11}[a-f0-9]{8})$')


def read(word):
    return struct.unpack('<f', struct.pack('<I', int(word,16)))[0]


def narrow(x):
    return struct.unpack('<f', struct.pack('<f',x))[0]


def compose(seq, a):
    m = [[1.,0.,0.],[0.,1.,0.],[0.,0.,1.]]
    for k in seq:
        s,c=math.sin(a[k]),math.cos(a[k])
        b=([[1,0,0],[0,c,-s],[0,s,c]], [[c,0,s],[0,1,0],[-s,0,c]],
           [[c,-s,0],[s,c,0],[0,0,1]])[k]
        m=[[sum(m[r][j]*b[j][col] for j in range(3)) for col in range(3)] for r in range(3)]
    return [m[r][c] for c in range(3) for r in range(3)]


def error(seq, angles, src):
    return max(abs(x-y) for x,y in zip(compose(seq,angles),src,strict=True))


def native(path):
    result={}
    for line in path.read_text().splitlines():
        if 'R106_EULER ' not in line:
            continue
        match=PATTERN.search(line)
        assert match, line
        name,order,sign,words=match.groups()
        key=f'{name}:{order}:{sign}'
        assert key not in result
        result[key]=words.split()
    assert set(result)=={f'{name}:{order}:{sgn}' for name in CASES for order in ORDERS for sgn in (-1,1)}
    return result


def main():
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['old','new'])
    p.add_argument('debug',type=Path)
    p.add_argument('release',type=Path)
    p.add_argument('reference',type=Path)
    args=p.parse_args()
    debug=native(args.debug)
    assert native(args.release)==debug, 'debug/release source or angle words differ'
    official=json.loads(args.reference.read_text())
    assert official['version']=='0.188.0' and official['sourceSha256']==PIN
    assert len(official['records'])==84
    rows={r['key']:r for r in official['records']}
    assert set(rows)==set(debug)
    names={f'{order.lower()}_{side}' for order in ORDERS for side in ('negative','positive')}
    for file in (args.debug,args.release):
        out=file.read_text()
        want='12 failed' if args.mode=='old' else '0 failed'
        assert f'{6 if args.mode=="old" else 18} passed; {want}' in out
        failed=set(re.findall(r'^    (\w+)$',out,re.M))
        assert failed==(names if args.mode=='old' else set()), failed
    records=[]
    for key,words in sorted(debug.items()):
        name,order,sgn=key.split(':')
        seq,zero,pivot_i=ORDERS[order]
        delta,pivot_bits,canonical,cap=CASES[name]
        source=list(map(read,words[:9])); angles=list(map(read,words[9:]))
        assert all(map(math.isfinite,source+angles))
        expected=[.7,-.8,.9]
        expected[seq[1]]=int(sgn)*(math.pi/2-delta)
        source_expected=list(map(narrow,compose(seq,expected)))
        if name=='clamp':
            source_expected[pivot_i]=math.copysign(read('3f800001'),source_expected[pivot_i])
        assert max(abs(a-b) for a,b in zip(source_expected,source,strict=True))<2e-7
        if pivot_bits is not None:
            assert int(words[pivot_i],16)&0x7fffffff==pivot_bits
        assert rows[key]['source']==words[:9]
        ref=rows[key]['angles']
        assert len(ref)==3 and all(map(math.isfinite,ref))
        ref_err=error(seq,ref,source); actual_err=error(seq,angles,source)
        assert ref_err<cap,(key,ref_err)
        if name in TARGET and args.mode=='old':
            assert words[9+zero]=='00000000' and actual_err>cap, (key,actual_err)
            assert abs(ref[zero]-expected[zero])<1e-6
        else:
            assert actual_err<cap,(key,actual_err)
            assert max(abs(a-b) for a,b in zip(angles,ref,strict=True))<2e-6
            if canonical:
                assert words[9+zero]=='00000000' and ref[zero]==0.0
            else:
                assert abs(angles[zero]-expected[zero])<1e-4
        records.append(dict(key=key,source=words[:9],angles=words[9:],actualError=actual_err,referenceError=ref_err))
    print(json.dumps(dict(mode=args.mode,targetRows=24,healthyRows=60,records=records,
                          debugSha256=hashlib.sha256(args.debug.read_bytes()).hexdigest(),
                          releaseSha256=hashlib.sha256(args.release.read_bytes()).hexdigest(),
                          referenceSha256=hashlib.sha256(args.reference.read_bytes()).hexdigest()),sort_keys=True))


if __name__=='__main__':
    main()
