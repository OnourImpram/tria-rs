#!/usr/bin/env python3
"""Actual retained adjacent R55/R69/R72 full raw and shader composition checks."""
import argparse,hashlib,json,re
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();D=Path(__file__).resolve().parent
def need(ok,msg):
    if not ok:raise AssertionError(msg)
def sha(b):return hashlib.sha256(b).hexdigest()
def row(b):return dict(bytes=len(b),sha256=sha(b))
def dump(j):return (json.dumps(j,sort_keys=True,indent=2)+'\n').encode()
def log(n):return (a.root/(n+'.log')).read_text()
def marks(s,k):return [l.split(k,1)[1].strip() for l in s.splitlines() if k in l]
def result(n,passed,ignored,filtered=None):
    s=log(n);v=re.findall(r'^test result: ok\. (\d+) passed; (\d+) failed; (\d+) ignored; 0 measured; (\d+) filtered out;',s,re.M)
    need(len(v)==1 and list(map(int,v[0][:3]))==[passed,0,ignored] and (filtered is None or int(v[0][3])==filtered),'actual selected terminal '+n)
    need((a.root/(n+'.exit')).read_bytes()==b'0\n' and 'NOT RUN' not in s,'actual success no skipped '+n);return s
def raw(n,count,sizes):
    d=a.root/n;need(d.is_dir() and not d.is_symlink(),'raw dir '+n);r={}
    for f in d.iterdir():
        need(f.is_file() and not f.is_symlink() and f.suffix=='.rgba','regular raw '+n)
        b=f.read_bytes();need(len(b) in sizes,'complete raw extent '+n);r[f.name]=b
    need(len(r)==count,'complete raw count '+n);return r
def mapraw(r):return {k:row(v) for k,v in sorted(r.items())}
def countdiff(a,b):
    need(len(a)==len(b),'same extent');return sum(a[i:i+4]!=b[i:i+4] for i in range(0,len(a),4))
def fnv(b):
    h=0xcbf29ce484222325
    for x in b:h=((h^x)*0x100000001b3)&((1<<64)-1)
    return f'{h:016x}'
lib=result('lib',65,40,0);wave=result('wave0',10,0,0)
need('display_lut::tests::r74_display_lut_checked_layout_limits' in lib and 'display_lut::tests::r74_display_lut_compute_wgsl_validation' in lib,'actual two new LUT native pure tests')
need('screen_refraction::tests::screen_refraction_shader_and_limits' in lib and 'baked_lightmap::tests::r69_baked_shader_and_limits' in lib,'both composed shaders exercised actual')
wg=marks(wave,'[WGSL OK] ');es=marks(wave,'[TIER1 ES300 OK] ')
need(len(wg)==6 and len({x.split()[0] for x in wg})==6 and len(es)==24 and len({x.split()[0] for x in es})==24,'six real Naga and24 GLSL composed')
for x in es:
    z=re.fullmatch(r'([^ ]+) \(ubos=(\d+), tex=(\d+), storage=(\d+), glsl=(\d+) B\)',x);need(z is not None and int(z[2])<=11 and int(z[3])<=16 and int(z[4])==0 and int(z[5])>0,'real ES300 budget')
need(any(x.startswith('pbr_tier1::fs_main ') for x in es),'actual composed ordinary Tier1 fragment')
# R55 actual composition and fallback, independently join every raw FNV.
s=result('r55',2,0,0);result('r55-private',3,0)
need(marks(s,'R55_RESULT ')==['scene=12 reflection=2 energy=3 failures=0'],'R55 actual complete terminal')
r=raw('r55-raw',72,{129*97*4,129*129*4});expected={}
for marker,first,firstkey,count in [('R55_GLASS ','source','bg',12),('R55_REFLECT ','reference','opaque',2),('R55_ENERGY ','reference','reference',3)]:
    rows=marks(s,marker);need(len(rows)==count,'R55 row count '+marker)
    for x in rows:
        n=x.split()[0].removeprefix('name=');need(x.endswith('stats_exact=true'),'R55 actual stats')
        for role,key in [(first,firstkey),('old','old_hash'),('actual','actual_hash')]:
            m=re.search(r'\b'+key+r'=([0-9a-f]{16})\b',x);need(m is not None,'R55 digest field')
            f=n+'-'+role+'.rgba';need(f not in expected and f in r and fnv(r[f])==m[1],'R55 actual full FNV '+f);expected[f]=row(r[f])
        if marker=='R55_REFLECT ':need(r[n+'-reference.rgba']==r[n+'-actual.rgba'] and 'diff=0 ' in x,'R55 literal reflection reference')
fallback=marks(s,'R55_FALLBACK ');need(len(fallback)==21,'R55 fallback inventory')
for x in fallback:
    n=x.split()[0].removeprefix('name=');m=re.search(r'\bdigest=([0-9a-f]{16})\b',x);f='fallback-'+n+'.rgba';need(' exact=true ' in x and m and f in r and fnv(r[f])==m[1] and f not in expected,'R55 complete fallback FNV');expected[f]=row(r[f])
