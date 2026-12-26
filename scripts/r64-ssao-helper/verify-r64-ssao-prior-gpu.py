#!/usr/bin/env python3
"""Recompute existing GPU post/parity limits from complete actual PNGs and verify shader gates."""
import argparse,collections,hashlib,json,math,pathlib,re,struct,sys,zlib
H=lambda b:hashlib.sha256(b).hexdigest()
POST_CASES=('middle','orthographic','far','near','near_ao_bloom','still','pan','dolly','truck','grain','thin','default','wide','widest','glass_and_cutout','orthographic_line','everything')
PROFILES={'Vulkan · 1× x1':(1,'false',1.5),'Vulkan · Tier1 x1':(1,'true',1.5),'Vulkan · 4× MSAA x4':(4,'false',4.)}
PARITY=('clay','metal','layers','glass','blended','texture','normal map','lamps','window','toon window','hemisphere','fog','cascades','studio clay','studio mirror','studio metal','room metal','room rough','room glass','aces','agx','bloom','occlusion','fxaa','fxaa grain','low sun','holey opaque image','scales','instances','lines and points','glowing lines')
def need(x,m):
    if not x:raise ValueError(m)
def png(path,w,h):
    # Tria native encoder emits lossless RGBA8, exactly IHDR+IDAT+IEND, filters Sub/Up.
    b=path.read_bytes();need(b[:8]==b'\x89PNG\r\n\x1a\n','PNG signature')
    pos=8;chunks=[]
    while pos<len(b):
        need(pos+12<=len(b),'PNG complete chunk framing')
        n,kind=struct.unpack_from('>I4s',b,pos);end=pos+8+n
        need(end+4<=len(b),'PNG complete chunk payload')
        data=b[pos+8:end];crc=struct.unpack_from('>I',b,end)[0]
        need(zlib.crc32(kind+data)==crc,'PNG chunk CRC')
        chunks.append((kind,data));pos=end+4
    need([k for k,v in chunks]==[b'IHDR',b'IDAT',b'IEND'] and pos==len(b),'exact Tria PNG chunk inventory')
    need(chunks[0][1]==struct.pack('>IIBBBBB',w,h,8,6,0,0,0) and chunks[2][1]==b'','exact native PNG RGBA dimensions')
    z=zlib.decompressobj();dec=z.decompress(chunks[1][1],(w*4+1)*h+1)
    need(z.eof and not z.unconsumed_tail and not z.unused_data and len(dec)==(w*4+1)*h,'complete bounded decoded PNG')
    stride=w*4;previous=bytes(stride);out=bytearray()
    for i in range(h):
        row=bytearray(dec[i*(stride+1)+1:(i+1)*(stride+1)])
        code=dec[i*(stride+1)];need(code in (1,2),'exact Tria Sub/Up row filter')
        if code==1:
            for x in range(4,stride):row[x]=(row[x]+row[x-4])&255
        else:
            for x in range(stride):row[x]=(row[x]+previous[x])&255
        out.extend(row);previous=row
    return out,{'pngSha256':H(b),'rgbaSha256':H(out),'width':w,'height':h,'pngBytes':len(b),'rgbaBytes':len(out)}
def logpass(e,name,count):
    log=(e/(name+'.log')).read_text()
    need((e/(name+'.exit')).read_text().strip()=='0' and len(re.findall(r'test result: ok\. '+str(count)+r' passed; 0 failed; 0 ignored;',log))==1,'exact actual prior selector '+name)
    return log
