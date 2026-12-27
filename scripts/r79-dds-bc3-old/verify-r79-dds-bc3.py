#!/usr/bin/env python3
"""Fail-closed actual old/new native DDS proofs. r188 supplies only compressed wire metadata."""
import argparse,hashlib,json,math,re,struct,zlib
from pathlib import Path

NAMES=['one','crop','tiny','rows','endpoints']
HEALTHY=['r79_prior_rgba_tga_and_mtl_glb_exact','r79_prior_dds_malformed_and_caps_deny']
DESIRED=['r79_desired_dds_bc3_owned_rgba','r79_desired_dds_mtl_glb_cpu']
DENIALS=['magic','short-header','header-size','missing-pixel-format-flag','zero-height','zero-width','huge-width','linear-size','depth','mip-count','pixel-format-size','pixel-format-flags','dxt1','dxt2','dxt3','dxt4','dx10','no-caps-texture','cube','volume','short-block','extra-payload','valid-mipped','valid-dx10']
CAPS=['encoded-cap','dimension-cap','pixel-cap']
KINDS=['decode','unsupported','invalid','limit']
def req(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def meta(b):return dict(bytes=len(b),sha256=sha(b))
def parse(b):
    def pairs(items):
        d={}
        for k,v in items:
            req(k not in d,'duplicate JSON key '+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=pairs)
def fnv(b):
    n=0xcbf29ce484222325
    for x in b:n=((n^x)*0x100000001b3)&0xffffffffffffffff
    return n
def format_tga(w,h,rgba):
    header=bytearray(18);header[2]=2;struct.pack_into('<HH',header,12,w,h);header[16:]=bytes([32,40])
    return bytes(header)+b''.join(bytes([b,g,r,a]) for r,g,b,a in struct.iter_unpack('4B',rgba))
def patch(b,o,n):
    a=bytearray(b);struct.pack_into('<I',a,o,n);return bytes(a)
def expected_denials(wire):
    b=wire['crop'];a=wire['one'];fourcc=lambda s:int.from_bytes(s,'little')
    m=patch(patch(patch(a,8,0x000a1007),28,2),108,0x00401008)+a[128:]
    x=patch(b,84,fourcc(b'DX10'));x=x[:128]+struct.pack('<5I',77,3,0,1,0)+x[128:]
    out={
      'magic':b'XDDS'+b[4:],'short-header':b[:127],'header-size':patch(b,4,123),
      'missing-pixel-format-flag':patch(b,8,0x80007),'zero-height':patch(b,12,0),'zero-width':patch(b,16,0),
      'huge-width':patch(b,16,2**32-1),'linear-size':patch(b,20,16),'depth':patch(b,24,2),'mip-count':patch(b,28,2),
      'pixel-format-size':patch(b,76,31),'pixel-format-flags':patch(b,80,0x40),
      'dxt1':patch(b,84,fourcc(b'DXT1')),'dxt2':patch(b,84,fourcc(b'DXT2')),
      'dxt3':patch(b,84,fourcc(b'DXT3')),'dxt4':patch(b,84,fourcc(b'DXT4')),
      'dx10':patch(b,84,fourcc(b'DX10')),'no-caps-texture':patch(b,108,0),'cube':patch(b,112,0x200),
      'volume':patch(b,112,0x200000),'short-block':b[:-1],'extra-payload':b+b'\0',
      'valid-mipped':m,'valid-dx10':x,
    }
    req(set(out)==set(DENIALS),'exact authored malformed wire set')
    return out
def check_fixtures(base,o):
    req(set(o['samples'])==set(NAMES),'exact original sample inventory')
    wires={};rgba={}
    for n in NAMES:
        s=o['samples'][n];b=(base/(n+'.dds')).read_bytes();p=(base/(n+'.rgba')).read_bytes()
        w,h=s['width'],s['height'];blocks=bytes.fromhex(s['blocksHex'])
        header=b'DDS '+struct.pack('<7I',124,0x81007,h,w,len(blocks),0,0)+bytes(44)+struct.pack('<8I',32,4,int.from_bytes(b'DXT5','little'),0,0,0,0,0)+struct.pack('<5I',0x1000,0,0,0,0)
        req(b==header+blocks and len(blocks)==math.ceil(w/4)*math.ceil(h/4)*16 and meta(b)==dict(bytes=s['wireBytes'],sha256=s['wireSha256']),'exact authored source '+n)
        req(p==bytes.fromhex(s['rgbaHex']) and len(p)==w*h*4 and meta(p)==dict(bytes=s['rgbaBytes'],sha256=s['rgbaSha256']),'exact literal independent oracle '+n)
        wires[n]=b;rgba[n]=p
    return wires,rgba
def old_error(kind, encoded):
    req(kind in ('decode','unsupported'),'old decoder absent rather than unrelated failure')
    message=bytes.fromhex(encoded).decode().lower()
    req(('dds' in message and ('not supported' in message or 'unsupported' in message)) or 'unrecognized image encoding' in message,'exact expected missing DDS decoder meaning')
    return message
def png_rgba(b):
    req(b.startswith(b'\x89PNG\r\n\x1a\n'),'actual exported PNG')
    i=8;parts=[];shape=None;done=False
    while i<len(b):
        n=struct.unpack_from('>I',b,i)[0];tag=b[i+4:i+8];c=b[i+8:i+8+n]
        req(len(c)==n and i+12+n<=len(b) and zlib.crc32(tag+c)==struct.unpack_from('>I',b,i+8+n)[0],'actual PNG chunk framing/CRC')
        i+=12+n
        if tag==b'IHDR':
            req(shape is None and len(c)==13,'one actual IHDR')
            w,h,depth,kind,compress,filt,interlace=struct.unpack('>IIBBBBB',c)
            req((depth,kind,compress,filt,interlace)==(8,6,0,0,0) and (w,h)==(8,8),'actual RGBA8 export')
            shape=w,h
        elif tag==b'IDAT':parts.append(c)
        elif tag==b'IEND':
            req(not c and i==len(b),'actual terminal IEND');done=True
    req(shape and parts and done,'actual PNG complete')
    w,h=shape;expected=h*(1+w*4);decomp=zlib.decompressobj();raw=decomp.decompress(b''.join(parts),expected+1)
    req(len(raw)==expected and decomp.eof and not decomp.unconsumed_tail and not decomp.unused_data,'actual bounded PNG scanline size')
    out=bytearray();prev=bytes(w*4)
    for y in range(h):
        off=y*(w*4+1);f=raw[off];row=bytearray(raw[off+1:off+1+w*4]);req(0<=f<=4,'PNG filter')
        for x,v in enumerate(row):
            a=row[x-4] if x>=4 else 0;b=prev[x];c=prev[x-4] if x>=4 else 0
            if f==0:delta=0
            elif f==1:delta=a
            elif f==2:delta=b
            elif f==3:delta=(a+b)//2
            else:
                p=a+b-c;pa,pb,pc=abs(p-a),abs(p-b),abs(p-c)
                delta=a if pa<=pb and pa<=pc else b if pb<=pc else c
            row[x]=(v+delta)&255
        out.extend(row);prev=row
    return bytes(out)
def glb_tex(glb,rgba):
    req(glb[:12]==b'glTF'+struct.pack('<II',2,len(glb)),'actual GLB header')
    n,tag=struct.unpack_from('<I4s',glb,12);req(tag==b'JSON','actual JSON chunk');doc=parse(glb[20:20+n].rstrip(b' \0'))
    off=20+n;m,tag=struct.unpack_from('<I4s',glb,off);req(tag==b'BIN\0' and off+8+m==len(glb),'actual BIN chunk')
    payload=glb[off+8:];mat=doc['materials'][0];req(mat['alphaMode']=='BLEND' and mat['pbrMetallicRoughness']['baseColorFactor']==[1,1,1,0.75],'actual source blend factor')
    tex=doc['textures'][mat['pbrMetallicRoughness']['baseColorTexture']['index']];im=doc['images'][tex['source']];req(im['mimeType']=='image/png','actual ordinary GLB texture encoding')
    v=doc['bufferViews'][im['bufferView']];start=v.get('byteOffset',0);end=start+v['byteLength'];req(v['buffer']==0 and 0<=start<end<=len(payload),'actual embedded PNG span')
    req(png_rgba(payload[start:end])==rgba,'actual embedded PNG full independent RGBA')
def facade(line,label,raw,rgba):
    m=re.fullmatch(r'R79_DDS_FACADE case='+label+r' selected=true rgba=([0-9a-f]+) frame=(\d+) depth=(\d+) glb=(\d+) glb_bytes=(\d+) covered=(\d+) resource_exact=true stage_budget_exact=true workers_exact=true reopen_exact=true',line)
    req(m is not None,'exact native actual facade marker '+label);tex,frame,depth,g,n,c=m.groups()
    p=raw[label+'.texture.rgba'];f=raw[label+'.frame.rgba'];d=raw[label+'.frame.depth'];glb=raw[label+'.glb']
    req(bytes.fromhex(tex)==p==rgba and len(f)==len(d)==65*49*4 and int(frame)==fnv(f) and int(depth)==fnv(d) and int(g)==fnv(glb) and int(n)==len(glb),'exact actual complete raw facade '+label)
    req(int(c)==sum(any(px[:3]) for px in struct.iter_unpack('4B',f))>100 and all(math.isfinite(x[0]) for x in struct.iter_unpack('<f',d)),'nonvacuous complete actual frame '+label)
    glb_tex(glb,rgba)
    return {'marker':line,'covered':int(c),'files':{k:meta(raw[label+'.'+k]) for k in ('texture.rgba','frame.rgba','frame.depth','glb')}}
def official(data,err,ex,o,ob):
    req(ex==b'0\n' and not err,'actual official Node reference success');d=parse(data)
    req(set(d)=={'scope','revision','oracleSha256','rows'} and d['scope']=='genuine r188 DXT5 single-level dimensions and compressed blocks only' and d['revision']=='188' and d['oracleSha256']==sha(ob),'actual upstream scope')
    expected=[]
    for n in NAMES:
        s=o['samples'][n];expected.append(dict(name=n,width=s['width'],height=s['height'],format=33779,isCubemap=False,mipCount=1,wireSha256=s['wireSha256'],blocksHex=s['blocksHex']))
    req(d['rows']==expected,'actual five official raw block rows exact')
    return dict(classification='official_reference_exact',oracleSha256=sha(ob),raw=meta(data),rows=expected)
def native(kind,stdout,stderr,ex,raw,o,ob,wire,rgba,prior):
    old=kind=='old';s=stdout.decode();e=stderr.decode();req(ex==(b'101\n' if old else b'0\n'),'actual native expected exit')
    req(re.findall(r'(?m)^running (\d+) tests?$',s)==['4'],'exact harness count')
    names=re.findall(r'(?m)^test (\S+) \.\.\. (ok|FAILED)$',s)
    expected=sorted([(n,'ok') for n in HEALTHY]+[(n,'FAILED' if old else 'ok') for n in DESIRED])
    req(sorted(names)==expected,'exact native named healthy/target outcome')
    result=r'FAILED\. 2 passed; 2 failed' if old else r'ok\. 4 passed; 0 failed'
    req(len(re.findall(r'(?m)^test result: '+result+r'; 0 ignored; 0 measured; 0 filtered out;',s))==1,'exact actual native terminal')
    errors=re.findall(r'(?m)^error(?:\[|:).*$',e)
    req((len(errors)==1 and errors[0]=="error: test failed, to rerun pass `-p tria --test r79_dds_bc3`") if old else not errors,'no unrelated native setup/build errors')
    if old:
        req('R79 valid ordinary DDS DXT5 must decode' in s and 'R79 ordinary DDS DXT5 material sidecar must decode' in s,'exact intended old assertion witnesses')
    lines=re.findall(r'(?m)^R79_DDS_[^\n]+$',s);req(len(lines)==5+1+len(DENIALS)+len(CAPS)+5+1+1,'complete marker inventory')
    def one(prefix):
        hits=[v for v in lines if v.startswith(prefix)];req(len(hits)==1,'one actual marker '+prefix);return hits[0]
    prior_rows=[];target_rows=[];deny_rows=[];old_errors=[];expected_raw=set()
    for n in NAMES:
        x=o['samples'][n];w,h=x['width'],x['height'];b=wire[n];p=rgba[n];t=format_tga(w,h,p)
        prior_mark=f'R79_DDS_PRIOR case={n} width={w} height={h} wire={fnv(t)} rgba={p.hex()} exact=true'
        req(one('R79_DDS_PRIOR case='+n+' ')==prior_mark and raw['prior-'+n+'.tga']==t and raw['prior-'+n+'.rgba']==p,'exact healthy actual uncompressed wire '+n)
        prior_rows.append(prior_mark);expected_raw.update(('prior-'+n+'.tga','prior-'+n+'.rgba'))
        target=one('R79_DDS_TARGET case='+n+' ');target_rows.append(target)
        base=f'R79_DDS_TARGET case={n} selected={str(not old).lower()} width={w} height={h} wire={fnv(b)}'
        if old:
            m=re.fullmatch(re.escape(base)+r' kind=(\w+) error_hex=([0-9a-f]+)',target);req(m is not None,'actual intended valid DDS old gap '+n);old_errors.append(old_error(*m.groups()))
        else:
            req(target==base+f' rgba={p.hex()} owned=true' and raw['target-'+n+'.rgba']==p,'actual target complete decoded owned RGBA '+n);expected_raw.add('target-'+n+'.rgba')
    req(one('R79_DDS_TARGET_TERMINAL ')==f'R79_DDS_TARGET_TERMINAL missing={5 if old else 0} total=5','exact aggregate target classification')
    cases=expected_denials(wire)
    for n,b in list(cases.items())+[(n,wire['crop']) for n in CAPS]:
        line=one('R79_DDS_DENY case='+n+' ');m=re.fullmatch(r'R79_DDS_DENY case='+n+r' kind=(\w+) wire=(\d+) rejected=true',line)
        req(m is not None and m[1] in KINDS and int(m[2])==fnv(b),'exact rejected source '+n)
        if n=='encoded-cap' or (not old and n in CAPS):req(m[1]=='limit','explicit native byte/dim/pixel cap '+n)
        if n in cases:
            raw_name='deny-'+n+'.dds';req(raw[raw_name]==b,'exact actual negative wire '+n);expected_raw.add(raw_name)
        deny_rows.append(line)
    p=facade(one('R79_DDS_FACADE case=prior '),'prior',raw,rgba['rows']);expected_raw.update('prior.'+k for k in p['files'])
    target=one('R79_DDS_FACADE case=target ')
    if old:
        m=re.fullmatch(r'R79_DDS_FACADE case=target selected=false kind=(\w+) error_hex=([0-9a-f]+) resource_exact=true',target)
        req(m is not None,'actual old MTL sidecar decoder gap');old_errors.append(old_error(*m.groups()))
        req(len(set(old_errors))==1,'one exact old decoder absence across valid cases and MTL')
        t={'marker':target,'error':old_errors[-1]}
    else:
        t=facade(target,'target',raw,rgba['rows']);expected_raw.update('target.'+k for k in t['files'])
        req(t['files']==p['files'] and t['covered']==p['covered'],'exact current target/ordinary TGA full facade')
        req(prior and prior['classification']=='confirmed_gap' and prior['priorRows']==prior_rows and prior['priorFacade']==p,'exact admitted old healthy markers/full facade retention')
        req(prior['rawInventory']=={n:meta(raw[n]) for n in raw if not n.startswith('target')},'all retained actual healthy/negative raw bytes unchanged from old')
    req(set(raw)==expected_raw,'exact actual raw path closure')
    return dict(classification='confirmed_gap' if old else 'no_gap_observed',actualPassed=2 if old else 4,actualFailed=2 if old else 0,validDdsCases=5,malformedAndCaps=len(DENIALS)+len(CAPS),oldError=old_errors[0] if old else None,priorRows=prior_rows,targetRows=target_rows,denialRows=deny_rows,priorFacade=p,targetFacade=t,rawInventory={n:meta(b) for n,b in sorted(raw.items())},markerSha256=sha('\n'.join(sorted(lines)).encode()),oracleSha256=sha(ob),stdout=meta(stdout),stderr=meta(stderr),exit=meta(ex))
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--kind',choices=['old','corrected','official'],required=True)
    for k in ('stdout','stderr','exit','oracle','fixture-dir','out'):p.add_argument('--'+k,type=Path,required=True)
    for k in ('raw','prior'):p.add_argument('--'+k,type=Path)
    a=p.parse_args();ob=a.oracle.read_bytes();o=parse(ob);wire,rgba=check_fixtures(a.fixture_dir,o);args=[x.read_bytes() for x in (a.stdout,a.stderr,a.exit)]
    if a.kind=='official':d=official(*args,o,ob)
    else:
        req(a.raw and a.raw.is_dir(),'actual raw archive');req(all(x.is_file() and not x.is_symlink() for x in a.raw.iterdir()),'only regular actual raw members')
        raw={x.name:x.read_bytes() for x in a.raw.iterdir()};prior=parse(a.prior.read_bytes()) if a.prior else None
        d=native(a.kind,*args,raw,o,ob,wire,rgba,prior)
    a.out.write_text(json.dumps(d,indent=2,sort_keys=True)+'\n')
if __name__=='__main__':main()
