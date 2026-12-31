#!/usr/bin/env python3
import argparse, hashlib, json, math, pathlib, re, struct

A=(0.,0.,0.);B=(1.,1.,.5);C=(2.,0.,-.5);D=(3.,2.,1.)
TARGETS={
    'predecessor':[A,A,B,C,D],
    'successor':[A,B,C,C,D],
    'both':[A,A,B,B,D],
    'reverse_mirror':[A,A,B,C,D],
    'closed':[B,B,C,A,A],
}
CONTROLS=('ordinary','tiny_outer','tiny_outer_above','active_duplicate')
MODES=('centripetal','chordal')
TESTS={'repeated_predecessor','repeated_successor','repeated_both','repeated_reversed_mirrored','repeated_closed_seam','preserve_legacy_controls'}
TAR='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'
SOURCE='175bf59e21fc5dec3f1744d1c5d229fb53438904f61f6a77a038e6af36dc3ddb'

def read(p):return pathlib.Path(p).read_bytes()
def digest(b):return hashlib.sha256(b).hexdigest()
def f32(x):return struct.unpack('>f',struct.pack('>f',x))[0]
def reference(name,mode,i):
    p=TARGETS[name]
    u=i*.25
    t=.25+i*.0625
    if name=='reverse_mirror':
        p=[(-x,y,-z) for x,y,z in reversed(p)]
        t=1-t
    if name=='closed':
        t=f32((4+u)/5)
    n=len(p);closed=name=='closed';scaled=t*(n if closed else n-1)
    k=min(math.floor(scaled),(n if closed else n-1)-1);u=scaled-k
    l=p[k];r=p[(k+1)%n]
    a=p[(k-1)%n] if closed or k else tuple(2*x-y for x,y in zip(l,r))
    d=p[(k+2)%n] if closed or k+2<n else tuple(2*y-x for x,y in zip(l,r))
    alpha=.5 if mode=='centripetal' else 1.
    h=[math.dist(x,y)**alpha for x,y in [(a,l),(l,r),(r,d)]]
    # Endpoints need no interval normalization; closed t=1 remains same point.
    if u==0:return t,l
    if u==1:return t,r
    assert h[1]>1e-4 and (h[0]==0 or h[2]==0), (name,i,h)
    h0,h1,h2=h
    if h0==0:h0=h1
    if h2==0:h2=h1
    out=[]
    for x,y,z,w in zip(a,l,r,d):
        s0=(y-x)/h0;s1=(z-y)/h1;s2=(w-z)/h2
        m0=h1*(h1*s0+h0*s1)/(h0+h1)
        m1=h1*(h2*s1+h1*s2)/(h1+h2)
        out.append((2*u**3-3*u**2+1)*y+(u**3-2*u**2+u)*m0+(-2*u**3+3*u**2)*z+(u**3-u**2)*m1)
    return t,out
def err(a,b):return max(abs(x-y) for x,y in zip(a,b))
def keys():
    return ({(n,m,i) for n in TARGETS for m in MODES for i in range(5)}
           |{(n,m,i) for n in CONTROLS for m in MODES for i in range(4)}
           |{('uniform','uniform',i) for i in range(5)})
def raw_rows(stdout):
    rows={}
    for name,mode,num,*words in re.findall(r'R104_RAW (\w+) (\w+) (\d+) ([0-9a-f]{8}) ([0-9a-f]{8}) ([0-9a-f]{8})',stdout):
        k=(name,mode,int(num))
        assert k not in rows
        vals=tuple(struct.unpack('>f',bytes.fromhex(s))[0] for s in words)
        assert all(map(math.isfinite,vals)),k
        rows[k]=(tuple(words),vals)
    assert rows.keys()==keys(),(len(rows),keys()-rows.keys(),rows.keys()-keys())
    return rows
def main():
    p=argparse.ArgumentParser()
    for n in ['stdout','stderr','exit','output']:p.add_argument('--'+n,required=True)
    p.add_argument('--mode',choices=['old','corrected'],required=True)
    p.add_argument('--reference');p.add_argument('--prior-stdout')
    a=p.parse_args();stdout=read(a.stdout);stderr=read(a.stderr);code=int(read(a.exit))
    s=stdout.decode();e=stderr.decode()
    rows=raw_rows(s); results={}
    for name in TESTS:
        found=re.findall(r'test '+re.escape(name)+r' \.\.\. (?:R104_RAW[^\n]*\n(?:R104_RAW[^\n]*\n)*)?(ok|FAILED)',s)
        assert len(found)==1,(name,found)
        results[name]=found[0]
    want_old=a.mode=='old'
    assert code==(101 if want_old else 0)
    assert results['preserve_legacy_controls']=='ok'
    assert all(results[n]==('FAILED' if want_old else 'ok') for n in TESTS-{'preserve_legacy_controls'})
    assert ('test result: FAILED. 1 passed; 5 failed' if want_old else 'test result: ok. 6 passed; 0 failed') in s
    if want_old:
        for name in TARGETS:
            assert (s+e).count('R104_REPEATED_NEIGHBOR_REQUIRED '+name)==1
    else:assert 'R104_REPEATED_NEIGHBOR_REQUIRED' not in s+e
    maxerr={}
    for name in TARGETS:
        for mode in MODES:
            vals=[err(rows[(name,mode,i)][1],reference(name,mode,i)[1]) for i in range(5)]
            assert max(vals)>.01 if want_old else max(vals)<2e-5,(name,mode,vals)
            assert vals[0]<2e-5 and vals[-1]<2e-5,(name,mode,vals)
            maxerr[name+'/'+mode]=max(vals)
    for mode in MODES:
        for i in range(5):
            x,y,z=rows[('predecessor',mode,i)][1]
            assert err((-x,y,-z),rows[('reverse_mirror',mode,i)][1])<3e-5
    prior=None
    if a.prior_stdout:
        prior_raw=read(a.prior_stdout);prior=digest(prior_raw)
        old_rows=raw_rows(prior_raw.decode())
        for k in rows:
            if k[0] not in TARGETS:assert rows[k][0]==old_rows[k][0],k
    ref=None
    if a.reference:
        b=read(a.reference);r=[json.loads(x) for x in b.splitlines()];ref=digest(b)
        assert r.pop(0)==dict(type='source',version='0.188.0',tar=TAR,source=SOURCE)
        seen=set()
        for x in r:
            k=(x['name'],x['mode'],x['i']);assert k not in seen;seen.add(k)
            expected_t,expected=reference(*k)
            assert x['type']=='point' and x['t']==expected_t and len(x['value'])==3
            assert all(map(math.isfinite,x['value'])) and err(x['value'],expected)<1e-10
        assert seen=={k for k in rows if k[0] in TARGETS}
    print(f'R104 {a.mode}: targets={len(TARGETS)} controls=37 rows={len(rows)}')
    pathlib.Path(a.output).write_text(json.dumps(dict(mode=a.mode,stdout=digest(stdout),stderr=digest(stderr),exit=code,raw_rows=len(rows),results=results,max_errors=maxerr,prior=prior,reference=ref),sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
