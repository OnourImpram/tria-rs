#!/usr/bin/env python3
"""Complete independent raw verifier; pure synthetic is not rendering evidence."""
import argparse,hashlib,json,math,struct
from pathlib import Path
import oracle

H=lambda b:hashlib.sha256(b).hexdigest()
PROFILES=('debug','release');WORKERS=(1,4)
CASES=oracle.CASES
DENIALS=['ordinal','duplicate','request-cap']+[f'{kind}-color-{n}' for n in ('nan','inf','negative','high') for kind in ('smooth','exp')]+[f'range-{n}' for n in ('nan','inf','negative','equal','reversed','high')]+[f'density-{n}' for n in ('nan','inf','negative','high')]+'''physical toon normal blend alpha alpha-mask double-sided transmission coat sheen iridescence anisotropy base-map normal-map mr-map ao-map emission-map matcap radiance reflected selected caster lines morph skin-stream active-skin vertex-alpha near-clipped far-clipped behind-camera ambient point shadow-pass exposure tone-map taa jitter combined-only incoherent-eye global-nan global-reversed global-negative global-high frame-first hidden-invalid late-invalid'''.split()
assert len(DENIALS)==67==len(set(DENIALS))
SENTINEL=(bytes([37,19,71,43])*4096,struct.pack('<I',0x7fc02345)*4096)
EXPECTED=Path(__file__).with_name('expected.json')
def roles(mode):
    for c in CASES:
        yield 'old-'+c,c,False
        if c not in oracle.UNBAKED:yield 'baked-'+c,c,True
    if mode=='corrected':
        for c in CASES: yield 'desired-'+c,c,True
        yield 'desired-empty','smooth-mid',False
        yield 'atomic-sentinel',None,None
def markers(mode):
    out=[f'R95_FOG_LEGACY case={c} workers={w} old_baked_raw=exact' for w in WORKERS for c in CASES]
    if mode=='corrected':
        out.extend(f'R95_FOG_DESIRED case={c} workers={w} fog_depth_queries=exact' for w in WORKERS for c in (*CASES,'empty'))
        out.extend(f'R95_FOG_DENIAL case={n} workers={w} typed=exact atomic=exact' for n in DENIALS for w in WORKERS)
        out.extend(f'R95_FOG_ATOMIC workers={w} target=exact' for w in WORKERS)
    return out
