#!/usr/bin/env python3
"""Read genuine selected R19/R24 and strict pure library/Naga/ES300 logs."""
import argparse,json,re,runpy
from pathlib import Path
H=Path(__file__).resolve().parent;V=runpy.run_path(str(H/'verify-r72-mask-alpha-order.py'));need=V['need'];sha=V['sha']
I=json.loads((H/'retained-inventory.json').read_bytes())
def dump(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def row(b):return dict(bytes=len(b),sha256=sha(b))
def test_log(root,stem,expected,ignored):
    need((root/f'{stem}.exit').read_bytes()==b'0\n','actual retained selected exit '+stem)
    log=(root/f'{stem}.log').read_text();terms=[s for s in log.splitlines() if s.startswith('test result:')]
    need(len(terms)==1 and terms[0].startswith(f'test result: ok. {len(expected)} passed; 0 failed; {ignored} ignored; 0 measured; 0 filtered out;'),'actual retained exact terminal '+stem)
    names=re.findall(r'^test ([^ ]+) \.\.\. (.*)$',log,re.M)
    need(len(names)==len(expected)+ignored and len(set(n for n,_ in names))==len(names),'actual retained exact selected name inventory '+stem)
    ig=sorted(n for n,v in names if v.startswith('ignored'))
    passed=sorted(n for n,v in names if not v.startswith('ignored'))
    need(passed==sorted(expected) and len(ig)==ignored,'literal prior expected passing names '+stem)
    return log,dict(passed=passed,ignored=ig,terminal=terms[0],log=row((root/f'{stem}.log').read_bytes()))
def verify(root,source):
    r19,r19meta=test_log(root,'r19',I['expectedR19Pass'],0)
    lib,libmeta=test_log(root,'lib',I['expectedLibPass'],I['expectedLibIgnored'])
    wave,wavemeta=test_log(root,'wave0',I['expectedWave0Pass'],0)
    modes=['1×','4× MSAA','Tier1'];matrix={m:dict(triangle=0,styled=0,mip=0,shadowSelection=0,gradient=[],corner=[],warm=0,shared=0) for m in modes}
    for ln in r19.splitlines():
        match=re.search(r'Vulkan · (1×|4× MSAA|Tier1) (.*)$',ln)
        if not match:continue
        mode,s=match.groups();m=matrix[mode]
        if 'equal differs=' in s:
            need(s.endswith('equal differs=0, next_up leaks=0'),'retained zero threshold differences '+s)
            if s.startswith('shadow+selection '):
                q=re.search(r'lit/shade=(\d+)/(\d+); outlines=(\d+);',s);need(q and int(q[1])>int(q[2])+55 and int(q[3])>0,'actual meaningful shadow/selection')
                m['shadowSelection']+=1
            else:
                q=re.search(r'covered lower/equal/above=(\d+)/(\d+)/(\d+);',s);need(q and int(q[1])==int(q[2])>200 and int(q[3])==0,'actual exact lower/equal and above coverage')
                k='styled' if s.startswith('clipped styled line vertex half') else 'mip' if 'minified=' in s else 'triangle'
                m[k]+=1
        elif s.startswith('varying texture='):
            q=re.fullmatch(r'varying texture=(false|true): low/mid/high coverage (\d+)/(\d+)/(\d+)',s)
            need(q and int(q[2])>1000 and 100<int(q[3])<int(q[2]) and int(q[4])==0,'actual varying healthy threshold')
            m['gradient'].append(dict(texture=q[1],lower=int(q[2]),middle=int(q[3]),higher=int(q[4])))
        elif s.startswith('styled line alpha corners not exact: '):
            q=re.fullmatch(r'styled line alpha corners not exact: (\d+)/(\d+)',s);need(q and int(q[2])>0 and 0<=int(q[1])<=int(q[2]),'actual styled line corner witness')
            m['corner'].append([int(q[1]),int(q[2])])
        elif s=='uniform RGB/mips/filter scenarios and warm uniform→varying→uniform exact':m['warm']+=1
        elif s=='shared-mask varying RGB preserved; color edit/clear/restore images exact':m['shared']+=1
    for mode,m in matrix.items():
        shadow=0 if mode=='4× MSAA' else 5;shared=0 if mode=='4× MSAA' else 1
        need((m['triangle'],m['styled'],m['mip'],m['shadowSelection'],m['warm'],m['shared'],len(m['corner']))==(20,1,4,shadow,1,shared,1),'exact old R19/R24 selected mode inventory '+mode)
        need(sorted(x['texture'] for x in m['gradient'])==['false','true'],'both varying gradient controls '+mode)
    need(sum(m['triangle']+m['styled']+m['mip']+m['shadowSelection'] for m in matrix.values())==85,'exact retained 85 comparison rows')
    wgsl=re.findall(r'\[WGSL OK\] ([\w.]+) \((\d+) bytes\)',wave)
    shader_dir=source/'crates/tria-wgpu/shaders';expected_wgsl=['clustered_pbr_v5.wgsl','csm_shadow_v5.wgsl','gaussian_splat_v5.wgsl','particles_v4.wgsl','post_v4.wgsl','primitives.wgsl']
    need(sorted(n for n,_ in wgsl)==sorted(expected_wgsl),'all six strict live WGSL rows')
    for n,b in wgsl:
        count=(shader_dir/n).stat().st_size+((shader_dir/'local_lights_v5.wgsl').stat().st_size if n=='clustered_pbr_v5.wgsl' else 0)
        need(int(b)==count,'strict WGSL exact source byte count '+n)
    tier=re.findall(r'\[TIER1 ES300 OK\] ([\w:]+) \(ubos=(\d+), tex=(\d+), storage=(\d+), glsl=(\d+) B\)',wave)
    need(sorted(x[0] for x in tier)==I['expectedTier1Entries'],'literal 24 composed Tier1 ES300 entries')
    need(all(int(u)<=11 and int(t)<=16 and int(s)==0 and int(b)>0 for _,u,t,s,b in tier),'actual Tier1 resource limits')
    actual_depth={k:re.findall(r'\[PROBE_B_'+k+r'\] ok=(true|false)',wave) for k in ('DEPTH_1X_LOAD','DEPTH_1X_SAMPLE','DEPTH_MS_LOAD')}
    need(actual_depth=={'DEPTH_1X_LOAD':['false'],'DEPTH_1X_SAMPLE':['true'],'DEPTH_MS_LOAD':['false']},'expected isolated diagnostic depth capabilities')
    raw_probe=re.findall(r'\[PROBE_B (OK|ERR)\] ([\w.]+::[\w]+)',wave)
    need(len(raw_probe)==13 and len(set(n for _,n in raw_probe))==13,'all raw diagnostic probes present, separate from composed strict pass')
    for n in ('particles_v4.wgsl::vs_main','particles_v4.wgsl::fs_main','gaussian_splat_v5.wgsl::vs_splat','gaussian_splat_v5.wgsl::fs_splat'):need(('OK',n) in raw_probe,'required raw diagnostic '+n)
    return dict(verified=True,retainedR19Tests=r19meta,retainedComparisons=85,retainedByMode=matrix,library=libmeta,wave0=wavemeta,nagaLiveRows=[dict(shader=n,bytes=int(b)) for n,b in wgsl],tier1Entries=[dict(name=n,ubos=int(u),textures=int(t),storage=int(s),glslBytes=int(b)) for n,u,t,s,b in tier],depthDiagnostics=actual_depth,rawProbeDiagnostics=raw_probe,qualification='Existing actual strict source tests and recorded healthy/zero-difference controls. Raw ES300 diagnostics are not composed-shader admission; no hardware claim.')
def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--source',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();need(not a.out.exists(),'fresh retained receipt');r=verify(a.root,a.source);a.out.write_bytes(dump(r));print('R72_MASK_RETAINED_PASS r19=4 comparisons=85 lib=63 ignored=40 wave0=10 tier1=24')
if __name__=='__main__':main()
