#!/usr/bin/env python3
"""Pure independent raw guard. Only hosted captured bytes can establish actual."""
import argparse,hashlib,json,math,struct
from pathlib import Path
import oracle
H=lambda b:hashlib.sha256(b).hexdigest()
PROFILES=('debug','release');WORKERS=(1,4)
DENIALS='ordinal duplicate request-cap vertex-cap index-cap physical toon unlit legacy-unlit depth blend alpha mask transmission coat sheen iridescence anisotropy normal-map mr-map ao-map emission-map matcap radiance filter alpha-texel stored-mip active-mip compressed chart-transform chart-uv reflected selected caster lines morph skin-stream active-skin vertex-alpha first-degenerate second-degenerate eye-on-plane world-bound near-outside far-outside behind-eye ambient point shadow-pass fog exposure tone-map taa jitter combined-only incoherent-eye frame-first hidden-invalid late-invalid'.split()
assert len(DENIALS)==len(set(DENIALS))==59
SENTINEL=(bytes([37,19,71,43])*4096,struct.pack('<I',0x7fc02345)*4096)
def roles(mode):
    for c in oracle.C:
        yield 'old-'+c,c,False
        yield 'baked-'+c,c,True
    if mode=='corrected':
        for c in oracle.C: yield 'desired-'+c,c,True
        yield 'desired-empty','normal-wedge',False
        yield 'atomic-sentinel',None,None
        yield 'atomic-populated','normal-wedge',False
def markers(mode):
    out=[f'R96_FLAT_LEGACY case={c} workers={w} old_baked_complete=exact' for w in WORKERS for c in oracle.C]
    if mode=='corrected':
        out.extend(f'R96_FLAT_DESIRED case={c} workers={w} face_color_depth_queries=exact'for w in WORKERS for c in (*oracle.C,'empty'))
        out.extend(f'R96_FLAT_DENIAL case={n} workers={w} typed=exact atomic_two_targets=exact' for n in DENIALS for w in WORKERS)
        out.extend(f'R96_FLAT_ATOMIC workers={w} sentinel_and_populated=exact' for w in WORKERS)
    return out
def names(mode):return {f'{p}/{role}-w{w}.{e}'for p in PROFILES for role,_,_ in roles(mode) for w in WORKERS for e in ('rgba','depth')}
def check(mode,files):
    exp=oracle.plan();assert exp==json.loads(Path(__file__).with_name('expected.json').read_bytes())
    assert set(files)==names(mode) and len(files)==(272 if mode=='old' else 432)
    pairs={};rows={};maximum=0.
    for role,c,want in roles(mode):
        ref,zref=SENTINEL if c is None else oracle.frame(c,want)[:2]
        first=None
        for p in PROFILES:
            for w in WORKERS:
                key=f'{p}/{role}-w{w}';rgb=files[key+'.rgba'];z=files[key+'.depth']
                assert len(rgb)==len(z)==16384 and rgb==ref,(key,'full RGBA')
                if c is None:assert z==zref
                else:
                    for i,(a,b) in enumerate(zip(struct.iter_unpack('<f',z),struct.iter_unpack('<f',zref),strict=True)):
                        a,b=a[0],b[0];assert math.isfinite(a),(key,i,'finite')
                        if b==1.:assert z[4*i:4*i+4]==zref[4*i:4*i+4],(key,i,'clear literal')
                        else:assert abs(a-b)<=2e-6,(key,i,a,b);maximum=max(maximum,abs(a-b))
                if first is None:first=rgb,z
                else:assert first==(rgb,z),(key,'worker/profile literal')
                for e,v in (('rgba',rgb),('depth',z)):rows[key+'.'+e]={'bytes':len(v),'sha256':H(v)}
        pairs[role]=first
    for c in oracle.C:
        old=pairs['old-'+c];baked=pairs['baked-'+c];assert old[1]==baked[1],c
        assert (old[0]!=baked[0])==(c in exp['changed']),c
        if mode=='corrected':assert pairs['desired-'+c]==baked,c
    if mode=='corrected':
        assert pairs['desired-empty']==pairs['atomic-populated']==pairs['old-normal-wedge']
        def pixel(k,x):return pairs[k][0][4*(32*64+x):4*(32*64+x+1)]
        assert pixel('desired-normal-wedge',16)==bytes((57,128,234,255))
        assert pixel('desired-normal-wedge',48)==bytes((198,128,234,255))
        assert pixel('desired-lit-wedge',16)==bytes((92,65,45,255))
        assert pixel('desired-lit-wedge',48)==bytes((153,111,80,255))
        assert pixel('desired-shared-one',42)==bytes((128,128,255,255))
    return {'mode':mode,'completeRawCount':len(rows),'completeRawBytes':sum(r['bytes']for r in rows.values()),'maximumAnalyticDepthDifference':maximum,'literalWorkersProfiles':True,'expectedMarkersPerProfile':len(markers(mode)),'raw':rows}
def synthetic(mode):
    f={}
    for role,c,want in roles(mode):
        rgb,z=SENTINEL if c is None else oracle.frame(c,want)[:2]
        for p in PROFILES:
            for w in WORKERS:
                f[f'{p}/{role}-w{w}.rgba']=rgb;f[f'{p}/{role}-w{w}.depth']=z
    return f
def self_test():
    for mode in ('old','corrected'):
        f=synthetic(mode);assert check(mode,f)['maximumAnalyticDepthDifference']==0.
        first=sorted(f)[0];bad=dict(f);bad.pop(first)
        for t in (bad,{**f,'debug/unmodeled-w1.rgba':b'0'},{**f,first:bytes([f[first][0]^1])+f[first][1:]},{**f,'debug/old-normal-wedge-w1.depth':b'\0'*16384}):
            try:check(mode,t)
            except AssertionError:pass
            else:raise AssertionError('malformed modeled raw accepted')
    assert len(markers('old'))==34 and len(markers('corrected'))==190
    print('R96_FLAT_PURE_ORACLE_PASS panels=17 old=272 corrected=432 negative=8 actual_runtime=false')
def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=('old','corrected'),nargs='?');p.add_argument('raw',type=Path,nargs='?');p.add_argument('--self-test',action='store_true');a=p.parse_args()
    if a.self_test:assert a.mode is None and a.raw is None;self_test();return
    assert a.mode and a.raw and a.raw.is_dir() and all(not p.is_symlink()for p in a.raw.rglob('*'))
    print(json.dumps(check(a.mode,{p.relative_to(a.raw).as_posix():p.read_bytes()for p in a.raw.rglob('*')if p.is_file()}),sort_keys=True,indent=2))
if __name__=='__main__':main()
