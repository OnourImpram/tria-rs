#!/usr/bin/env python3
"""Independent exact whole native display atlas oracle, legacy and future viewport."""
import argparse,hashlib,json,re,tempfile
from pathlib import Path
A=(36,24);S=(8,8)
PROFILES=(('full1','WebGpuFull',1),('full4','WebGpuFull',4),('tier1','WebGl2Downlevel',1))
PANELS=(('left',(2,2),(12,8),'A'),('right',(22,1),(12,12),'B'),('overlap',(7,5),(12,8),'C'),('edge',(28,16),(8,8),'B'),('odd-clear',(18,20),(3,1),'Clear'),('one-pixel',(0,0),(1,1),'Clear'),('full',(0,0),A,'A'))
COPY_ONLY=('copy-only',(5,3),(12,8),'C')
REJECTS=(('zero-width','InvalidRectangle','good'),('zero-height','InvalidRectangle','good'),('overflow-x','InvalidRectangle','good'),('overflow-y','InvalidRectangle','good'),('right-oob','InvalidRectangle','good'),('bottom-oob','InvalidRectangle','good'),('wrong-format','InvalidTarget','good'),('no-copy-dst','InvalidTarget','black'),('mips','InvalidTarget','mips'),('layers','InvalidTarget','layers'),('msaa','InvalidTarget','black'),('volume','InvalidTarget','layers'),('taa','UnsupportedFrame','good'),('froxel','UnsupportedFrame','good'),('ssr','UnsupportedFrame','good'),('motion','UnsupportedFrame','good'),('jitter','UnsupportedFrame','good'),('invalid-frame','Frame','good'))
H=lambda b:hashlib.sha256(b).hexdigest()
row=lambda b:{'bytes':len(b),'sha256':H(b)}
def need(v,msg):
    if not v:raise AssertionError(msg)
def pattern(size,salt):
    w,h=size
    return bytes(v%251 for y in range(h)for x in range(w)for v in (x*5+y*3+salt,x*7+y*11+salt+1,x+y*13+salt+2,x*17+y*7+salt+3))
def literal(chart,size):
    w,h=size
    def pixel(x,y):
        if chart=='A':return (0,255,0,255)if w//4<=x<3*w//4 and y<h//2 else (255,0,0,255)if x<w//2 else (0,0,255,255)
        if chart=='B':return (0,255,255,255)if x>=w//2 and y>=h//4 else (255,255,0,255)if y>=h//2 else (255,0,255,255)
        if chart=='C':return (255,255,255,255)if y<h//2 else (255,0,0,255)if x>=w//2 else (0,255,0,255)
        need(chart=='Clear','known chart');return (0,0,0,96)
    return bytes(v for y in range(h)for x in range(w)for v in pixel(x,y))
def compose(before,pane,local):
    _,(l,t),(w,h),_=pane;out=bytearray(before)
    for y in range(h):out[4*((t+y)*A[0]+l):4*((t+y)*A[0]+l+w)]=local[4*y*w:4*(y+1)*w]
    return bytes(out)
def gap(a,b):
    need(len(a)==len(b)and len(a)%4==0,'same complete RGBA length');return sum(a[i:i+4]!=b[i:i+4]for i in range(0,len(a),4))
