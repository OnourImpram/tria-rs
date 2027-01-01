"""Independent IEEE-f32 legacy and f64 real-norm oracle for actual R107 vectors."""
import argparse
import hashlib
import json
import math
import re
import struct
from pathlib import Path

PINS = {'2':'de315b89dceb9a9988f356ac1f63e0fa385d11ed3abf615fc5f1b1943b4b556d',
        '4':'3c2bf9e575112617bbd1c6235d85cb85a90c23d390337d490e75c2ef01b82cbd'}
INF=0x7f800000
MAX=0x7f7fffff
NAN=0x7fc00000
NEG_ZERO=0x80000000
VECTOR=re.compile(r'R107_VECTOR (\w+) (\[[0-9, ]+\]) (\d+) (\d+) (OK|DEGENERATE|NONFINITE) (\[[0-9, ]+\]) (\[[0-9, ]+\])$')
ANGLE=re.compile(r'R107_ANGLE (\w+) (\[[0-9, ]+\]) (OK|DEGENERATE) (\d+)$')

def bits(v):
    try:return struct.unpack('<I',struct.pack('<f',v))[0]
    except OverflowError:return INF if v>0 else INF|NEG_ZERO

def value(w):return struct.unpack('<f',struct.pack('<I',w))[0]

def narrow(v):return value(bits(v))

def words(values):return list(map(bits,values))

def legacy(src):
    a=list(map(value,src))
    products=[narrow(x*x) for x in a]
    sq=products[0]
    for product in products[1:]:sq=narrow(sq+product)
    length=narrow(math.sqrt(sq))
    if sq<=narrow(narrow(1e-6)*narrow(1e-6)):
        return bits(sq),bits(length),'DEGENERATE',[0]*len(a)
    inv=narrow(1.0/length)
    return bits(sq),bits(length),'OK',words(x*inv for x in a)

