#!/usr/bin/env python3
"""Strict old/corrected ordinary varying decoded-alpha MASK proof; exact complete buffers."""
import argparse, hashlib, json, re, struct
from pathlib import Path
N=96*96*4; COVERED=48*48
MODES=(('full1','WebGpuFull',1),('full4','WebGpuFull',4),('tier1','WebGl2Downlevel',1))
CASES=(('down',17,.1,.1,0x3a2ec340,0x3a2ec33f,'equal-missing'),
       ('up',17,.1,.3,0x3b03126f,0x3b031270,'above-leak'),
       ('neutral',17,.5,.5,0x3c888889,0x3c888889,'control'),
       ('raw17',17,1.,1.,0x3d888889,0x3d888889,'control'),
       ('raw191',191,1.,1.,0x3f3fbfc0,0x3f3fbfc0,'control'))
ROLES=('ref-lower','ref-equal','ref-above','vary-lower','vary-equal','vary-above')
FAIL='R72 varying decoded alpha MASK re-associated the proven uniform vertex multiplication'
def need(ok,msg):
    if not ok:raise AssertionError(msg)
def f32(v):return struct.unpack('<f',struct.pack('<f',v))[0]
def bits(v):return struct.unpack('<I',struct.pack('<f',v))[0]
def sha(b):return hashlib.sha256(b).hexdigest()
def file_row(b):return dict(bytes=len(b),sha256=sha(b))
def tag(n):return f'{n:08x}'
def scopes(scope):return ('cpu',) if scope=='cpu' else tuple(x[0] for x in MODES)
def names(scope):return {f'{s}-blank.rgba' for s in scopes(scope)}|{f'{s}-{c[0]}-{r}.rgba' for s in scopes(scope) for c in CASES for r in ROLES}
def pixels():
    blank=bytes(N);visible=bytearray(N)
    for y in range(24,72):
        for x in range(24,72):visible[(y*96+x)*4:(y*96+x)*4+4]=bytes((255,0,0,255))
    return blank,bytes(visible)
def arithmetic(c):
    name,t,a,v,can,old,target=c;aa,vv=f32(a),f32(v);tex=f32(t/255)
    need(bits(tex)==bits(f32(t*f32(1/255))),'both normalized arithmetic forms exact')
    canonical=bits(f32(f32(aa*vv)*tex));legacy=bits(f32(f32(tex*aa)*vv))
    need((canonical,legacy)==(can,old),'independent IEEE exact case bits')
    need(legacy-canonical=={'equal-missing':-1,'above-leak':1,'control':0}[target],'independent one-ULP direction')
    return dict(texel=t,factor=tag(bits(aa)),vertex=tag(bits(vv)),sampled=tag(bits(tex)),canonical=tag(can),legacy=tag(old),target=target)
def is_visible(case,role,old):
    if role.endswith('lower'):return True
    if role=='ref-equal':return True
    if role=='ref-above':return False
    if role=='vary-equal':return not(old and case=='down')
    if role=='vary-above':return old and case=='up'
    raise AssertionError('unknown role')
def expected_stats(mode,case,role):
    keys=('instances','triangles','draws','shadow','mesh','uploads','resident_meshes','resident_textures')
    if mode=='cpu':return dict.fromkeys(keys,'-')
    if case=='blank':return dict.fromkeys(keys,0)
    mesh=int(role=='ref-lower');up=int((case=='down' and role in ('ref-lower','vary-lower')) or (case=='raw191' and role=='ref-lower'))
    res=1 if case=='down' and role.startswith('ref-') else 3 if case=='raw191' else 2
    return dict(zip(keys,(1,2,1,0,mesh,up,1,res),strict=True))
def fields(line):
    out={}
    for v in line.split():
        k,sep,val=v.partition('=');need(bool(k and sep and val and k not in out),'strict exact marker fields');out[k]=val
    return out
def exact(line,expected):need(fields(line)=={k:str(v) for k,v in expected.items()},'actual marker '+line)
def marks(log,prefix):
    out=[]
    for line in log.splitlines():
        if prefix in line:
            need(line.count(prefix)==1,'strict marker framing');out.append(line.split(prefix,1)[1].strip())
    return out
def read(root,scope):
    n=names(scope);need(root.is_dir() and not root.is_symlink() and {p.name for p in root.iterdir()}==n,'exact complete raw paths')
    raw={}
    for s in sorted(n):
        p=root/s;need(p.is_file() and not p.is_symlink(),'regular raw');b=p.read_bytes();need(len(b)==N,'complete RGBA');raw[s]=b
    return raw
