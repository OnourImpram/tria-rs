#!/usr/bin/env python3
"""Independently classify actual R64 absent-depth SSAO witness, no rendering."""
import argparse,hashlib,json,math,pathlib,re,struct,sys
W=128;BYTES=W*W*4
BLACK=bytes((0,0,0,255));WHITE=bytes((255,255,255,255))
CASES=(
 ('near-off',10,4,False,False,2),('near-empty',10,4,False,True,2),
 ('near-repeat',10,4,False,True,2),('near-zero',10,4,False,True,0),
 ('far-off',20,4,False,False,2),('far-empty',20,4,False,True,2),
 ('parallel-off',10,0,False,False,2),('parallel-empty',10,0,False,True,2),
 ('blocker-off',10,4,True,False,2),('blocker-active',10,4,True,True,2),
 ('blocker-repeat',10,4,True,True,2),('blocker-zero',10,4,True,True,0))
MODES={'cpu':('cpu1','cpu4'),'gpu':('full1','full4','tier1')}
GPU_MODES={'full1':('WebGpuFull',1),'full4':('WebGpuFull',4),'tier1':('WebGl2Downlevel',1)}
ROW=re.compile(r'^R64_SSAO_ROW mode=(\w+) case=([\w-]+) far=([\d.]+) slope=([\d.]+) blocker=(true|false) enabled=(true|false) intensity=([\d.]+) radius=([\d.]+) bias=([\d.]+) bytes=(\d+) depth_bytes=(\d+) instances=(\d+) triangles=(\d+) color_draws=(\d+) shadow_draws=0 graph=(cpu|true|false) native_stats=(true|false)$')
ADAPTER=re.compile(r'^R64_SSAO_ADAPTER mode=(\w+) tier=(\w+) samples=(\d+) hdr=Rgba16Float (AdapterInfo \{.*\})$')
SCOPE=re.compile(r'^R64_SSAO_SCOPE mode=(\w+) rows=12 old=(true|false) complete_cold_exact=(true|false) dark_roi=(\d+) max_dark=(\d+) positive_roi=(\d+) positive_max=(\d+) controls_exact=true$')
DONE=re.compile(r'^R64_SSAO_DONE backend=(cpu|gpu) rows=(\d+) red=(\d+) workers_exact=(true|none)$')
ANALYTIC=re.compile(r'^R64_SSAO_ANALYTIC at=61,65 tap=90,62 near_dot=([\d.]+) near_range=([\d.]+) pseudo=([\d.]+) far_range=([\d.]+) far_sum=([\d.]+) real_sum=([\d.]+) occupied=false real=true roi=576$')
def H(b):return hashlib.sha256(b).hexdigest()
def need(v,m):
    if not v:raise ValueError(m)
def tags(mode,n,ext='rgba'):return f'{mode}-{n}.{ext}'
def wx(x):return (x+.5)/32-2
def occupied(x,blocker):return 16<=x<64 or blocker and 68<=x<112
def geometry_values():
    hx,hy=30,32
    angle=(52.982918*((.06711056*hx+.00583715*hy)%1)%1)*math.tau+2.3999632
    r=96*math.sqrt(1.5/16)
    qx,qy=61+round(math.cos(angle)*r),65+round(math.sin(angle)*r)
    need((qx,qy)==(90,62) and occupied(61,False) and not occupied(qx,False) and occupied(qx,True),'independent analytic actual tap indexes / occupancy')
    p=(wx(61),-wx(65),-9-4*wx(61))
    def calc(z):
        v=(wx(qx)-p[0],-wx(qy)-p[1],z-p[2]);vv=sum(x*x for x in v)
        nd=(4*v[0]+v[2])/math.sqrt(17);near=max(0,1-vv/9)
        return nd,math.sqrt(vv),near*near*max(nd-.02,0)/math.sqrt(vv+1e-6)
    nd,near_r,near_o=calc(-10);_,far_r,far_o=calc(-20);_,_,actual_o=calc(-8.4)
    need(nd>.55 and near_r<1.7 and near_o>.17 and far_r>11 and far_o==0 and actual_o>near_o,'independent physically absent point false positive, long-far rejection and genuine blocker')
    return (nd,near_r,near_o,far_r,far_o,actual_o)
