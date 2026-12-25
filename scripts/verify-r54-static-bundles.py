"""R54 actual native direct/bundle encoder observations and byte-exact raw proof.
This reads preserved actual files only; it does not run or simulate a renderer.
"""
import argparse, hashlib, json, re
from pathlib import Path
if not __debug__:
    raise SystemExit('assertions required')
PATTERN=re.compile(r'R54_ROW mode=(\d) (\S+) expected=(Cold|Record|Replay|Fallback) direct=(\d+) created=(\d+) recorded=(\d+) executed=(\d+) serial=(\d+) slots=(\d+) ready=(true|false) logical=(\d+) instances=(\d+) triangles=(\d+) shadow=(\d+) resident=(\d+) uploads=(\d+) reference_direct=(\d+) width=(\d+) height=(\d+) exact=true target=(true|false)')
STAT=re.compile(r'Stats \{ instances: (\d+), triangles: (\d+), color_draws: (\d+), shadow_draws: (\d+), mesh_uploads: (\d+), texture_uploads: (\d+), resident_meshes: (\d+), resident_textures: (\d+) \}\n?')
PHASES=[('128-cold','Cold'),('128-record','Record'),('128-replay-1','Replay'),('128-replay-2','Replay'),('128-color','Replay'),('128-overlap','Replay'),('128-reorder','Cold'),('128-reorder-record','Record'),('128-reorder-replay','Replay'),('128-replace','Cold'),('128-replace-record','Record'),('128-replace-replay','Replay'),('128-resize','Cold'),('128-resize-record','Record'),('128-resize-replay','Replay'),('128-clear','Cold'),('128-clear-record','Record'),('128-clear-replay','Replay'),('128-fault-marker','Cold'),('128-fault-record','Record'),('128-fault-replay','Replay'),('128-blend','Fallback'),('128-selected','Fallback'),('128-shadow','Fallback'),('128-bloom','Fallback'),('128-line','Fallback'),('128-return','Cold'),('128-return-record','Record'),('128-return-replay','Replay'),('512-cold','Cold'),('512-record','Record'),('512-replay','Replay'),('1024-cold','Cold'),('1024-record','Record'),('1024-replay','Replay'),('1025-cap','Fallback'),('127-below','Fallback'),('128-shared','Fallback')]
EXPECTED=[(i,n,'Fallback' if i==2 else k) for i in range(3) for n,k in PHASES]
NAMES={f'mode{i}-{name}.{suffix}' for i,name,_ in EXPECTED for suffix in ('rgba','stats')}
def expect_bytes(data):return {'bytes':len(data),'sha256':hashlib.sha256(data).hexdigest()}
def lane(root,label,baseline):
    report=(root/f'{label}-gpu.log').read_text();matches=list(PATTERN.finditer(report));assert len(matches)==114
    assert int((root/f'{label}-gpu.exit').read_text())==(101 if baseline else 0)
    assert f'R54_FINISHED rows=114 target_red={60 if baseline else 0}' in report
    assert '1 failed' in report if baseline else '1 passed; 0 failed' in report
    if baseline:assert 'eligible large warmed streams must reuse real native render bundles' in report
    adapters=[x for x in report.splitlines() if 'R54_ADAPTER mode=' in x];assert len(adapters)==3
    for i,a in enumerate(adapters):
        assert f'mode={i} ' in a and 'backend: Vulkan' in a and 'device_type: Cpu' in a and 'llvmpipe' in a
        assert ('WebGpuFull' if i<2 else 'WebGl2Downlevel') in a and f'samples={4 if i==1 else 1}' in a
    assert len(re.findall(r'R54_REJECT mode=\d typed_size=true cache_unchanged=true',report))==3
    files=root/label;assert {p.name for p in files.iterdir()}==NAMES and all(p.is_file() and not p.is_symlink() for p in files.iterdir())
    rows={};raw={};tokens=[0,0,0]
    for m,(mode,name,kind) in zip(matches,EXPECTED):
        g=m.groups();assert (int(g[0]),g[1],g[2])==(mode,name,kind)
        direct,created,recorded,executed,serial,slots=map(int,g[3:9]);ready=g[9]=='true'
        logical,instances,triangles,shadow,resident,uploads,reference,w,h=map(int,g[10:19]);target=g[19]=='true'
        assert logical>=reference>0 and instances>0 and triangles>0
        if name.startswith(('512-','1024-','1025-','127-')):
            assert logical==instances==int(name.split('-')[0]) and triangles==2*instances
        if name=='128-shared':assert logical==reference==1 and instances==128 and triangles==256
        if name=='128-shadow':assert shadow>0
        if name=='128-replace':assert uploads==1 and resident==128
        if name in ('128-cold','128-clear'):assert uploads==resident==128
        if kind!='Fallback':assert 128<=reference<=1024 and logical==reference
        if baseline or kind=='Fallback':
            assert direct==reference and created==recorded==executed==serial==slots==0 and not ready
        elif kind=='Cold':
            assert direct==reference and created==recorded==executed==serial==0 and slots==reference and not ready
        elif kind=='Record':
            assert direct==0 and created==executed==1 and recorded==reference and serial>tokens[mode] and slots==reference and ready
            tokens[mode]=serial
        else:
            assert direct==created==recorded==0 and executed==1 and serial==tokens[mode]>0 and slots==reference and ready
        assert target==(not baseline or kind=='Fallback')
        for suffix in ('rgba','stats'):
            p=files/f'mode{mode}-{name}.{suffix}';b=p.read_bytes()
            if suffix=='rgba':
                assert len(b)==w*h*4 and all(x==255 for x in b[3::4]) and any(b[j:j+3]!=b'\0\0\0' for j in range(0,len(b),4))
            else:
                a=STAT.fullmatch(b.decode());assert a
                si,st,sc,ss,su,tu,sr,tr=map(int,a.groups());assert (si,st,sc,ss,su,sr)==(instances,triangles,logical,shadow,uploads,resident)
            raw[p.name]=expect_bytes(b)
        rows[(mode,name)]=(logical,instances,triangles,shadow,resident,uploads,reference,w,h)
    for mode in range(3):
        h=lambda n:raw[f'mode{mode}-{n}.rgba']['sha256']
        assert len({h(n) for n in ('128-cold','128-record','128-replay-1','128-replay-2')})==1
        assert len({h(n) for n in ('128-cold','128-color','128-overlap','128-reorder','128-replace')})==5
        assert h('128-reorder')==h('128-reorder-record')==h('128-reorder-replay')
        assert h('128-replace')==h('128-replace-record')==h('128-replace-replay')
        assert len({h(n) for n in ('128-resize','128-resize-record','128-resize-replay','128-clear','128-clear-record','128-clear-replay','128-fault-marker','128-fault-record','128-fault-replay','128-return','128-return-record','128-return-replay')})==1
        for n in (512,1024):assert h(f'{n}-cold')==h(f'{n}-record')==h(f'{n}-replay')
    return rows,raw

def main():
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path);ap.add_argument('--baseline-only',action='store_true');a=ap.parse_args()
    old,old_raw=lane(a.root,'baseline',True)
    if a.baseline_only:print('GUARDED RED: all114 actual rows,60 Full-tier missing-reuse targets;54 healthy fallback rows, all raw/control checks');return
    new,new_raw=lane(a.root,'corrected',False);assert old==new and old_raw==new_raw
    for p in NAMES:assert (a.root/'baseline'/p).read_bytes()==(a.root/'corrected'/p).read_bytes(),p
    receipt={'verified':True,'scope':'Actual native software Vulkan Full1/4 and forced downlevel1; no browser or physical GPU claim','rows':114,'oldMissingTargets':60,'correctedTargets':60,'fallbackControls':54,'rawRGBA':114,'rawStats':114,'exactRaw':old_raw}
    (a.root/'independent-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n');print('PASS: old/new all114 actual native rows and228 raw RGBA/stat files byte-exact, genuine native bundle calls and direct fallback.')
if __name__=='__main__':main()