def cases():
    target={}; healthy={}; invalid={}; angles={}
    for n,base in [(2,[-3,4]),(4,[-1,2,-2,4])]:
        pre=f'vec{n}'
        for label,exp in [('tiny_normal',-30),('subnormal_square',-75),('underflow_square',-90),
                          ('subnormal_input',-149),('overflow_square',100)]:
            target[pre+'_'+label]=words(math.ldexp(x,exp) for x in base)
        target[pre+'_max_axis']=[MAX|NEG_ZERO,NEG_ZERO] if n==2 else [NEG_ZERO,0,MAX|NEG_ZERO,NEG_ZERO]
        target[pre+'_true_overflow']=[MAX,MAX|NEG_ZERO]*(n//2)
        ordinary=([[3,-4],[-0.0,1],[.3,-.7]] if n==2 else [[1,-2,2,-4],[-0.0,0,-0.0,1],[.3,-.7,.2,-.1]])
        for i,row in enumerate(ordinary+[ [math.ldexp(x,-17) for x in base], [math.ldexp(x,60) for x in base] ]):
            healthy[f'healthy_{pre}_{i}']=words(row)
        invalid[f'invalid_{pre}_0']=[NEG_ZERO,0]*(n//2)
        invalid[f'invalid_{pre}_1']=[NAN,bits(1)]+[0]*(n-2)
        invalid[f'invalid_{pre}_2']=[0,INF]+[0]*(n-2)
        if n==2:invalid[f'invalid_{pre}_3']=[INF|NEG_ZERO,bits(1)]
        else:
            invalid[f'invalid_{pre}_3']=[0,0,INF|NEG_ZERO,bits(1)]
            invalid[f'invalid_{pre}_4']=[0,0,bits(1),NAN]
    angles['vec2_angle_tiny']=[bits(math.ldexp(1,-90)),NEG_ZERO]
    angles['vec2_angle_huge']=[MAX,NEG_ZERO]
    return target,healthy,invalid,angles

T,H,I,A=cases()
def raw(path):
    vectors={};angles={}
    for line in path.read_text().splitlines():
        if 'R107_VECTOR ' in line:
            m=VECTOR.search(line);assert m,line
            name,src,sq,length,status,norm,lossy=m.groups()
            assert name not in vectors
            vectors[name]=[json.loads(src),int(sq),int(length),status,json.loads(norm),json.loads(lossy)]
        elif 'R107_ANGLE ' in line:
            m=ANGLE.search(line);assert m,line
            name,src,status,word=m.groups();assert name not in angles
            angles[name]=[json.loads(src),status,int(word)]
    assert set(vectors)==T.keys()|H.keys()|I.keys() and set(angles)==A.keys()
    return vectors,angles

def checks(mode,path,err,exit_file,reference):
    out=path.read_text();stderr=err.read_text()
    expected=set(T)|set(A) if mode=='old' else set()
    assert exit_file.read_text().strip()==('101' if expected else '0')
    assert re.findall(r'^running (\d+) tests$',out,re.M)==['20']
    summary=re.findall(r'^test result: (\w+)\. (\d+) passed; (\d+) failed; 0 ignored; 0 measured; 0 filtered out;',out,re.M)
    assert summary==[('FAILED','4','16') if expected else ('ok','20','0')],summary
    # Each valid/invalid test prints at least one row, so use exact failure list and all named starts.
    names=re.findall(r'^test (\w+) \.\.\. ',out,re.M)
    assert len(names)==20 and set(names)==set(T)|set(A)|{'healthy_vec2','healthy_vec4','invalid_vec2','invalid_vec4'}
    failed=set(re.findall(r'^    (\w+)$',out,re.M))
    assert failed==expected,failed
    panics=re.findall(r"thread '(\w+)' \([^\n]*?\) panicked at ",stderr)
    # Rust versions differ in whether the numeric thread ID appears.
    if not panics:panics=re.findall(r"thread '(\w+)' panicked at ",stderr)
    assert len(panics)==len(expected) and set(panics)==expected,panics
    if expected:
        # Every targeted panic must be from the intended vector/parallel assertion.
        assert len(re.findall(r'R107 target (?:Euclidean length|finite nonzero direction|normalized component|scale-invariant parallel angle)',stderr))==16
    vectors,angles=raw(path)
    for name,row in vectors.items():
        src,sq,length,status,norm,lossy=row
        assert len(src)==len(norm)==len(lossy)
        if name in I:
            assert src==I[name] or (all((x==y or math.isnan(value(x)) and math.isnan(value(y))) for x,y in zip(src,I[name])))
            assert status==('DEGENERATE' if name.endswith('_0') else 'NONFINITE')
            assert norm==lossy==[0]*len(src)
            vals=list(map(value,src))
            if all(x==0 for x in vals):assert sq==length==0
            elif any(math.isnan(x) for x in vals):assert math.isnan(value(sq)) and math.isnan(value(length))
            else:assert sq==length==INF
            continue
        assert src==(T|H)[name]
        esq,elen,estatus,enorm=legacy(src)
        assert sq==esq # squared norm remains the old f32 contract
        a=list(map(value,src)); real=math.sqrt(sum(x*x for x in a)); unit=[x/real for x in a]
        rr=reference['records'][name]
        assert rr['source']==src and abs(rr['length']/real-1)<=2e-15
        assert max(abs(x-y) for x,y in zip(rr['unit'],unit))<=2e-15
        if name in H or mode=='old':
            assert [length,status,norm,lossy]==[elen,estatus,enorm,enorm],name
            if name in T:
                assert status!='OK' or max(abs(value(x)-y) for x,y in zip(norm,unit))>3e-7,name
        else:
            expected_length=bits(real)
            assert length==INF if expected_length==INF else length<=INF-1 and length>0 and abs(length-expected_length)<=2,name
            assert status=='OK' and norm==lossy
            assert max(abs(value(x)-y) for x,y in zip(norm,unit))<=3e-7,name
            assert abs(sum(value(x)**2 for x in norm)-1)<=6e-7,name
            for w,e in zip(norm,unit):
                if e==0:assert w==bits(e),name
    for name,(source,status,word) in angles.items():
        assert source==A[name] and reference['angles'][name]['source']==source
        assert abs(reference['angles'][name]['value'])<=1e-7
        assert (status,word)==(('DEGENERATE',0) if name.endswith('tiny') else ('OK',bits(math.pi/2))) if mode=='old' else (status,word)==('OK',0)
    return vectors,angles

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    p=argparse.ArgumentParser()
    p.add_argument('mode',choices=['old','new'])
    for name in ('debug','debug_stderr','debug_exit','release','release_stderr','release_exit','reference'):p.add_argument(name,type=Path)
    a=p.parse_args();ref=json.loads(a.reference.read_text())
    assert ref['version']=='0.188.0' and ref['pins']==PINS
    assert set(ref['records'])==set(T)|set(H) and set(ref['angles'])==set(A)
    d,da=checks(a.mode,a.debug,a.debug_stderr,a.debug_exit,ref)
    r,ra=checks(a.mode,a.release,a.release_stderr,a.release_exit,ref)
    assert da==ra
    for k in T.keys()|H.keys():assert d[k]==r[k],k
    print(json.dumps(dict(mode=a.mode,targetVectorRows=len(T),targetAngleRows=len(A),healthyRows=len(H),invalidRows=len(I),
                          debugSha256=sha(a.debug),releaseSha256=sha(a.release),referenceSha256=sha(a.reference),records=d,angles=da),sort_keys=True))
if __name__=='__main__':main()
