#!/usr/bin/env python3
"""Current retained R69/R72/R73 exact raw/independent references and separate historical equality."""
import argparse,hashlib,json,re,sys
from pathlib import Path
import importlib.util
D=Path(__file__).resolve().parent
P=argparse.ArgumentParser()
P.add_argument('--root',type=Path,required=True)
P.add_argument('--out',type=Path,required=True)
P.add_argument('--history',type=Path,required=True)
a=P.parse_args()
def need(ok,msg):
    if not ok:raise AssertionError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def row(b):return dict(bytes=len(b),sha256=sha(b))
def dump(j):return (json.dumps(j,sort_keys=True,indent=2)+'\n').encode()
def log(n):return (a.root/(n+'.log')).read_text()
def marks(s,k):return [l.split(k,1)[1].strip() for l in s.splitlines() if k in l]
def fields(s):
    d=dict(x.split('=',1) for x in s.split());need(len(d)==len(s.split()),'unique marker fields');return d
def result(n,passed,ignored=0,filtered=None):
    s=log(n);v=re.findall(r'^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; 0 measured; (\d+) filtered out;',s,re.M)
    need(len(v)==1 and list(map(int,v[0][:3]))==[passed,0,ignored] and (filtered is None or int(v[0][3])==filtered),'actual selected terminal '+n)
    need((a.root/(n+'.exit')).read_bytes()==b'0\n' and 'NOT RUN' not in s,'actual success no skipped '+n);return s
anchor=json.loads((D/'r73-accepted-adjacent-raw.json').read_bytes())
need(anchor['priorOriginal']=={'bytes':439515,'sha256':'b45cd049c02df2e0ab17dee957f5f7fc33ea9374be937f4140be698287ad510b'} and anchor['rawCount']==733 and len(anchor['raw'])==733,'immutable R73 anchor identity')
actual={}
def raw(n,count,size):
    d=a.root/n;need(d.is_dir() and not d.is_symlink(),'raw dir '+n);r={}
    for f in d.iterdir():
        need(f.is_file() and not f.is_symlink() and f.suffix=='.rgba','regular raw '+n)
        b=f.read_bytes();need(len(b)==size,'complete raw extent '+n);r[f.name]=b
        actual[n+'/'+f.name]=row(b)
    need(len(r)==count and {n+'/'+k for k in r}=={k for k in anchor['raw'] if k.startswith(n+'/')},'complete raw inventory '+n)
    return r
def diff(x,y):
    need(len(x)==len(y),'same extent');return sum(x[i:i+4]!=y[i:i+4] for i in range(0,len(x),4))
def adapters(s,prefix,modes):
    x=marks(s,prefix)
    need(len(x)==len(modes) and all(y.startswith(m) and 'llvmpipe' in y and 'backend: Vulkan' in y and 'device_type: Cpu' in y for y,m in zip(x,modes)),'actual adapters '+prefix)
    return x
# Existing private shader scope and ordinary composition seams.
naga=result('opacity-naga',1,0)
need('opacity_map::tests::r77_opacity_shader_private_binding_scope ... ok' in naga,'actual private opacity shader test')
baked=result('baked-naga',2,0)
need('baked_lightmap::tests::r69_baked_shader_and_limits ... ok' in baked and 'baked_lightmap::tests::r69_baked_contiguous_runs_preserve_record_order ... ok' in baked,'actual retained private chart tests')
wave=result('wave0',10,0,0)
wg=marks(wave,'[WGSL OK] ');es=marks(wave,'[TIER1 ES300 OK] ')
need(len(wg)==6 and len({x.split()[0] for x in wg})==6 and len(es)==24 and len({x.split()[0] for x in es})==24,'six real Naga and24 GLSL composed')
for x in es:
    z=re.fullmatch(r'([^ ]+) \(ubos=(\d+), tex=(\d+), storage=(\d+), glsl=(\d+) B\)',x)
    need(z is not None and int(z[2])<=11 and int(z[3])<=16 and int(z[4])==0 and int(z[5])>0,'real ES300 budget')
need(any(x.startswith('pbr_tier1::fs_main ') for x in es),'actual composed ordinary Tier1 fragment')
r70=result('r70-residency',1,0)
need(marks(r70,'R70_BAKED_MIP_DONE ')==['modes=3 cases=15 raw=180 old=0'],'actual old R70 ordinary lifecycle runtime no raw claim')
modes=['full1','full4','tier1']
adapters(r70,'R70_BAKED_MIP_ADAPTER ',[f'mode={m} ' for m in modes])
# R69 same-backend independent ordinary/explicit reference/desired warm whole pixels.
s=result('r69',1,0,1); r69=raw('r69-raw',273,96*96*4)
rows=marks(s,'R69_BAKED_ROW ')
need(len(rows)==45 and marks(s,'R69_BAKED_DONE ')==['modes=3 rows=45 old=0'],'R69 complete target terminal')
adapters(s,'R69_BAKED_ADAPTER ',[f'mode={m} ' for m in modes])
expected_rows=anchor['markers']['r69.log'];targets={m:0 for m in modes};alln=set()
for line,expected in zip(rows,expected_rows):
    d=fields(line);m,c=d['mode'],d['case']
    need({k:v for k,v in d.items() if k!='diff'}==expected,'R69 exact case/status order')
    n=m+'-'+c+'-';roles={k:r69[n+k+'.rgba'] for k in ('ordinary','ordinary-repeat','reference','reference-repeat','requested','requested-repeat')}
    keys={n+k+'.rgba' for k in roles};need(not alln&keys,'R69 unique cases');alln|=keys
    for k in ('ordinary','reference','requested'):need(roles[k]==roles[k+'-repeat'],'R69 complete warm repeat')
    gap=diff(roles['ordinary'],roles['reference']);need(gap==int(d['diff']) and (gap>100 if d['target']=='1' else gap==0),'R69 current independent reference gap')
    full=(m!='tier1' and d['target']=='1')
    need(d['full_target']==str(int(full)) and roles['requested']==roles['reference' if full else 'ordinary'],'R69 literal actual requested endpoint')
    targets[m]+=int(full)
    f=n+'implicit-mip-control.rgba'
    if f in r69:need(diff(roles['reference'],r69[f])>5,'R69 actual mip witness');alln.add(f)