def verify(log,exit_code,raw,scope,phase):
    old=scope=='gpu' and phase=='old';expected_red=6 if old else 0;need(scope in ('cpu','gpu') and phase in ('old','corrected'),'exact scope and phase')
    need(exit_code==(101 if old else 0),'actual exact selected exit')
    term=[x for x in log.splitlines() if x.startswith('test result:')];need(len(term)==1 and ('FAILED. 0 passed; 1 failed;' if old else 'ok. 1 passed; 0 failed;') in term[0] and '0 ignored; 0 measured;' in term[0],'actual exact selected native terminal')
    need(log.count(FAIL)==int(old),'only intended terminal failure')
    if old:need(re.search(r'left: 6\s+right: 0',log) is not None,'actual old total assertion')
    rows=marks(log,'R72_MASK_ROW ');cases=marks(log,'R72_MASK_CASE ');adapters=marks(log,'R72_MASK_ADAPTER ');modes=scopes(scope)
    need(len(rows)==31*len(modes) and len(cases)==5*len(modes) and len(adapters)==(3 if scope=='gpu' else 0),'all actual marker counts')
    need(marks(log,'R72_MASK_DONE ')==[f'scope={scope} profiles={len(modes)} cases={5*len(modes)} raw={31*len(modes)} red={expected_red}'],'exact actual terminal')
    need(set(raw)==names(scope) and all(len(b)==N for b in raw.values()),'exact whole array inventory')
    blank,visible=pixels();r=ci=0;result=[];changed=[]
    for i,m in enumerate(modes):
        if scope=='gpu':
            _,tier,samples=MODES[i];need(adapters[i].startswith(f'scope={m} tier={tier} samples={samples} ') and 'llvmpipe' in adapters[i].lower() and 'backend: Vulkan' in adapters[i] and 'device_type: Cpu' in adapters[i],'actual native software Vulkan adapter')
        n=f'{m}-blank.rgba';need(raw[n]==blank,'literal complete blank')
        exact(rows[r],dict(scope=m,case='blank',role='blank',cutoff='none',covered=0,**expected_stats(m,'blank','blank')));r+=1
        for c in CASES:
            name,t,a,v,can,legacy,target=c;arith=arithmetic(c);red=int(old and target!='control');captured={}
            for j,role in enumerate(ROLES):
                n=f'{m}-{name}-{role}.rgba';b=raw[n];capture=is_visible(name,role,old);need(b==(visible if capture else blank),'literal complete analytic geometry/threshold '+n)
                exact(rows[r],dict(scope=m,case=name,role=role,cutoff=tag(can+(-1,0,1)[j%3]),covered=COVERED if capture else 0,**expected_stats(m,name,role)));r+=1;captured[role]=file_row(b)
                if red and ((name=='down' and role=='vary-equal') or (name=='up' and role=='vary-above')):changed.append(n)
            # Independently check each target against corresponding reference: only
            # exact opposite full buffer permitted for the preregistered old red.
            exact(cases[ci],dict(scope=m,case=name,**arith,red=red,uniform_proof='true',analytic_visible='true',varying_source='true'));ci+=1
            result.append(dict(scope=m,case=name,red=red,**arith,wholeBuffers=captured))
    need(r==len(rows) and ci==len(cases) and len(changed)==expected_red,'exact expected old/control inventory')
    return dict(verified=True,scope=scope,phase=phase,oldRed=expected_red,rawCount=len(raw),rawBytes=sum(map(len,raw.values())),exactOldTargetPaths=sorted(changed),rows=result,adapters=adapters,raw={n:file_row(b) for n,b in sorted(raw.items())},qualification='Actual same-device exact ordinary MASK images and profile counters; no physical GPU, depth, selection, shadow or performance claim.')
def prior_compare(old_raw,old_receipt,new_raw,new_receipt):
    need(old_receipt['verified'] is True and old_receipt['phase']=='old' and old_receipt['scope']==new_receipt['scope'] and old_receipt['raw']=={n:file_row(b) for n,b in sorted(old_raw.items())},'literal admitted old map')
    expected=set(old_receipt['exactOldTargetPaths']);actual={n for n in new_raw if new_raw[n]!=old_raw[n]};need(set(old_raw)==set(new_raw) and actual==expected and len(actual)==(6 if new_receipt['scope']=='gpu' else 0),'exact only preregistered complete old/new changes')
    blank,visible=pixels()
    for n in actual:
        need((old_raw[n]==blank and new_raw[n]==visible) if '-down-' in n else (old_raw[n]==visible and new_raw[n]==blank),'exact intended target endpoint '+n)
    return dict(exactOnlyExpectedChanges=True,changedRawCount=len(actual),unchangedRawCount=len(new_raw)-len(actual),changedRawPaths=sorted(actual))
def main():
    p=argparse.ArgumentParser();p.add_argument('--scope',choices=('cpu','gpu'),required=True);p.add_argument('--phase',choices=('old','corrected'),required=True);p.add_argument('--log',type=Path,required=True);p.add_argument('--exit-code',type=int,required=True);p.add_argument('--raw',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--prior-raw',type=Path);p.add_argument('--prior-receipt',type=Path);a=p.parse_args()
    need(not a.out.exists(),'fresh actual receipt');raw=read(a.raw,a.scope);r=verify(a.log.read_text(),a.exit_code,raw,a.scope,a.phase)
    if a.phase=='corrected':
        need(a.prior_raw and a.prior_receipt,'exact previous independently admitted old needed');b=a.prior_receipt.read_bytes();r.update(prior_compare(read(a.prior_raw,a.scope),json.loads(b),raw,r));r['priorReceiptSha256']=sha(b)
    else:need(not a.prior_raw and not a.prior_receipt,'old actual only')
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n');print('R72_MASK_INDEPENDENT_PASS',a.scope,a.phase,r['oldRed'],r['rawCount'])
if __name__=='__main__':main()