def geometry(log,which,scope):
    test='r64_ssao_absent_depth_analytic' if which=='pure' else 'actual_ssao_absent_depth_'+scope
    rows=[]
    for line in log.splitlines():
        prefix=f'test {test} ... '
        if line.startswith(prefix+'R64_SSAO_ANALYTIC'):line=line[len(prefix):]
        if line.startswith('R64_SSAO_ANALYTIC'):
            m=ANALYTIC.fullmatch(line);need(m,'exact analytic log row');rows.append(m)
    need(len(rows)==1,'one analytic oracle '+which)
    need(all(abs(float(x)-y)<1e-7 for x,y in zip(rows[0].groups(),geometry_values())),'exact independent geometric tap analytic values')
def unique(log,regex,prefix,key):
    r={}
    for line in log.splitlines():
        if line.startswith(prefix):
            m=regex.fullmatch(line);need(m,'malformed actual marker '+line)
            k=key(m);need(k not in r,'duplicate actual marker '+str(k));r[k]=m
    return r
def mask(block):
    return b''.join(WHITE if occupied(x,block) else BLACK for x in range(W))*W
def metric(image,threshold):
    d=[255-image[(y*W+x)*4] for y in range(16,112) for x in range(56,62)]
    need(len(d)==576,'exact projected interior ROI')
    return sum(v>=threshold for v in d),max(d)
def validate_depth(d,far,slope,block):
    need(len(d)==BYTES,'exact CPU full depth bytes')
    vals=struct.unpack('<16384f',d)
    for i,v in enumerate(vals):
        x=i%W
        if not occupied(x,block):
            need(d[i*4:i*4+4]==b'\x00\x00\x80\x3f','actual unoccupied exact clear depth1')
        else:
            z=-8.4 if block and 68<=x<112 else -9-slope*wx(x)
            wanted=(-z-.1)/(far-.1)
            need(math.isfinite(v) and 0<v<.99999 and abs(v-wanted)<2e-5,'actual independent CPU complete analytic occupied depth')