need(set(expected)==set(r),'every R55 raw independently joined')
# R69 actual separate ordinary/reference/requested repeat images, exact whole outputs.
s=result('r69',1,0,1);r69=raw('r69-raw',273,{96*96*4});rows=marks(s,'R69_BAKED_ROW ');need(len(rows)==45 and marks(s,'R69_BAKED_DONE ')==['modes=3 rows=45 old=0'],'R69 complete target terminal')
need(len(marks(s,'R69_BAKED_ADAPTER '))==3 and all('llvmpipe' in x and 'backend: Vulkan' in x and 'device_type: Cpu' in x for x in marks(s,'R69_BAKED_ADAPTER ')),'actual R69 adapters')
modes=['full1','full4','tier1'];targets={m:0 for m in modes};alln=set()
for line in rows:
    d=dict(x.split('=',1) for x in line.split());m,c=d['mode'],d['case'];need(m in modes and set(d)=={'mode','case','target','full_target','diff','old','status'} and d['old']=='0','R69 exact row')
    n=m+'-'+c+'-';roles={k:r69[n+k+'.rgba'] for k in ('ordinary','ordinary-repeat','reference','reference-repeat','requested','requested-repeat')}
    keys={n+k+'.rgba' for k in roles};need(not alln&keys,'R69 unique cases');alln|=keys
    for k in ('ordinary','reference','requested'):need(roles[k]==roles[k+'-repeat'],'R69 complete warm repeat')
    diff=countdiff(roles['ordinary'],roles['reference']);need(diff==int(d['diff']) and (diff>100 if d['target']=='1' else diff==0),'R69 actual independent reference gap')
    full=(m!='tier1' and d['target']=='1');need(d['full_target']==str(int(full)) and roles['requested']==roles['reference' if full else 'ordinary'],'R69 literal actual requested endpoint')
    targets[m]+=int(full)
    f=n+'implicit-mip-control.rgba'
    if f in r69:need(countdiff(roles['reference'],r69[f])>5,'R69 actual mip witness');alln.add(f)
need(targets=={'full1':11,'full4':11,'tier1':0} and set(r69)==alln,'complete R69 full raw inventory')
need(marks(s,'R69_BAKED_MODE_DONE ')==[f'mode={m} targets={targets[m]} old=0 mip_controls=1' for m in modes],'R69 per-mode exact terminal')
ss=result('r69-supp',1,0,0);supp=raw('r69-supp-raw',36,{96*96*4});sr=marks(ss,'R69_BAKED_SUPPLEMENT ');need(len(sr)==3,'actual supplement')
for m in modes:
    n=m+'-';get=lambda k:supp[n+k+'.rgba'];need(get('ordinary')==get('hidden')==get('zero') and get('active')==get('warm')==get('after-invalid')==get('ordinary' if m=='tier1' else 'reference'),'R69 exact order/hidden/recovery')
    need(get('tie-red')==get('tie-cold' if m=='tier1' else 'tie-red-reference') and get('tie-green')==get('tie-cold' if m=='tier1' else 'tie-green-reference'),'R69 exact ties')
need(all('order_exact=true hidden_zero_exact=true typed_errors=5 recovery_exact=true ties_exact=true' in x and x.endswith('warm=0 raw=12') for x in sr),'R69 actual typed controls')
# R72 immutable accepted V2 current full124 literal byte digests, no cross-run tolerance.
c=result('r72-cpu',1,0,1);g=result('r72-gpu',1,0,1)
need(marks(c,'R72_MASK_DONE ')==['scope=cpu profiles=1 cases=5 raw=31 red=0'] and marks(g,'R72_MASK_DONE ')==['scope=gpu profiles=3 cases=15 raw=93 red=0'],'actual R72 zero red')
rc=raw('r72-cpu-raw',31,{96*96*4});rg=raw('r72-gpu-raw',93,{96*96*4})
anchor=(D/'r72-accepted-current-raw.json').read_bytes();prior=json.loads(anchor);actual={**{'cpu-raw/'+k:v for k,v in mapraw(rc).items()},**{'gpu-raw/'+k:v for k,v in mapraw(rg).items()}}
need(prior['priorReceiptSha256']=='4d97f6f09bcef66e3e21a1e49f4dd96afce1913f3ea9401ce269059496a4e1b6' and actual==prior['raw'],'all124 immutable accepted R72 V2 full raw exact')
rj={'verified':True,'naga':wg,'es300':es,'r55':{'raw':mapraw(r),'count':72,'actualFallbacks':21,'literalFNV':True},'r69':{'raw':mapraw(r69),'count':273,'exactCurrentTargets':targets,'supplement':mapraw(supp),'supplementCount':36},'r72':{'acceptedPrior':row(anchor),'raw':actual,'count':124,'allHistoricalFullRawExact':True},'historicalQualification':'R55/R69 current whole raw and actual source/fixture same-backend exact checks; no historical cross-host raw anchor asserted absent an independently verified map.'}
need(not a.out.exists(),'fresh receipt');a.out.write_bytes(dump(rj));print('R73_RETAINED_PASS r55=72 r69=273+36 r72=124 naga=6 es300=24')
