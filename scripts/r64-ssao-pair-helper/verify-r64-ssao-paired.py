#!/usr/bin/env python3
"""Exact same-runner GPU old/new SSAO pair, historical anchors separately recorded."""
import argparse,base64,collections,hashlib,json,pathlib,sys,zlib
H=lambda b:hashlib.sha256(b).hexdigest()
BYTES=65536; MODES=('full1','full4','tier1')
CASES=('near-off','near-empty','near-repeat','near-zero','far-off','far-empty','parallel-off','parallel-empty','blocker-off','blocker-active','blocker-repeat','blocker-zero')
TARGET={'near-empty','near-repeat'}; POSITIVE={'blocker-active','blocker-repeat'}
NAMES={f'{m}-{c}.rgba' for m in MODES for c in CASES}
OLDPIN='b3646331e9c661ca40e1dac519b4d6c523a067cd1d76e4878841926c2c2375c0'
NEWPIN='17e98c38eabdac3b27405266abc9548be563ea4bf83d122b3c0f77afbdd56745'
def req(v,m):
    if not v:raise ValueError(m)
def rawmap(data,files,expected):
    req(set(files)==expected,'exact historical raw names')
    decoded={}
    for digest in set(files.values()):
        z=zlib.decompressobj();b=z.decompress(base64.b64decode(data[digest],validate=True),BYTES+1)
        req(z.eof and not z.unused_data and not z.unconsumed_tail and len(b)==BYTES and H(b)==digest,'exact historical anchored full payload')
        decoded[digest]=b
    return {n:decoded[h] for n,h in files.items()}
def historic(p,q):
    rb=p.read_bytes();nb=q.read_bytes();req(H(rb)==OLDPIN and H(nb)==NEWPIN,'exact both historical original raw map pins')
    o=json.loads(rb);n=json.loads(nb)
    req(o['scopes']['gpu']['providerArtifact']==17892774349 and n['providerArtifact']==17894413667 and n['originalWrapperFailed'] is True,'known actual historical originals')
    return rawmap(o['payloads'],o['scopes']['gpu']['files'],NAMES),rawmap(n['payloads'],n['raw'],NAMES)
def arm(root,name,expected):
    d=root/name;r=json.loads((d/'verified.json').read_text());ec=101 if expected=='red' else 0
    req(r.get('verified') and r['classification']==expected and r['scope']=='gpu' and r['actualExit']==ec and r['pureExit']==0 and r['rawFiles']==36 and r['rowCount']==36 and r['redModes']==(3 if expected=='red' else 0),'exact actual complete '+name+' primary')
    req(tuple(int((d/f'{k}.exit').read_text()) for k in ('pure','actual','guard'))==(0,ec,0),'actual selected paired exit '+name)
    files=list((d/'raw').iterdir());req(all(p.is_file() and not p.is_symlink() for p in files) and {p.name for p in files}==NAMES,'exact complete paired raw paths')
    raw={p.name:p.read_bytes() for p in files}
    req(r['raw']=={n:{'bytes':len(b),'sha256':H(b)} for n,b in raw.items()} and all(len(b)==BYTES for b in raw.values()),'actual paired complete raw hashes')
    req(tuple(x['mode'] for x in r['modes'])==MODES,'actual paired mode order')
    return r,raw
def pixels(a,b):
    hist=collections.Counter();change=[]
    for i,(x,y) in enumerate(zip(zip(*[iter(a)]*4),zip(*[iter(b)]*4))):
        if x!=y:
            hist[y[0]-x[0]]+=1;change.append((i,x,y))
    return hist,change