need(targets=={'full1':11,'full4':11,'tier1':0} and set(r69)==alln,'complete R69 full raw inventory')
need(marks(s,'R69_BAKED_MODE_DONE ')==[f'mode={m} targets={targets[m]} old=0 mip_controls=1' for m in modes],'R69 per-mode exact terminal')
ss=result('r69-supp',1,0,0);supp=raw('r69-supp-raw',36,96*96*4)
adapters(ss,'R69_BAKED_SUPPLEMENT_ADAPTER ',[f'mode={m} ' for m in modes])
need(marks(ss,'R69_BAKED_SUPPLEMENT ')==anchor['markers']['r69-supp.log'],'exact retained R69 supplement order/counters/denials')
for m in modes:
    n=m+'-';get=lambda k:supp[n+k+'.rgba']
    need(get('ordinary')==get('hidden')==get('zero') and get('active')==get('warm')==get('after-invalid')==get('ordinary' if m=='tier1' else 'reference'),'R69 exact order/hidden/recovery')
    need(get('tie-red')==get('tie-cold' if m=='tier1' else 'tie-red-reference') and get('tie-green')==get('tie-cold' if m=='tier1' else 'tie-green-reference'),'R69 exact ties')
# R72 independent literal rectangular color/coverage, exact f32 target markers.
c=result('r72-cpu',1,0,1);g=result('r72-gpu',1,0,1)
need(marks(c,'R72_MASK_DONE ')==['scope=cpu profiles=1 cases=5 raw=31 red=0'] and marks(g,'R72_MASK_DONE ')==['scope=gpu profiles=3 cases=15 raw=93 red=0'],'actual R72 zero red')
adapters(g,'R72_MASK_ADAPTER ',[f'scope={m} ' for m in modes])
need(marks(c,'R72_MASK_CASE ')==anchor['markers']['r72-cpu.log'] and marks(g,'R72_MASK_CASE ')==anchor['markers']['r72-gpu.log'],'exact R72 independent f32 and proof rows')
blank=bytes(96*96*4);panel=bytearray(blank)
for y in range(24,72):panel[(y*96+24)*4:(y*96+72)*4]=b'\xff\x00\x00\xff'*48
for folder,s,n in [('r72-cpu-raw',c,31),('r72-gpu-raw',g,93)]:
    r=raw(folder,n,96*96*4);rows=marks(s,'R72_MASK_ROW ');seen=set()
    need(len(rows)==n,'R72 row count')
    for line in rows:
        d=fields(line);b=d['case']=='blank';name=f'{d["scope"]}-blank.rgba' if b else f'{d["scope"]}-{d["case"]}-{d["role"]}.rgba'
        want=blank if b or d['role'].endswith('above') else bytes(panel)
        need(name not in seen and r[name]==want and int(d['covered'])==(0 if want==blank else 2304),'R72 complete literal '+name);seen.add(name)
        if folder=='r72-gpu-raw':need((d['instances'],d['triangles'],d['draws'],d['shadow'])==('0','0','0','0') if b else (d['instances'],d['triangles'],d['draws'],d['shadow'])==('1','2','1','0'),'R72 actual draw counters')
    need(seen==set(r),'complete R72 actual row inventory')
# R73 existing independently authored reference, strict all300 same-device whole images.
s=result('r73',1,0,0);r=raw('r73-raw',300,64*64*4)
spec=importlib.util.spec_from_file_location('r73_guard',D/'verify-r73.py');mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
r73=mod.verify(s,0,r,'corrected')
need(r73['verified'] and r73['oldRed']==0 and r73['rawCount']==300,'actual R73 corrected retained')
need(set(actual)==set(anchor['raw']) and len(actual)==733,'complete all retained raw')
current={'verified':True,'r69':{'raw':273,'supplement':36,'targets':targets},'r72':{'raw':124,'literalExact':True},'r73':r73,'naga':wg,'es300':es,'r70':{'actual':True,'rawCaptured':False,'qualification':'ordinary runtime internal fixture checks; no historical raw claim'},'raw':actual,'rawCount':733,'qualification':'Current actual strict per-fixture independent references, no historical tolerance or physical GPU claim.'}
need(not a.out.exists() and not a.history.exists(),'fresh receipts')
a.out.write_bytes(dump(current))
changed={k:{'prior':anchor['raw'][k],'current':v} for k,v in actual.items() if v!=anchor['raw'][k]}
h={'verifiedExactHistoricalEquality':not changed,'priorArtifact':anchor['priorArtifact'],'priorOriginal':anchor['priorOriginal'],'rawCount':733,'exactUnchanged':733-len(changed),'changed':changed,'qualification':'Literal full historical hashes only. A mismatch records exact changed inventory, not tolerance, proof of external cause, or waiver.'}
a.history.write_bytes(dump(h))
print(f'R77_RETAINED_CURRENT_PASS raw733 r69=309 r72=124 r73=300; HISTORICAL_EXACT {733-len(changed)}/733')
# Separate diagnostic exit for historical equality; current receipt remains independently exact.
if changed:sys.exit(2)
