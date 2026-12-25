#!/usr/bin/env python3
"""Independent R54 native browser raw command/pixel checker; no renderer invocation."""
import argparse, hashlib, json, math, re, struct, zlib, copy
from pathlib import Path
if not __debug__:raise SystemExit('assertions required')
def need(x,msg):
    if not x:raise AssertionError(msg)
def digest(x):return hashlib.sha256(x).hexdigest()
def read_json(p):return json.loads(p.read_bytes(),parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
PLANS=[
 ('cold','cold',128),('record','record',128),('replay','replay',128),('color','replay',128),
 ('replace','cold',128),('replace-record','record',128),('replace-replay','replay',128),
 ('resize','cold',128),('resize-record','record',128),('resize-replay','replay',128),
 ('below','fallback',127),('below-again','fallback',127),('return','cold',128),('return-record','record',128),('return-replay','replay',128)]
REQUESTS={'/','/favicon.ico','/dist/gpu.js','/wasm/tria_wasm_gpu.js','/dist/engine.js','/dist/controls.js','/dist/options.js','/dist/models.js','/dist/views.js','/dist/asset-transport.js','/dist/images.js','/wasm/tria_wasm_gpu_bg.wasm'}
DESC=dict(label='Tria static opaque color bundle encoder',colorFormats=['rgba16float'],depthStencilFormat='depth32float',sampleCount=1,depthReadOnly=False,stencilReadOnly=True)
def decode_png(raw,expected):
    need(raw.startswith(b'\x89PNG\r\n\x1a\n'),'not actual PNG')
    pos=8;data=[];shape=None;ended=False
    while pos<len(raw):
        need(pos+12<=len(raw),'truncated PNG chunk')
        n=struct.unpack_from('>I',raw,pos)[0];kind=raw[pos+4:pos+8];start=pos+8;end=start+n
        need(end+4<=len(raw),'PNG chunk length')
        chunk=raw[start:end];crc=struct.unpack_from('>I',raw,end)[0]
        need(zlib.crc32(kind+chunk)&0xffffffff==crc,'PNG CRC');pos=end+4
        if kind==b'IHDR':
            need(shape is None and len(chunk)==13,'PNG IHDR')
            w,h,bits,typ,comp,filt,inter=struct.unpack('>IIBBBBB',chunk)
            need((w,h)==expected and bits==8 and typ in (2,6) and (comp,filt,inter)==(0,0,0),'unsupported or unsafe screenshot encoding');shape=w,h,3 if typ==2 else 4
        elif kind==b'IDAT':
            need(shape is not None and not ended,'PNG IDAT order');data.append(chunk)
        elif kind==b'IEND':
            need(n==0 and pos==len(raw) and data and not ended,'PNG IEND');ended=True;break
        else:need(kind[0]&32,'unexpected critical PNG chunk')
    need(shape is not None and ended,'incomplete PNG')
    w,h,bpp=shape;stride=w*bpp;maxdata=(stride+1)*h
    dz=zlib.decompressobj();plain=dz.decompress(b''.join(data),maxdata+1)
    need(len(plain)==maxdata and dz.eof and not dz.unused_data and not dz.unconsumed_tail,'PNG inflate length')
    previous=bytearray(stride);pixels=bytearray()
    def paeth(a,b,c):
        p=a+b-c;pa=abs(p-a);pb=abs(p-b);pc=abs(p-c)
        return a if pa<=pb and pa<=pc else b if pb<=pc else c
    for y in range(h):
        start=y*(stride+1);kind=plain[start];row=bytearray(plain[start+1:start+1+stride]);need(kind<=4,'unknown PNG filter')
        for x in range(stride):
            a=row[x-bpp] if x>=bpp else 0;b=previous[x];c=previous[x-bpp] if x>=bpp else 0
            delta=0 if kind==0 else a if kind==1 else b if kind==2 else (a+b)//2 if kind==3 else paeth(a,b,c);row[x]=(row[x]+delta)&255
        if bpp==4:pixels.extend(row)
        else:
            for i in range(0,stride,3):pixels.extend(row[i:i+3]);pixels.append(255)
        previous=row
    return w,h,bytes(pixels)
def strict_draws(draws,n):
    need(len(draws)==n,'actual native draw count')
    need(len({x['vertices']['0'][0] for x in draws})==n and len({x['index'][0] for x in draws})==n,'unique actual native mesh buffers')
    for i,x in enumerate(draws):
        need(re.fullmatch('Tria static untextured opaque unlit (cull|double)',x['pipeline']['label']) is not None,'actual static shader pipeline')
        need(all(type(v)is int and v>0 for v in (x['pipeline']['id'],x['groups']['0'][0],x['groups']['1'][0],x['vertices']['1'][0],x['vertices']['0'][0],x['index'][0])),'observed native resource identities')
        need(x['index'][1]=='uint32' and x['args']==[6,1,0,0,i],'exact native mesh/instance ranges')
def command_row(r,kind,n,backend,arm,last,seen):
    events=r['events']
    if backend=='webgl2':
        need(events==[] and r['glCalls']>=n,'actual downlevel indexed draw control');return None
    need(r['glCalls']==0,'wrong backend');scene=[x for x in events if x['kind']=='scene'];bundles=[x for x in events if x['kind']=='bundle']
    need(len(scene)==1 and len(events)==1+len(bundles),'exact native pass and encoder inventory');s=scene[0];need(s['otherDraws']==0,'no unrelated scene draw')
    if arm=='baseline' or kind in ('cold','fallback'):
        need(not bundles and s['executed']==[],'unexpected bundle in direct frame');strict_draws(s['draws'],n)
        return {'draws':s['draws']} if kind=='cold' else None
    need(s['draws']==[] and len(s['executed'])==1 and len(s['executed'][0])==1,'actual exclusive native execute only')
    bundle_id=s['executed'][0][0];need(type(bundle_id)is int and bundle_id>0,'actual native bundle identity')
    if kind=='record':
        need(len(bundles)==1 and bundle_id not in seen,'new bundle allocated once');seen.add(bundle_id);b=bundles[0]
        need(b['bundleId']==bundle_id and b['label']=='Tria static opaque color bundle' and b['otherDraws']==0 and b['executed']==[],'genuine native finish/execute')
        need(b['descriptor']==DESC,'actual render-bundle compatibility')
        strict_draws(b['draws'],n);need(last is not None and b['draws']==last['draws'],'recorded actual resource and range stream equals preceding direct')
        return dict(bundleId=bundle_id,draws=b['draws'])
    need(not bundles and last is not None and bundle_id==last['bundleId'],'actual bundle identity reused without creation or re-encoding');return last
def package_report(report,reference):
    need(report['reference']==reference and report['arm']==reference['arm'],'external exact bound reference')
    need(report['package']==report['packageAfter']==reference['memberHashes'] and len(report['package'])==reference['memberCount'],'actual installed member pre/post identity')
    need(report['package']['wasm/BUILD_BINDING.json']['sha256']==reference['bindingSha256'],'exact bound generated artifact')
    need(sum(x['bytes']for x in report['package'].values())==reference['unpackedBytes'],'unpacked full inventory')
    need(all(re.fullmatch('[0-9a-f]{64}',x['sha256']) and type(x['bytes'])is int and x['bytes']>0 for x in report['package'].values()),'actual package member map')
def lane(root,backend,arm,ref_path):
    ref_raw=ref_path.read_bytes();ref=read_json(ref_path);r=read_json(root/'report.json')
    need(r['pass'] is True and r['schema']==1 and r['backend']==backend and r['arm']==arm and r['cleanup'] is True and 'error' not in r,'successful original actual process and exact native restoration')
    need(r['referenceSha256']==digest(ref_raw),'external reference bytes');package_report(r,ref)
    need(r['pageErrors']==[] and r['external']==[],'no browser/external request errors')
    need(all(x['method']=='GET' and x['path'] in REQUESTS for x in r['requests']) and REQUESTS-{'/favicon.ico'} <= {x['path']for x in r['requests']},'exact loopback module requests')
    need(r['launch']['profile']==('software-vulkan-headful' if backend=='webgpu' else 'default') and r['launch']['headless']==(backend=='webgl2'),'actual forced browser profile')
    if backend=='webgpu':
        need(r['launch']['mode']=='headful-x11' and '--ozone-platform=x11'in r['launch']['flags'] and '--disable-vulkan-surface' not in r['launch']['flags'],'genuine headful Vulkan launch')
        need(re.search('llvmpipe|swiftshader|lavapipe|software',' '.join(str(x)for x in r['initial']['adapter'].values()),re.I) is not None,'observed software adapter')
        need(r['initial']['targetDescriptor']['format']in ('bgra8unorm','rgba8unorm'),'actual 8-bit presentation')
    else:need('--use-angle=swiftshader'in r['launch']['flags'] and 'WebGL 2' in r['initial']['adapter']['version'],'actual GL2 separate control')
    need(r['initial']['backend']==backend and r['initial']['sameConfiguredDevice'] is True and r['initial']['canvas']==[192,128] and ('WebGPU' if backend=='webgpu' else 'WebGL2') in r['initial']['label'],'native configured backend identity')
    need(len(r['frames'])==len(PLANS) and {p.name for p in root.iterdir()}=={'report.json'}|{n+'.'+s for n,_,_ in PLANS for s in ('png','rgba')},'exact raw file inventory')
    seen=set();last=None;images={};stats={};rows={}
    for i,(row,(name,kind,n)) in enumerate(zip(r['frames'],PLANS)):
        need(row['name']==name and row['kind']==kind and row['nativeFence']==backend and row['ready'] is True and row['errors']==[] and row['losses']==[],'exact positive frame/fence/control order')
        w,h=(192,128) if i<7 else (200,144);need((row['width'],row['height'])==(w,h),'actual resized extent')
        need(row['stats']==dict(instances=n,triangles=n*2,drawCalls=n,shadowDrawCalls=0,residentMeshes=128,residentTextures=0),'exact logical draw/triangles/residency unchanged')
        last=command_row(row,kind,n,backend,arm,last,seen)
        raw=(root/(name+'.rgba')).read_bytes();png=(root/(name+'.png')).read_bytes()
        need(row['image']==dict(bytes=len(raw),sha256=digest(raw),pngSha256=digest(png)) and decode_png(png,(w,h))==(w,h,raw),'actual screenshot and independent complete RGBA match')
        need(len(raw)==w*h*4 and all(x==255 for x in raw[3::4]),'opaque full raw extent')
        scale=h/(2*math.tan(math.pi/6)*10);cols=[[255,0,0],[0,255,0],[0,0,255],[255,255,0]]
        if i>=3:cols[0]=[255,0,255]
        need(len(row['coords'])==128,'all 128 independent probe centers')
        for j,coord in enumerate(row['coords']):
            analytic=[math.floor(w/2+(j%16-7.5)*.75*scale),math.floor(h/2-(j//16-3.5)*.75*scale)]
            need(coord==analytic,'independent projection of authored probe')
            x,y=coord;pixel=list(raw[4*(y*w+x):4*(y*w+x)+4]);want=[0,0,0] if j==0 and n==127 else cols[j%4]
            need(all(abs(a-b)<=3 for a,b in zip(pixel,want+[255])),'visible exact color/hidden probe')
        images[name]=raw;stats[name]=row['stats'];rows[name]=row['image']
    for group in [('cold','record','replay'),('replace','replace-record','replace-replay'),('resize','resize-record','resize-replay','return','return-record','return-replay'),('below','below-again')]:
        need(len({digest(images[x])for x in group})==1,'same-state full image repeat')
    need(len({digest(images[x])for x in ('cold','color','replace','resize','below')})==5,'nonvacuous color/geometry/extent/visibility changes')
    need(len(seen)==(4 if backend=='webgpu' and arm=='corrected' else 0),'exact record generations')
    return dict(browser=r['browser'],node=r['node'],initial=r['initial'],launch=r['launch'],reference=ref,package=r['package'],images=rows,stats=stats,recordGenerations=len(seen)),images
def self_test():
    # Synthetic parser controls only, never renderer evidence.
    draws=[dict(pipeline=dict(id=1,label='Tria static untextured opaque unlit double'),groups={'0':[2],'1':[3]},vertices={'0':[10+i],'1':[4]},index=[200+i,'uint32'],args=[6,1,0,0,i]) for i in range(128)]
    cold=dict(glCalls=0,events=[dict(kind='scene',draws=draws,executed=[],otherDraws=0)])
    record=dict(glCalls=0,events=[dict(kind='bundle',draws=draws,bundleId=999,label='Tria static opaque color bundle',descriptor=DESC,otherDraws=0,executed=[]),dict(kind='scene',draws=[],otherDraws=0,executed=[[999]])])
    replay=dict(glCalls=0,events=[dict(kind='scene',draws=[],otherDraws=0,executed=[[999]])])
    seen=set();pending=command_row(cold,'cold',128,'webgpu','corrected',None,seen)
    ready=command_row(record,'record',128,'webgpu','corrected',pending,seen)
    need(command_row(replay,'replay',128,'webgpu','corrected',ready,seen)==ready,'positive replay')
    command_row(cold,'record',128,'webgpu','baseline',None,set())
    command_row(dict(glCalls=128,events=[]),'record',128,'webgl2','corrected',None,set())
    bad=[]
    for source,kind,last,change in [
      (record,'record',pending,lambda x:x['events'][0]['draws'][0]['args'].__setitem__(4,8)),
      (record,'record',pending,lambda x:x['events'][0]['descriptor'].__setitem__('sampleCount',4)),
      (record,'record',pending,lambda x:x['events'][0]['draws'][1]['vertices'].__setitem__('0',[10])),
      (record,'record',pending,lambda x:x['events'][1]['executed'].__setitem__(0,[998])),
      (replay,'replay',ready,lambda x:x['events'][0]['executed'].__setitem__(0,[998])),
      (replay,'replay',ready,lambda x:x['events'][0]['draws'].append(draws[0])),
      (cold,'cold',None,lambda x:x['events'][0]['draws'].pop()),
      (cold,'cold',None,lambda x:x['events'][0].__setitem__('otherDraws',1))]:
        row=copy.deepcopy(source);change(row)
        try:command_row(row,kind,128,'webgpu','corrected',last,set())
        except (AssertionError,KeyError,TypeError):bad.append(kind)
        else:raise AssertionError('negative trace incorrectly accepted')
    print('pure command oracle: five positive / eight negative controls pass; no runtime')
def main():
    p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('root',type=Path,nargs='?');p.add_argument('baseline_ref',type=Path,nargs='?');p.add_argument('corrected_ref',type=Path,nargs='?');p.add_argument('receipt',type=Path,nargs='?');a=p.parse_args()
    if a.self_test:self_test();return
    need(all([a.root,a.baseline_ref,a.corrected_ref,a.receipt]),'four explicit raw paths')
    verified={};refs={'baseline':a.baseline_ref,'corrected':a.corrected_ref}
    need(read_json(a.baseline_ref)['commit']!=read_json(a.corrected_ref)['commit'],'different independently pinned baseline and corrected commits')
    for backend in ('webgpu','webgl2'):
        old,old_raw=lane(a.root/('baseline-'+backend),backend,'baseline',refs['baseline'])
        new,new_raw=lane(a.root/('corrected-'+backend),backend,'corrected',refs['corrected'])
        need(old['stats']==new['stats'] and old_raw==new_raw,'same backend exact full old/new pixels and logical stats')
        need(old['browser']==new['browser'] and old['node']==new['node'] and old['initial']['adapter']==new['initial']['adapter'] and old['launch']==new['launch'],'paired actual software backend/browser identity')
        verified[backend]={'baseline':old,'corrected':new,'exactRGBA':len(PLANS)}
    a.receipt.write_text(json.dumps(dict(verified=True,scope='Actual untimed software-browser command observation; no hardware, general parity or speed claim',pairedFrames=30,rgbaFiles=60,pngFiles=60,lanes=verified),indent=2)+'\n')
    print('PASS: four actual pinned package/backend lanes, 60 PNG/RGBA, 30 exact old/new full pixel pairs, native record and reuses plus GL2 fallback.')
if __name__=='__main__':main()