def check(a):
    modes=MODES[a.scope];cpu=a.scope=='cpu'
    log=a.log.read_text();pure=a.pure_log.read_text();rc=int(a.exit_file.read_text());pure_rc=int(a.pure_exit.read_text())
    geometry(pure,'pure',a.scope);geometry(log,'actual',a.scope)
    need(pure_rc==0 and re.search(r'test result: ok\. 1 passed; 0 failed;',pure),'actual selected analytic pure pass')
    adapters=unique(log,ADAPTER,'R64_SSAO_ADAPTER',lambda m:m[1])
    need(tuple(adapters)==(() if cpu else modes),'exact ordered actual mode adapter inventory')
    for mode,m in adapters.items():
        need((m[2],int(m[3]))==GPU_MODES[mode] and 'llvmpipe' in m[4] and 'device_type: Cpu' in m[4] and 'backend: Vulkan' in m[4],'actual software adapter, native tier and samples')
    rows=unique(log,ROW,'R64_SSAO_ROW',lambda m:(m[1],m[2]))
    scopes=unique(log,SCOPE,'R64_SSAO_SCOPE',lambda m:m[1])
    need(tuple(rows)==tuple((m,c[0]) for m in modes for c in CASES) and tuple(scopes)==modes,'exact ordered all actual case and scope markers')
    files=list(a.raw.iterdir())
    need(all(p.is_file() and not p.is_symlink() and p.suffix in ('.rgba','.f32le') for p in files),'exact regular native raw path types')
    data={p.name:p.read_bytes() for p in files}
    expected={tags(m,c[0],ext) for m in modes for c in CASES for ext in (('rgba','f32le') if cpu else ('rgba',))}
    need(set(data)==expected and all(len(b)==BYTES for b in data.values()),'exact complete native raw inventory and extent')
    summaries=[];red=0
    for m in modes:
        get=lambda n:data[tags(m,n)]
        for c,far,slope,block,enabled,intensity in CASES:
            v=rows[m,c];count=2 if block else 1
            need(float(v[3])==far and float(v[4])==slope and (v[5]=='true')==block and (v[6]=='true')==enabled and float(v[7])==intensity and float(v[8])==3 and float(v[9])==.02 and int(v[10])==BYTES and int(v[11])==(BYTES if cpu else 0) and (int(v[12]),int(v[13]),int(v[14]))==(count,2*count,count) and v[15]==('cpu' if cpu else str(enabled).lower()) and (v[16]=='true')==(not cpu),'actual exact authored setup/graph/native draw count marker '+m+'/'+c)
            b=get(c);reference=mask(block)
            need(all(p[0]==p[1]==p[2] and p[3]==255 for p in (b[i:i+4] for i in range(0,BYTES,4))),'actual full opaque grayscale')
            need(all(b[i:i+4]==BLACK for i in range(0,BYTES,4) if reference[i:i+4]==BLACK),'all exact actual empty color')
            if not enabled or intensity==0:need(b==reference,'exact complete projected disabled/zero color mask')
            if cpu:validate_depth(data[tags(m,c,'f32le')],far,slope,block)
        cold=get('near-off')
        need(all(get(n)==cold for n in ('near-zero','far-off','far-empty','parallel-off','parallel-empty')),'exact full isolated near/far/parallel/zero negative controls')
        need(get('near-empty')==get('near-repeat') and get('blocker-active')==get('blocker-repeat') and get('blocker-off')==get('blocker-zero'),'exact complete target and positive repeat controls')
        if cpu:
            for x,y in (('near-off','near-empty'),('near-off','near-repeat'),('near-off','near-zero'),('far-off','far-empty'),('parallel-off','parallel-empty'),('blocker-off','blocker-active'),('blocker-off','blocker-repeat'),('blocker-off','blocker-zero')):
                need(data[tags(m,x,'f32le')]==data[tags(m,y,'f32le')],'actual same CPU source depth unchanged by SSAO')
        positive,pmax=metric(get('blocker-active'),8)
        need(positive>=400 and pmax>=16 and get('blocker-active')!=get('blocker-off'),'actual real occluder nonvacuous')
        dark,mx=metric(get('near-empty'),3)
        corrected=get('near-empty')==cold
        old=dark>=384 and mx>=8 and not corrected
        need(old!=corrected,'inconclusive actual absent-depth target '+m)
        k=scopes[m]
        need((k[2]=='true',k[3]=='true',int(k[4]),int(k[5]),int(k[6]),int(k[7]))==(old,corrected,dark,mx,positive,pmax),'actual scope markers exactly rederived')
        summaries.append({'mode':m,'old':old,'completeColdExact':corrected,'darkRoiCount':dark,'maxDark':mx,'positiveRoiCount':positive,'positiveMaxDark':pmax,'actualAdapter':adapters[m][4] if not cpu else None})
        red+=int(old)
    if cpu:
        need(all(data[tags('cpu1',c[0],ext)]==data[tags('cpu4',c[0],ext)] for c in CASES for ext in ('rgba','f32le')),'actual exact complete worker count color/depth')
    dones=[DONE.fullmatch(s) for s in log.splitlines() if s.startswith('R64_SSAO_DONE')]
    need(len(dones)==1 and dones[0] and (dones[0][1],int(dones[0][2]),int(dones[0][3]),dones[0][4])==(a.scope,len(modes)*12,red,'true' if cpu else 'none'),'actual exact terminal')
    if a.expect=='red':need(rc==101 and red==len(modes) and 'R64 SSAO absent-depth occlusion gap' in log and re.search(r'test result: FAILED\. 0 passed; 1 failed;',log),'exact genuine old guarded red (no partial/setup)')
    else:need(rc==0 and red==0 and re.search(r'test result: ok\. 1 passed; 0 failed;',log),'actual corrected exact green')
    return {'verified':True,'scope':a.scope,'classification':a.expect,'actualExit':rc,'pureExit':pure_rc,'redModes':red,'rowCount':len(rows),'rawFiles':len(data),'modes':summaries,'analytic':geometry_values(),'raw':{n:{'bytes':len(b),'sha256':H(b)} for n,b in data.items()},'claim':'Scoped canonical orthographic tilted isolated receiver near far clip and actual positive blocker; no cross-backend pixel equivalence, general SSAO, hardware, browser or performance claim.'}
def main():
    p=argparse.ArgumentParser()
    for n in ('raw','log','exit-file','pure-log','pure-exit','out'):p.add_argument('--'+n,type=pathlib.Path,required=True)
    p.add_argument('--scope',choices=tuple(MODES),required=True);p.add_argument('--expect',choices=('red','green'),required=True);a=p.parse_args()
    try:r=check(a)
    except Exception as e:r={'verified':False,'classification':'inconclusive','error':str(e)}
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:v for k,v in r.items() if k!='raw'},sort_keys=True));raise SystemExit(0 if r['verified'] else 1)
if __name__=='__main__':main()