def names(mode):return {f'{p}/{role}-w{w}.{ext}' for p in PROFILES for role,_,_ in roles(mode) for w in WORKERS for ext in ('rgba','depth')}
def check(mode,files):
    assert json.loads(EXPECTED.read_bytes())==oracle.plan()
    assert len(files)==(496 if mode=='old' else 768) and set(files)==names(mode)
    rows={};pairs={};maximum=0.
    for role,c,want in roles(mode):
        ref,zref=SENTINEL if c is None else oracle.frame(c,want)[:2]
        first=None
        for p in PROFILES:
            for w in WORKERS:
                key=f'{p}/{role}-w{w}';rgba=files[key+'.rgba'];z=files[key+'.depth']
                assert len(rgba)==len(z)==16384 and rgba==ref,(key,'complete RGBA')
                if c is None:assert z==zref
                else:
                    for i,(a,b) in enumerate(zip(struct.iter_unpack('<f',z),struct.iter_unpack('<f',zref),strict=True)):
                        a,b=a[0],b[0]
                        assert math.isfinite(a),(key,i,'finite depth')
                        if b==1.:assert z[4*i:4*i+4]==zref[4*i:4*i+4],(key,i,'clear depth literal')
                        else:
                            assert abs(a-b)<=2e-6,(key,i,a,b)
                            maximum=max(maximum,abs(a-b))
                if first is None:first=(rgba,z)
                else:assert first==(rgba,z),(key,'worker/profile raw literal')
                for ext,v in [('rgba',rgba),('depth',z)]:rows[key+'.'+ext]={'bytes':len(v),'sha256':H(v)}
        pairs[role]=first
    for c in CASES:
        old=pairs['old-'+c]
        if c not in oracle.UNBAKED:
            baked=pairs['baked-'+c];assert old[1]==baked[1],c
        target=pairs.get(('desired-'if mode=='corrected'else'baked-')+c)
        if target:
            assert old[1]==target[1],c
            if c not in ('two-bindings','ortho-equal-depth','perspective-equal-depth'):
                for y in range(64):assert old[0][(y*64+32)*4:(y+1)*64*4]==target[0][(y*64+32)*4:(y+1)*64*4],c
        if mode=='corrected' and c not in oracle.UNBAKED:assert pairs['baked-'+c]==pairs['desired-'+c],c
    t='desired-'if mode=='corrected'else'baked-'
    def pixel(k,x):return pairs[k][0][(32*64+x)*4:(32*64+x)*4+4]
    for c in ('ortho-equal-depth','perspective-equal-depth'):
        assert pixel('old-'+c,8)!=pixel('old-'+c,36)
        assert pixel(t+c,8)==pixel(t+c,36)
    for c in ('zero-density','negative-zero-density','replace-near'):
        assert pixel(t+c,8)==bytes((99,188,137,255)) and pixel('old-'+c,8)!=pixel(t+c,8)
    assert pixel(t+'hdr',8)==bytes((255,162,162,255))
    for c in ('hidden','smooth-below','smooth-near'):assert pairs['old-'+c]==pairs[t+c]
    assert pairs[t+'smooth-mid']==pairs[t+'scaled-model']==pairs[t+'vertex-color']
    assert pairs[t+'zero-density']==pairs[t+'negative-zero-density']
    if mode=='corrected':
        assert pairs['desired-empty']==pairs['old-smooth-mid']
        assert [c for c in CASES if pairs['old-'+c][0]!=pairs['desired-'+c][0]]==oracle.plan()['changed']
        assert len(oracle.plan()['changed'])==29
    return {'mode':mode,'completeRawCount':len(rows),'completeRawBytes':sum(r['bytes'] for r in rows.values()),'maximumAnalyticDepthDifference':maximum,'expectedMarkerCountPerProfile':len(markers(mode)),'literalProfilesWorkers':True,'raw':rows}
def synthetic(mode):
    f={}
    for role,c,want in roles(mode):
        rgba,z=SENTINEL if c is None else oracle.frame(c,want)[:2]
        for p in PROFILES:
            for w in WORKERS:
                f[f'{p}/{role}-w{w}.rgba']=rgba;f[f'{p}/{role}-w{w}.depth']=z
    return f
def self_test():
    for mode in ('old','corrected'):
        f=synthetic(mode);assert check(mode,f)['maximumAnalyticDepthDifference']==0.
        first=sorted(f)[0];bad=dict(f);bad.pop(first)
        for t in (bad,{**f,'debug/unmodeled-w1.rgba':b'0'},{**f,first:bytes([f[first][0]^1])+f[first][1:]},{**f,'debug/old-smooth-mid-w1.depth':b'\0'*16384}):
            try:check(mode,t)
            except AssertionError:pass
            else:raise AssertionError('malformed modeled raw accepted')
    assert len(markers('old'))==64 and len(markers('corrected'))==266
    print('R95_FOG_PURE_ORACLE_PASS panels=32 old=496 corrected=768 negative=8 actual_runtime=false')
def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('old','corrected'),nargs='?');p.add_argument('raw',type=Path,nargs='?');p.add_argument('--self-test',action='store_true');a=p.parse_args()
    if a.self_test:assert a.mode is None and a.raw is None;self_test();return
    assert a.mode and a.raw and a.raw.is_dir();assert all(not p.is_symlink() for p in a.raw.rglob('*'))
    print(json.dumps(check(a.mode,{p.relative_to(a.raw).as_posix():p.read_bytes() for p in a.raw.rglob('*') if p.is_file()}),sort_keys=True,indent=2))
if __name__=='__main__':main()