def outside(a,b,pane):
    _,(l,t),(w,h),_=pane
    return sum(a[i*4:i*4+4]!=b[i*4:i*4+4]for i in range(A[0]*A[1])if not(l<=i%A[0]<l+w and t<=i//A[0]<t+h))
def denial(kind):
    if kind=='black':return bytes([0,0,0,255])*64
    p=pattern(S,11)
    if kind=='mips':return p+pattern((4,4),42)
    if kind=='layers':return p+pattern(S,78)
    need(kind=='good','exact sentinel kind');return p
def contract(phase):
    old=phase=='legacy';need(old or phase=='desired','exact phase');files={};events=[];data=[]
    def put(mode,case,role,b):
        key=f'{mode}-{case}-{role}.rgba';need(key not in files,'unique raw '+key);files[key]=b
    for mode,tier,samples in PROFILES:
        events.extend([('adapter',mode,'actual',tier,samples),('adapter',mode,'reference',tier,samples)])
        ordinary=literal('A',A);put(mode,'ordinary','before',ordinary);events.append(f'R76_GPU_VIEWPORT_ORDINARY mode={mode} stage=before rgba_exact=true')
        prior=pattern(A,0);put(mode,'atlas','initial',prior);red=0
        for pane in PANELS:
            name,(l,t),(w,h),chart=pane;local=literal(chart,(w,h));full=literal(chart,A);expected=compose(prior,pane,local);output=full if old else expected
            outside_count=outside(prior,output,pane);diff=gap(output,expected);target=name!='full';need(bool(diff)==(old and target),'old intended mismatch/current exact '+name)
            need(bool(outside_count)==(old and target),'outside exact '+name)
            # Independent depth-overwrite visual witness: a prior near green
            # fragment at (7,5) becomes a farther white coverage in overlap.
            if name=='overlap':
                i=(5*A[0]+7)*4;need(prior[i:i+4]==bytes([0,255,0,255])and expected[i:i+4]==bytes([255]*4),'later farther panel replaces earlier nearer color')
            for role,b in [('before',prior),('local-reference',local),('full-reference',full),('expected',expected),('output',output)]:put(mode,name,role,b)
            events.append(f'R76_GPU_VIEWPORT_ROW mode={mode} case={name} left={l} top={t} width={w} height={h} target={str(target).lower()} unresolved={str(bool(diff)).lower()} gap={diff} outside={outside_count} local_exact=true full_reference_exact=true')
            data.append({'mode':mode,'case':name,'target':target,'gap':diff,'outside':outside_count});red+=int(bool(diff));prior=expected
        name,_,size,chart=COPY_ONLY;prior=pattern(A,59);local=literal(chart,size);expected=compose(prior,COPY_ONLY,local);output=prior if old else expected;diff=gap(output,expected);need(bool(diff)==old and outside(prior,output,COPY_ONLY)==0,'copy-only capability gap')
        for role,b in [('before',prior),('local-reference',local),('expected',expected),('output',output)]:put(mode,name,role,b)
        red+=int(bool(diff));data.append({'mode':mode,'case':name,'target':True,'gap':diff,'outside':0});events.append(f'R76_GPU_VIEWPORT_COPY_ONLY mode={mode} observed={"InvalidTarget" if old else "ok"} unresolved={str(bool(diff)).lower()} gap={diff} outside=0')
        for name,kind,source in REJECTS:
            b=denial(source);put(mode,name,'before',b);put(mode,name,'after',b);events.append(f'R76_GPU_VIEWPORT_REJECT mode={mode} case={name} expected={kind} observed={"not-called" if old else kind} bytes={len(b)} untouched=true')
        put(mode,'ordinary','after',ordinary);events.append(f'R76_GPU_VIEWPORT_ORDINARY mode={mode} stage=after rgba_exact=true');need(red==(7 if old else 0),'exact red per mode')
        events.append(f'R76_GPU_VIEWPORT_MODE mode={mode} targets=7 unresolved={red} rejects=18 raw=78')
    events.append(f'R76_GPU_VIEWPORT_DONE phase={phase} targets=21 controls=9 unresolved={21 if old else 0} rejects=54 raw=234')
    need(len(files)==234 and len(data)==24 and sum(r['target']for r in data)==21 and sum(bool(r['gap'])for r in data)==(21 if old else 0),'fixture inventory')
    return files,events,data
def compile_red(log,exit_code):
    s=Path(log).read_text();need(exit_code==101,'actual desired API missing compile exit101');e=re.findall(r'^error\[(E\d+)\]: ([^\n]+)',s,re.M)
    need(len(e)==2 and sorted(k for k,_ in e)==['E0432','E0599'],'only intended missing import/method diagnostics')
    need(any(k=='E0432'and 'GpuDisplayViewportError'in v for k,v in e)and any(k=='E0599'and 'render_display_viewport'in v for k,v in e),'missing exactly intended symbols')
    need(not re.search(r'^error: (?!could not compile)',s,re.M),'no unrelated compile failure');return {'exit':101,'diagnostics':e,'logSHA256':H(Path(log).read_bytes())}
def verify(log,raw,phase,exit_code,old_receipt=None):
    wanted,order,rows=contract(phase);s=Path(log).read_text();dir=Path(raw);actual=re.findall(r'^(?:test r76_gpu_display_viewport_(?:legacy|desired) \.\.\. )?(R76_GPU_VIEWPORT_[^\n]+)',s,re.M);need(len(actual)==len(order),'exact actual chronology')
    adapters=[]
    for observed,expected in zip(actual,order):
        if isinstance(expected,tuple):
            _,mode,role,tier,samples=expected
            need(observed.startswith(f'R76_GPU_VIEWPORT_ADAPTER mode={mode} role={role} tier={tier} samples={samples} AdapterInfo {{')and re.search(r'name: "[^"\n]*llvmpipe[^"\n]*"',observed,re.I)and 'device_type: Cpu'in observed and 'backend: Vulkan'in observed,'genuine software Vulkan identity')
            adapters.append(observed)
        else:need(observed==expected,'exact marker '+expected)
    need(len(adapters)==6 and 'NOT RUN'not in s,'actual both independent device requests per mode')
    if phase=='legacy':
        need(exit_code==101 and re.search(r'assertion `left == right` failed: R76 explicit native GPU viewport capability\s+left: 21\s+right: 0',s)and len(re.findall('panicked at',s))==1 and re.search(r'test result: FAILED\. 0 passed; 1 failed; 0 ignored;',s),'only intended old terminal')
    else:need(exit_code==0 and 'panicked at'not in s and re.search(r'test result: ok\. 1 passed; 0 failed; 0 ignored;',s),'corrected actual exit')
    need(dir.is_dir()and not dir.is_symlink()and {p.name for p in dir.iterdir()}==set(wanted),'complete raw inventory')
    raw_map={}
    for n,b in sorted(wanted.items()):
        p=dir/n;need(p.is_file()and not p.is_symlink()and p.read_bytes()==b,'complete independent literal '+n);raw_map[n]=row(b)
    result={'verified':True,'phase':phase,'exit':exit_code,'rows':rows,'targets':21,'healthyControls':9,'unresolved':21 if phase=='legacy'else 0,'rejectionSentinels':54,'actualTypedDenials':54 if phase=='desired'else 0,'rawCount':234,'profiles':adapters,'raw':raw_map,'actualLogSHA256':H(Path(log).read_bytes()),'qualification':'Actual native software Vulkan only. Complete independent analytic current color atlas/refs/sentinel. Old existing whole render capability gap, not manual scratch-copy impossibility. No shared-depth readback, hardware or timing claim.'}
    if old_receipt:
        need(phase=='desired'and old_receipt['verified']and old_receipt['phase']=='legacy'and old_receipt['unresolved']==21 and len(old_receipt['raw'])==234 and set(old_receipt['raw'])==set(raw_map),'admitted immutable old receipt')
        changed={n for n,v in raw_map.items()if v!=old_receipt['raw'][n]}
        expected={f'{r["mode"]}-{r["case"]}-output.rgba'for r in rows if r['target']}
        need(len(expected)==21 and changed==expected and all(raw_map[n]==old_receipt['raw'][n.removesuffix('-output.rgba')+'-expected.rgba']for n in expected),'strict old/new complete endpoint inventory')
        result['oldNew']={'changed':21,'retained':213,'allNewExactOldIndependentReference':True}
    return result
def synthetic_log(phase):
    _,order,_=contract(phase);out=[]
    for x in order:
        if isinstance(x,tuple):_,mode,role,tier,samples=x;out.append(f'R76_GPU_VIEWPORT_ADAPTER mode={mode} role={role} tier={tier} samples={samples} AdapterInfo {{ name: "llvmpipe SYNTHETIC", device_type: Cpu, backend: Vulkan }}')
        else:out.append(x)
    if phase=='legacy':out+=["thread 'synthetic' panicked at x:",'assertion `left == right` failed: R76 explicit native GPU viewport capability',' left: 21',' right: 0','test result: FAILED. 0 passed; 1 failed; 0 ignored;']
    else:out+=['test result: ok. 1 passed; 0 failed; 0 ignored;']
    return '\n'.join(out)+'\n'
def pure():
    old,_,rows=contract('legacy');new,_,_=contract('desired');changed={n for n,v in old.items()if v!=new[n]};need(changed=={f'{r["mode"]}-{r["case"]}-output.rgba'for r in rows if r['target']}and len(changed)==21,'complete independently computed raw difference scope')
    with tempfile.TemporaryDirectory()as t:
        d=Path(t);o=d/'old';n=d/'new';o.mkdir();n.mkdir()
        for root,files in ((o,old),(n,new)):
            for k,v in files.items():(root/k).write_bytes(v)
        l=d/'old.log';m=d/'new.log';l.write_text(synthetic_log('legacy'));m.write_text(synthetic_log('desired'));prior=verify(l,o,'legacy',101);verify(m,n,'desired',0,prior)
        c=d/'compile.log';c.write_text('error[E0432]: unresolved import `tria_wgpu::GpuDisplayViewportError`\nerror[E0599]: no method named `render_display_viewport`\nerror: could not compile tria-wgpu\n');compile_red(c,101)
        bad=0
        def reject(fn):
            nonlocal bad
            try:fn()
            except AssertionError:bad+=1
            else:raise AssertionError('synthetic invalid input accepted')
        original=l.read_text()
        for mutation in (original.replace('llvmpipe SYNTHETIC','Discrete SYNTHETIC',1),original.replace('role=reference','role=actual',1),original.replace('targets=21 controls=9','targets=20 controls=9'),original.replace('unresolved=true gap=','unresolved=false gap=',1),original.replace('left: 21','left: 20')):
            l.write_text(mutation);reject(lambda:verify(l,o,'legacy',101))
        l.write_text(original);reject(lambda:verify(l,o,'legacy',0));k=next(iter(old));p=o/k;b=p.read_bytes();p.write_bytes(bytes([b[0]^1])+b[1:]);reject(lambda:verify(l,o,'legacy',101));p.write_bytes(b)
        (o/'extra.rgba').write_bytes(b);reject(lambda:verify(l,o,'legacy',101));(o/'extra.rgba').unlink()
        prior['raw'][k]={'bytes':len(b),'sha256':'0'*64};reject(lambda:verify(m,n,'desired',0,prior));c.write_text(c.read_text().replace('E0599','E0308'));reject(lambda:compile_red(c,101));need(bad==10,'synthetic negative count')
    return {'pure_only':True,'synthetic_positive':3,'synthetic_rejected':bad,'rawCount':234,'expectedOldRed':21,'expectedNewRed':0,'changed':21,'retained':213,'oldRows':rows,'scratchCapAnalyticPixels':16777216,'logicalExtraColorBytes':67108864,'qualification':'Pure parser/analytic tests; no actual adapter or product runtime.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--pure',action='store_true');p.add_argument('--phase',choices=('legacy','desired'));p.add_argument('--log');p.add_argument('--raw');p.add_argument('--exit',type=int);p.add_argument('--compile-log');p.add_argument('--compile-exit',type=int);p.add_argument('--old-receipt');p.add_argument('--out');a=p.parse_args()
    if a.pure:print(json.dumps(pure(),sort_keys=True));return
    need(a.phase and a.log and a.raw and a.exit is not None and a.out,'actual inputs required');old=json.loads(Path(a.old_receipt).read_bytes())if a.old_receipt else None;q=verify(a.log,a.raw,a.phase,a.exit,old)
    if a.phase=='legacy':need(a.compile_log and a.compile_exit is not None,'missing actual desired compile proof');q['compile']=compile_red(a.compile_log,a.compile_exit)
    else:need(old is not None and not a.compile_log and a.compile_exit is None,'corrected must join immutable old receipt')
    f=Path(a.out);need(not f.exists(),'new receipt');f.write_text(json.dumps(q,sort_keys=True,indent=2)+'\n');print(f'PASS R76 {a.phase} raw234 targets21 controls9 rejects54 unresolved={q["unresolved"]} sha256={H(f.read_bytes())}')
if __name__=='__main__':main()