def anchor(a,b):
    hist,coords=pixels(a,b)
    return {'oldSha256':H(a),'newSha256':H(b),'exact':a==b,'changedPixels':len(coords),'first8':[{'x':i%128,'y':i//128,'old':x,'new':y} for i,x,y in coords[:8]],'redDeltaHistogram':dict(sorted(hist.items()))}
def check(q):
    e=q.root;source=(e/'source-pair.txt').read_text()
    for line in ('accepted_old=0ee78676809bbe507e9ff48d6924e01a017a0df1','product=72003b36bd787e7107dec0ed967811edd67bacb7','old_derived_tree=92e6edbe927374164dae5a7b0d96391f720713eb','new_tree=4a5025f4e07c590c831e125bd1fe5a1ebe01196f','M\tcrates/tria-render/src/post.rs','M\tcrates/tria-wgpu/shaders/post_v4.wgsl','old crates/tria-render/src/post.rs 98ebbde9356a1a85d7b2fa064c60de90209600ed','new crates/tria-render/src/post.rs b6547c6f5169bb287a3c15c1de61fba3b3ac348f','old crates/tria-wgpu/shaders/post_v4.wgsl 1a3c4967f6b1c4410515262083fa1a03298ac857','new crates/tria-wgpu/shaders/post_v4.wgsl 105dcdf45926106c49c482cb78768c6cbf19d192'):
        req(source.splitlines().count(line)==1,'exact arm tree/source pin '+line)
    srcs={}
    for l in source.splitlines():
        if l.startswith(('old ','new ')):
            a,p,h=l.split();req((a,p) not in srcs,'duplicate source row');srcs[a,p]=h
    req(len(srcs)==16,'exact source-pair dependency/fixture inventory')
    for p in ('Cargo.lock','crates/tria-wgpu/Cargo.lock','crates/tria-render/tests/r64_ssao_absent_depth_support/mod.rs','crates/tria-render/tests/r64_ssao_absent_depth.rs','crates/tria-wgpu/tests/r64_ssao_absent_depth.rs','scripts/verify-r64-ssao-absent-depth.py'):
        req(srcs['old',p]==srcs['new',p],'same pair source '+p)
    req(srcs['old','Cargo.lock']=='ecb4a66cbb1ae4138acc9175e62bf8e5a34a8c71' and srcs['old','crates/tria-wgpu/Cargo.lock']=='f255f49167cadfecd6e27b3b5dbca99a41b45a20','locked exact dependency source equality')
    req((e/'fetch.exit').read_text().strip()=='0' and 'rustc 1.101.0' in (e/'rustc.txt').read_text() and 'cargo 1.101.0' in (e/'cargo.txt').read_text() and 'mesa-vulkan-drivers' in (e/'mesa.txt').read_text(),'actual same-runner compiler, driver, lock provenance')
    ho,hn=historic(q.historical_old,q.historical_new);ro,old=arm(e,'old','red');rn,new=arm(e,'new','green')
    adapters=[x['actualAdapter'] for x in ro['modes']]
    req(adapters==[x['actualAdapter'] for x in rn['modes']] and all('llvmpipe' in a and 'backend: Vulkan' in a and 'device_type: Cpu' in a for a in adapters),'exact same actual software adapter label each paired mode')
    result={};unexpected=[];targets=positive=retained=0
    histold={};histnew={};decomposition={}
    for n in sorted(NAMES):
        m,c=n.split('-',1);c=c.removesuffix('.rgba');a,b=old[n],new[n];d={}
        hist,coords=pixels(a,b);d['changedPixels']=len(coords);d['redDeltaHistogram']=dict(sorted(hist.items()))
        d['oldSha256']=H(a);d['newSha256']=H(b);d['equal']=a==b;errs=[]
        cold=new[f'{m}-{"blocker-off" if c.startswith("blocker-") else "near-off"}.rgba']
        if c in TARGET or c in POSITIVE:
            bad=[(i,x,y) for i,x,y in coords if y[0]<x[0] or y[3]!=x[3] or tuple(cold[i*4:i*4+4])!=(255,255,255,255)]
            d['oppositeOrOutside']=len(bad);d['firstUnexpected']=[{'x':i%128,'y':i//128,'old':x,'new':y} for i,x,y in bad[:12]]
            if bad:errs.append('strict monotonic occupied-only same-host violation')
            if c in TARGET:
                targets+=1;d['class']='target'
                if a==b or b!=cold:errs.append('full target not changed exactly to cold')
            else:
                positive+=1;d['class']='positive'
                v=[255-b[(y*128+x)*4] for y in range(16,112) for x in range(56,62)]
                d['positiveRoiCount']=sum(x>=8 for x in v);d['positiveMax']=max(v)
                if d['positiveRoiCount']<400 or d['positiveMax']<16:errs.append('actual real blocker nonvacuity')
        else:
            retained+=1;d['class']='retained'
            if a!=b:errs.append('strict same-host retained complete buffer changed')
        if errs:unexpected.append({'file':n,'issues':errs})
        result[n]=d;histold[n]=anchor(ho[n],a);histnew[n]=anchor(hn[n],b)
        # Exact per-coordinate integer decomposition of historical opposite sign:
        # original_new-original_old = (paired_old-original_old)+(paired_new-paired_old)+(original_new-paired_new).
        neg=[]
        for i,(x,y) in enumerate(zip(zip(*[iter(ho[n])]*4),zip(*[iter(hn[n])]*4))):
            if y[0]<x[0]:
                j=i*4;d0=a[j]-x[0];d1=b[j]-a[j];d2=y[0]-b[j]
                req(d0+d1+d2==y[0]-x[0],'exact coordinate identity')
                neg.append((i,d0,d1,d2))
        if neg:
            decomposition[n]={'historicalNegativePixels':len(neg),'pairedStillNegative':sum(x[2]<0 for x in neg),'exactDeltaTriples':dict(collections.Counter(f'{a},{b},{c}' for _,a,b,c in neg)),'coordinateDeltaSha256':H(json.dumps(neg,separators=(',',':')).encode())}
    req((retained,targets,positive)==(24,6,6),'exact pair complete class inventory')
    return {'verified':not unexpected,'pairOldActualRed':3,'pairNewActualRed':0,'rawPerArm':36,'exactRetainedRequired':24,'targetsToColdRequired':6,'positiveOccupiedOnlyRequired':6,'unexpected':unexpected,'paired':result,'adapterLabels':adapters,'historicalOldExact':sum(d['exact'] for d in histold.values()),'historicalNewExact':sum(d['exact'] for d in histnew.values()),'historicalAnchorsLinked':all(d['exact'] for d in histold.values()) or all(d['exact'] for d in histnew.values()),'historicalOldAnchor':histold,'historicalNewAnchor':histnew,'historicalOppositeCoordinateDecomposition':decomposition,'qualification':'Strict actual same-host old/new monotonic, no numerical tolerance or workaround. Historical cross-run anchors separately quantified and not assumed linked; no external driver cause or original wrapper success claim.'}
def main():
    p=argparse.ArgumentParser()
    for n in ('root','historical-old','historical-new','out'):p.add_argument('--'+n,type=pathlib.Path,required=True)
    q=p.parse_args()
    try:r=check(q)
    except Exception as e:r={'verified':False,'error':str(e)}
    q.out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:v for k,v in r.items() if k not in ('paired','historicalOldAnchor','historicalNewAnchor')},sort_keys=True))
    return 0 if r['verified'] else 1
if __name__=='__main__':sys.exit(main())