def check(e):
    post=logpass(e,'prior-post',4)
    # First line of an individual test can follow the libtest progress prefix.
    found={}
    for m in re.finditer(r'(Vulkan · (?:1× x1|Tier1 x1|4× MSAA x4))\s+([a-z_]+)\s+(\d+\.\d{3})(?=\s|$)',post):
        key=(m[1],m[2]);need(key not in found,'duplicate actual post metric');found[key]=float(m[3])
    expected={(mode,case) for mode in PROFILES for case in POST_CASES}
    need(set(found)==expected,'exact 51 prior actual GPU post metric rows')
    files={f'{case}-{samples}-{forced}.png' for samples,forced,_ in PROFILES.values() for case in POST_CASES}
    need({p.name for p in (e/'post-png').iterdir()}==files,'exact prior actual paired post PNG inventory')
    reports=[]
    for mode,case in sorted(expected):
        samples,forced,limit=PROFILES[mode];n=f'{case}-{samples}-{forced}.png'
        data,meta=png(e/'post-png'/n,600,200)
        # One native PNG combines CPU and GPU sides, pixel for pixel.
        diff=sum(abs(data[4*(y*600+x)+k]-data[4*(y*600+x+300)+k]) for y in range(200) for x in range(300) for k in range(3))
        mean=diff/(300*200*3)
        need(mean<limit and abs(mean-found[mode,case])<=.0005000001,'independent exact full PNG mean and existing strict post limit')
        reports.append(dict(mode=mode,case=case,mean=mean,logged=found[mode,case],existingLimit=limit,**meta))
    outline={}
    for m in re.finditer(r'\b(skin|morph|mirror|shader): (\d+) pixels of outline, (\d+) differ',post):
        need(m[1] not in outline,'duplicate outline case')
        n,d=map(int,m.groups()[1:]);need(n>300 and d*50<n,'old exact outline guard')
        outline[m[1]]={'pixels':n,'different':d}
    need(set(outline)=={'skin','morph','mirror','shader'},'exact actual prior outline inventory')
    parity=logpass(e,'prior-parity',1)
    need(re.search(r'Vulkan · 1× on llvmpipe',parity),'actual Vulkan llvmpipe prior parity adapter')
    lines={}
    for l in parity.splitlines():
        m=re.fullmatch(r'(.+?)\s+(\d+\.\d{3})\s+(\d+\.\d{2})\s+(\d+\.\d{2})\s+%',l.strip())
        if m and m[1] in PARITY:
            need(m[1] not in lines,'duplicate parity row');lines[m[1]]=tuple(map(float,m.groups()[1:]))
    need(tuple(lines)==PARITY,'exact ordered 31 prior actual scene parity metrics')
    need({p.name for p in (e/'parity-png').iterdir()}=={f'{n}-{k}.png' for n in PARITY for k in ('cpu','gpu')},'exact 62 prior actual parity PNG inventory')
    ps={}
    for n in PARITY:
        a,am=png(e/'parity-png'/f'{n}-cpu.png',240,160);b,bm=png(e/'parity-png'/f'{n}-gpu.png',240,160)
        rgb=alpha=far=0
        for i in range(0,len(a),4):
            d=[abs(a[i+k]-b[i+k]) for k in range(4)]
            rgb+=sum(d[:3]);alpha+=d[3];far+=int(max(d[:3])>16)
        pixels=240*160;mean=max(rgb/(pixels*3),alpha/pixels);share=100*far/pixels
        oldmean,limit,oldshare=lines[n];expectedlimit=1.6 if n in ('lines and points','glowing lines') else .3
        need(limit==expectedlimit and mean<=limit and abs(mean-oldmean)<=.0005000001 and abs(share-oldshare)<=.0050000001,'independent full PNG parity mean/share existing exact limits')
        ps[n]={'mean':mean,'shareOver16':share,'existingLimit':limit,'cpu':am,'gpu':bm}
    shaders=logpass(e,'naga-webgl2',10)
    allwgsl=re.findall(r'\[WGSL OK\] (\S+) \((\d+) bytes\)',shaders)
    need(len(allwgsl)==6 and {n for n,_ in allwgsl}=={'clustered_pbr_v5.wgsl','csm_shadow_v5.wgsl','gaussian_splat_v5.wgsl','particles_v4.wgsl','post_v4.wgsl','primitives.wgsl'} and dict(allwgsl)['post_v4.wgsl']=='17731' and dict(allwgsl)['clustered_pbr_v5.wgsl']=='60420','exact full WGSL validation including exact R66 composed shader bytes')
    es=re.findall(r'\[TIER1 ES300 OK\] ([\w]+::[\w]+) \(ubos=(\d+), tex=(\d+), storage=(\d+), glsl=(\d+) B\)',shaders)
    expected_es={f'{module}::{entry}' for module,entries in {
        'pbr_tier1':('vs_main','fs_main','fs_unlit_opaque_untextured','vs_unlit_opaque_untextured_static','fs_unlit_opaque_untextured_static','fs_selection','fs_primitive'),
        'csm_tier1':('vs_csm_depth','fs_csm_depth'),
        'post_tier1':('vs_fullscreen','fs_bloom_downsample','fs_bloom_upsample','fs_ssao_blur','fs_main','fs_post_linear_plain','fs_post_linear_plain_encode','fs_fxaa'),
        'particles_v4':('vs_main','fs_main'),'gaussian_splat_v5':('vs_splat','fs_splat'),'primitives':('vs_debug_line','fs_debug_line','vs_custom')}.items() for entry in entries}
    need(len(es)==24 and {x[0] for x in es}==expected_es and all(int(u)<=11 and int(t)<=16 and s=='0' and int(l)>0 for n,u,t,s,l in es),'exact 24 prior composed ES300 resource closure rows')
    need('post_tier1::fs_ssao_blur' in {x[0] for x in es},'prior SSAO blur ES300 path')
    prior_closures={'pbr_tier1::vs_main': ('1', '4', '0'), 'pbr_tier1::fs_main': ('3', '12', '0'), 'pbr_tier1::fs_unlit_opaque_untextured': ('0', '1', '0'), 'pbr_tier1::vs_unlit_opaque_untextured_static': ('1', '2', '0'), 'pbr_tier1::fs_unlit_opaque_untextured_static': ('0', '0', '0'), 'pbr_tier1::fs_selection': ('0', '2', '0'), 'pbr_tier1::fs_primitive': ('0', '1', '0'), 'csm_tier1::vs_csm_depth': ('2', '5', '0'), 'csm_tier1::fs_csm_depth': ('0', '1', '0'), 'post_tier1::vs_fullscreen': ('0', '0', '0'), 'post_tier1::fs_bloom_downsample': ('1', '1', '0'), 'post_tier1::fs_bloom_upsample': ('1', '1', '0'), 'post_tier1::fs_ssao_blur': ('1', '1', '0'), 'post_tier1::fs_main': ('1', '4', '0'), 'post_tier1::fs_post_linear_plain': ('0', '1', '0'), 'post_tier1::fs_post_linear_plain_encode': ('0', '1', '0'), 'post_tier1::fs_fxaa': ('1', '1', '0'), 'particles_v4::vs_main': ('1', '0', '0'), 'particles_v4::fs_main': ('1', '1', '0'), 'gaussian_splat_v5::vs_splat': ('1', '0', '0'), 'gaussian_splat_v5::fs_splat': ('0', '0', '0'), 'primitives::vs_debug_line': ('1', '0', '0'), 'primitives::fs_debug_line': ('0', '0', '0'), 'primitives::vs_custom': ('1', '0', '0')}
    need({r[0]:tuple(r[1:4]) for r in es}==prior_closures,'exact all24 prior shader resource closures; no added bindings')
    # Existing Naga24 ES300 depth textureLoad limitation, not a new WebGL2 product claim.
    for tag,truth in [('DEPTH_1X_LOAD','false'),('DEPTH_1X_SAMPLE','true'),('DEPTH_MS_LOAD','false')]:
        need(len(re.findall(r'\[PROBE_B_'+tag+r'\] ok='+truth+r'\b',shaders))==1,'retain existing exact native GLSL depth capability probe')
    # R40/R64 actual full-module fs_ssao lowered successfully (R64 8282
    # bytes); standalone depth-load probes and MSAA remain unsupported.
    need(re.findall(r'\[PROBE_B OK\] post_v4\.wgsl::fs_ssao \((\d+) bytes GLSL\)',shaders)==['8282'],'actual full-module 1x SSAO diagnostic')
    need(len(re.findall(r'\[PROBE_B ERR\] post_v4\.wgsl::fs_ssao_msaa -> [^\n]+',shaders))==1,'retain known unsupported ES300 MSAA depth-load diagnostic')
    need(not re.search(r'\[PROBE_B ERR\] post_v4\.wgsl::fs_ssao ->',shaders),'correct exact full-module 1x status')
    return {'verified':True,'postActualCases':len(reports),'postPngCount':len(reports),'post':reports,'outline':outline,'parityActualScenes':len(ps),'parityPngCount':len(ps)*2,'parity':ps,'wgslValidated':dict(allwgsl),'es300Entries':es,'existingDepthLoadEs300Unsupported':True,'fullModule1xDiagnosticGlslBytes':8282,'qualification':'Actual native Vulkan llvmpipe prior post/parity metrics independently decoded from complete PNGs; original thresholds unchanged. Naga WGSL and supported ES300 inventory; no claim that depth textureLoad lowers to ES300, no actual browser or hardware inference.'}
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=pathlib.Path,required=True);ap.add_argument('--out',type=pathlib.Path,required=True);a=ap.parse_args()
    try:r=check(a.root)
    except Exception as e:r={'verified':False,'error':str(e)}
    a.out.write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
    print(json.dumps({k:v for k,v in r.items() if k not in ('post','parity','es300Entries')},sort_keys=True))
    return 0 if r['verified'] else 1
if __name__=='__main__':sys.exit(main())
