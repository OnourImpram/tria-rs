#!/usr/bin/env python3
"""Independent raw, actual installed-package browser corroboration verifier."""
import argparse, hashlib, json, pathlib
from PIL import Image
def digest(b):return {'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
def read_json(p):return json.loads(p.read_bytes())
def main():
    p=argparse.ArgumentParser();p.add_argument('--evidence',type=pathlib.Path,required=True);p.add_argument('--package',type=pathlib.Path,required=True);p.add_argument('--expect',choices=['old','desired'],required=True);p.add_argument('--runner-exit',type=int,required=True)
    a=p.parse_args();r=read_json(a.evidence/'report.json')
    assert r['schema']=='tria-r109-webgl2-genuine-browser-generation-v2' and r['browser'] and '--use-angle=swiftshader' in r['flags']
    expected_exit=1 if a.expect=='old' else 0
    assert a.runner_exit==r['exit']==expected_exit
    assert r['status']==('OBSERVED_STALE_PUBLICATION_OLD' if a.expect=='old' else 'OBSERVED_CORRECTED')
    assert r['packageFiles']=={n:digest((a.package/n).read_bytes())for n in ['dist/gpu.js','wasm/tria_wasm_gpu.js','wasm/tria_wasm_gpu_bg.wasm']}
    names=['returned-before-publication','held-until-publication','ordinary-single-return'];seen={'report.json'}
    assert [q['case'] for q in r['cases']]==names
    for i,(name,row) in enumerate(zip(names,r['cases'])):
        d=a.evidence/name;seen.add(name+'/case-report.json')
        assert row==read_json(d/'case-report.json') and row['errors']==row['external']==row['http']==[]
        assert row['barrierObserved'] and row['controlsPass']
        h=row['held'];o=h['opens'][1]
        assert h['state']=='restoring' and h['generation']==1 and len(h['opens'])==2 and o['index']==2 and o['returnedActual'] and not o['published'] and o['generation']==1 and 'WebGL2' in o['label']
        assert row['first']['engine']==h['engine']==row['settled']['state']['engine']
        s=row['settled']['state'];assert s['opens'][1]['published'] and s['opens'][1]['nativeReturnedMs']<=s['opens'][1]['publishedMs']
        if i<2:
            q=row['second'];assert q['generation']==2 and q['state']=='restoring' and q['engine']==h['engine'] and len(q['opens'])==2 and not q['opens'][1]['published']
            assert q['events'][-1]['ms']<=s['opens'][1]['publishedMs']
            if a.expect=='old':
                assert row['status']=='STALE_FALSE_READY' and row['settled']['outcome']['ok'] and s['state']=='ready' and s['nativeLost']==bool(i)
            else:
                assert row['status']=='STALE_REJECTED_FRESH_RECOVERY' and not row['settled']['outcome']['ok'] and row['settled']['outcome']['typed'] and s['state']=='lost' and s['error']['code']==row['settled']['outcome']['error']['code']=='device_lost'
                assert not [c for c in s['callbacks'] if c['kind']=='restored']
            recovery=row['recovery'];assert recovery['state']=='ready' and len(recovery['opens'])==3 and recovery['opens'][2]['generation']==2 and recovery['opens'][2]['returnedActual'] and recovery['opens'][2]['published']
        else:
            assert row['status']=='ORDINARY_READY' and s['state']=='ready' and row['settled']['outcome']['ok']
        probes=row['final']['glErrorProbes']
        old_disposal=[p for p in probes if p['oldDisposal']]
        assert len(old_disposal)==(1 if i<2 and a.expect=='old' else 0)
        assert row['oldDisposalOnlyDiagnostic']==(old_disposal[0] if old_disposal else None)
        assert [p['stage'] for p in probes].count('before-stale-publication')==1
        assert [p['stage'] for p in probes].count('after-stale-publication')==1
        for probe in probes:
            assert probe['desired']==probe['canvas']==[65,65]
            if probe['nativeLost']:
                assert probe['codes'] is None and not probe['oldDisposal']
                assert probe['stage'] in ['before-stale-publication','after-stale-publication'] and i==1
            elif probe['oldDisposal']:
                assert probe['stage']=='after-old-stale-owner-free' and probe['generation']==2
                codes=probe['codes']
                assert 1<=len(codes)<=8 and codes[-1]==0 and all(x==1282 for x in codes[:-1])
            else:
                assert probe['codes']==[0],probe
        if i<2:
            stages=[p['stage'] for p in probes]
            assert stages.count('before-recovery')==1
            expected='after-old-fresh-owner-create' if a.expect=='old' else 'after-desired-same-owner-restore'
            assert stages.count(expected)==1 and stages.index('before-recovery')<stages.index(expected)
            if old_disposal:assert stages.index('before-recovery')<stages.index('after-old-stale-owner-free')<stages.index(expected)
        events=row['final']['events'];assert len(events)==(4 if i<2 else 2)
        for j,e in enumerate(events):
            assert e['isTrusted'] and e['generation']==j//2+1 and e['nativeLost']==(j%2==0)
            assert e['type']==('webglcontextlost' if j%2==0 else 'webglcontextrestored')
            if j%2==0:assert e['defaultPrevented']
        assert [f['name'] for f in row['frames']]==['initial','recovered','fresh-reference']
        baseline=None
        for f in row['frames']:
            n=f['name'];paths={k:d/(n+ext)for k,ext in [('png','.png'),('gpu','-gpu.rgba'),('cpu','-cpu.rgba'),('scene','.scene.json')]}
            for path in paths.values():assert path.is_file() and not path.is_symlink();seen.add(str(path.relative_to(a.evidence)))
            b={k:v.read_bytes()for k,v in paths.items()}
            assert f['before']+2==f['after'] and f['fence']['kind']=='webgl2' and all(f['stats'][k]>0 for k in ['instances','triangles','drawCalls'])
            assert f['state']['state']=='ready' and f['state']['backend']=='webgl2' and not f['state']['nativeLost'] and f['state']['buffer']==[65,65]
            for k in b:assert {x:f[k][x] for x in ['bytes','sha256']}==digest(b[k])
            with Image.open(paths['png']) as png:assert png.size==(65,65) and png.convert('RGBA').tobytes()==b['gpu']
            for k in ['gpu','cpu']:
                assert len(b[k])==65*65*4
                covered=sum(tuple(b[k][j:j+4])!=(0,0,0,255)for j in range(0,len(b[k]),4))
                center=list(b[k][4*(32*65+32):4*(32*65+32)+4])
                assert covered==f[k]['covered'] and 0<covered<65*65 and center==f[k]['center'] and all(abs(x-y)<=5 for x,y in zip(center,[0,0,255,255]))
            selected=[b[k]for k in ['cpu','gpu','scene']]
            if baseline is None:baseline=selected
            else:assert selected==baseline
    assert {str(x.relative_to(a.evidence))for x in a.evidence.rglob('*')if x.is_file()}==seen
    print(json.dumps({'schema':'tria-r109-genuine-gl2-generation-guard-v2','mode':a.expect,'cases':len(names),'trustedEvents':10,'actualFrames':9,'rawFiles':len(seen),'report':digest((a.evidence/'report.json').read_bytes())},sort_keys=True))
if __name__=='__main__':main()
