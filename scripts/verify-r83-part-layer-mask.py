#!/usr/bin/env python3
"""R83 per-attachment layer-mask old/corrected raw evidence; independent full raster oracle."""
import argparse, hashlib, json, re, sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
MARK='# R83_PART_LAYER '
SENTINEL='R83_PART_LAYER_REQUIRED'
STATUS={'red':'confirmed_guarded_red','green':'no_gap_observed'}
ALL=0xffffffff
HIGH=0x80000000
ACT=[ALL,1,HIGH,2,0,0x80000003]
SINGLE=[9,1,0,8,0,9]
INDEXED=[9,0,1,8,0,9]
MULTI=[15,3,0,12,0,15]
SELECTED=[15,1,2,12,0,15]
W,HGT=96,72
CENTERS=((24,54),(72,54),(24,18),(72,18))
TITLES=tuple((entry,title,case,healthy) for entry in ('CPU','GPU-capable CPU') for title,case,healthy in (
 ('existing singleton whole-mask and exact pixels','single-control',True),
 ('indexed single mask exact high zero and no-op','single-indexed',False),
 ('strict primitive stale part and disposed denials','denials',False)))+(
 ('GPU-capable CPU','multipart existing whole-mask and shared resource reference','multi-control',True),
 ('GPU-capable CPU','multipart selected layer without splitting authored node','multi-indexed',False))
NATIVE_NAMES=('r83_part_layer_native_existing_controls','r83_part_layer_native_indexed_mask','r83_part_layer_native_deformation_metadata','r83_part_layer_native_atomic_denials')
CONTROL='R83_PART_LAYER_NATIVE controls=11 membership=15,1,2,12,0,15 full_rgba=true analytic=true picks=true glb_parts=true whole_all_parts=true hidden_parent=true shared_resources=true json_omitted=true'
DESIRED=(
 'R83_PART_LAYER_NATIVE indexed=9 membership=15,1,2,12,0,15 zero=13 full_rgba=true analytic=true picks=true glb_parts=true exact_other_fields=true shared_arc=true same_noop=true hidden_parent=true json_omitted=true no_render=true',
 'R83_PART_LAYER_NATIVE deformation=4 hidden=true exact_skin_palette=true exact_morph_weights=true exact_mesh_arcs=true ids_exact=true no_render=true',
 'R83_PART_LAYER_NATIVE denials=8 atomic=true same_noop_stale_sibling_denied=true resource_counts_exact=true json_exact=true full_rgba_unchanged=true')
TS_EXPECTED=((4,38),(5,42))
CORE_SHA='d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7'
SCOPE='Official r188 Layers and traverseVisible, separate Mesh children; no renderer or per-group layer claim'
OFFICIAL_SOURCE="""import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {pathToFileURL} from 'node:url';
import assert from 'node:assert/strict';
const file=process.argv[2], coreSha256=createHash('sha256').update(readFileSync(file)).digest('hex');
assert.equal(coreSha256,'d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7');
const {REVISION,Group,Mesh,PerspectiveCamera}=await import(pathToFileURL(file).href);
assert.equal(REVISION,'188');
const root=new Group(),camera=new PerspectiveCamera(),meshes=Array.from({length:4},()=>new Mesh());
meshes.forEach((m,i)=>{m.layers.set([0,31,1,1][i]);root.add(m);});
root.layers.disableAll(); // renderer traversal is not pruned by parent's layer membership
assert.deepEqual(meshes.map(m=>m.layers.mask>>>0),[1,0x80000000,2,2]);
const active=[0xffffffff,1,0x80000000,2,0,0x80000003],read=()=>{
 let bits=0;root.traverseVisible(n=>{const i=meshes.indexOf(n);if(i>=0&&n.layers.test(camera.layers))bits|=1<<i;});return bits;
};
const rows=active.map(v=>{camera.layers.mask=v>>>0;return {active:v,bits:read()};});
camera.layers.enableAll();root.visible=false;const hidden=read();root.visible=true;const restored=read();
meshes[1].layers.disableAll();const onePartEquivalent=read();meshes[1].layers.set(31);
assert.deepEqual(rows.map(r=>r.bits),[15,1,2,12,0,15]);assert.deepEqual([hidden,restored,onePartEquivalent,read()],[0,15,13,15]);
console.log(JSON.stringify({scope:'Official r188 Layers and traverseVisible, separate Mesh children; no renderer or per-group layer claim',revision:REVISION,coreSha256,rows,hidden,restored,onePartEquivalent,after:read(),unsignedHigh:meshes[1].layers.mask>>>0,authoredMeshChildren:meshes.length}));
"""

def need(v,m):
    if not v:raise ValueError(m)
def uniq(xs):
    d={}
    for k,v in xs:
        need(k not in d,'duplicate JSON '+k);d[k]=v
    return d
def L(b):return json.loads(b,object_pairs_hook=uniq)

# Independent integer geometry: four non-intersecting triangles. Each corner
# projects onto integer pixels. Pixel centers never cross any edge.
def literal(bits):
    b=bytearray(bytes([0,0,0,255])*(W*HGT))
    for i,(cx,cy) in enumerate(CENTERS):
        if not bits&(1<<i):continue
        c=bytes([255,0,0,255] if i%2==0 else [0,255,0,255])
        n=0
        for y in range(cy-6,cy+6):
            for x in range(cx-6,cx+6):
                if 2*abs(2*x+1-2*cx)<2*y+1-2*cy+12:
                    at=(y*W+x)*4;b[at:at+4]=c;n+=1
        need(n==72,'exact independent integer triangle area')
    return b
def row(active,bits):
    return dict(active=active,bits=bits,sha256=H(literal(bits)))
def rows(bits):
    return [row(v,bit) for v,bit in zip(ACT,bits,strict=True)]
def cases(mode):
    need(mode in STATUS,'mode')
    result=[]
    for entry,_,case,healthy in TITLES:
        c=dict(entry=entry,case=case,gold=dict(bytes=W*HGT*4,rows=rows(MULTI if case.startswith('multi-') else SINGLE)))
        if mode=='red' and not healthy:
            c.update(case=case+'-absent',types=['undefined']*2,unchanged=True,errorClass='TypeError')
        elif case=='single-control':
            c.update(wholeMask=True,ownedMasks=True,completeRgba=True,analytic=True,picks=True,glbParts=True)
        elif case=='multi-control':
            c.update(wholeBothParts=True,ownedMasks=True,sharedResourceIds=True,completeRgba=True,analytic=True,picks=True,glbParts=True)
        elif case=='single-indexed':
            c.update(rows=rows(INDEXED),zero=row(ALL,8),wholeOtherPart=True,ownedAndSameNoop=True,completeRgba=True,analytic=True,picks=True,glbParts=True,jsonOmitted=True,hiddenAncestor=True,noRender=True)
        elif case=='multi-indexed':
            c.update(rows=rows(SELECTED),zero=row(ALL,13),stablePartAndSibling=True,sharedResourceIds=True,sameNoop=True,completeRgba=True,analytic=True,picks=True,glbParts=True,jsonOmitted=True,hiddenAncestor=True,noRender=True)
        elif case=='denials':
            c.update(invalidJs=30,coercions=0,invalidJsRawCalls=0,invalidNative=5,disposedRawCalls=0,atomic=True,completeRgba=True)
        else:raise ValueError('unexpected case')
        result.append(c)
    return result
def node(raw,rc,mode,prior=None):
    s=raw.decode();ls=s.splitlines();passed=3 if mode=='red' else 8
    need(rc==(1 if mode=='red' else 0) and ls[0]=='TAP version 13' and ls.count('1..8')==1,'exact actual TAP8 and exit')
    for k,n in (('tests',8),('suites',0),('pass',passed),('fail',8-passed),('cancelled',0),('skipped',0),('todo',0)):
        need(re.findall(r'^# '+k+r' (\d+)$',s,re.M)==[str(n)],'exact TAP '+k)
    want=[('ok' if mode=='green' or good else 'not ok',str(i+1),entry+': R83 '+title) for i,(entry,title,_,good) in enumerate(TITLES)]
    need(re.findall(r'^(ok|not ok) (\d+) - (.+)$',s,re.M)==want,'all ordered eight named results')
    blocks=re.findall(r'^not ok [^\n]+\n(.*?^  \.\.\.$)',s,re.M|re.S);need(len(blocks)==8-passed,'exact sentinel failures')
    for block in blocks:
        ll=block.splitlines()
        need(ll.count("  failureType: 'testCodeFailure'")==ll.count("  code: 'ERR_ASSERTION'")==ll.count("  name: 'AssertionError'")==1,'actual exact assertion class')
        need([x for x in ll if x.startswith('  error:')]==["  error: '"+SENTINEL+"'"],'only deliberate missing API sentinel')
    actual=[L(x[len(MARK):]) for x in ls if x.startswith(MARK)]
    need(actual==cases(mode),'complete literal raw rows and independently predicted full RGBA gold')
    controls=[v for v,(_,_,_,good) in zip(actual,TITLES,strict=True) if good]
    if mode=='green':
        need(prior and prior['classification']==STATUS['red'] and prior['tests']==8 and prior['positive']==3 and prior['guardedRed']==5 and prior['controls']==controls and prior['witnesses']==cases('red'),'retain admitted exact old three controls')
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=passed,guardedRed=8-passed,controls=controls,witnesses=actual,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    if mode=='green':
        need(rc==0 and raw==b'','actual strict success');d=[]
    else:
        need(rc==2,'actual pinned TSC failure')
        pat=re.compile(r"(?:.*[/\\])?r83-part-layer-mask\.types\.ts\((\d+),(\d+)\): error (TS2339|TS2551): Property 'setDrawLayerMaskAt' does not exist on type 'Scene'\.(?: Did you mean 'setDrawLayerMask'\?)?")
        ms=[pat.fullmatch(x) for x in raw.decode().splitlines()]
        need(len(ms)==2 and all(ms),'exact two intended missing API errors')
        d=[]
        for m,(line,col) in zip(ms,TS_EXPECTED,strict=True):
            need((int(m[1]),int(m[2]))==(line,col) and (m[3]=='TS2551')==("Did you mean 'setDrawLayerMask'?" in m[0]),'exact span/code/suggestion')
            d.append(dict(line=line,column=col,code=m[3],method='setDrawLayerMaskAt',**({'suggestion':'setDrawLayerMask'} if m[3]=='TS2551' else {})))
        need(d[0]['code']==d[1]['code'],'both exact entry diagnostic codes')
    return dict(classification=STATUS[mode],rc=rc,diagnostics=d,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc):
    need(rc==101,'actual old missing raw method compile')
    rows=[L(x) for x in raw.splitlines()]
    need(rows and rows[-1]==dict(reason='build-finished',success=False),'actual Cargo failure')
    errors=[x['message'] for x in rows if x.get('reason')=='compiler-message' and x['message']['level']=='error']
    coded=[x for x in errors if x.get('code') is not None];extra=[x for x in errors if x.get('code') is None]
    need(len(coded)==1 and coded[0]['code']['code']=='E0599' and (not extra or len(extra)==1 and extra[0]['message']=='aborting due to 1 previous error'),'only exact missing native method')
    m=coded[0];spans=[s for s in m['spans'] if s['is_primary']]
    need('no method named \x60set_node_draw_layer_mask_at\x60' in m['message'] and 'TriaEngine' in m['message'] and len(spans)==1 and spans[0]['file_name'].replace('\\','/').endswith('src/graph/r83_part_layer_tests.rs') and spans[0]['line_start']==spans[0]['line_end']==5,'exact frozen native method and span')
    need('could not compile \x60tria-wasm\x60' in err.decode() and 'due to 1 previous error' in err.decode() and not re.search(r'^error(?!: could not compile)',err.decode(),re.M),'no unrelated Cargo error')
    return dict(classification=STATUS['red'],rc=rc,diagnostics=[dict(code='E0599',file=spans[0]['file_name'],line=5,method='set_node_draw_layer_mask_at',message=m['message'])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def native_host(raw,err,rc,mode):
    need(rc==0,'native actual green or old healthy')
    s=raw.decode();names=NATIVE_NAMES[:1] if mode=='red' else NATIVE_NAMES
    need(re.findall(r'^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;',s,re.M)==[str(len(names))],'exact native named outcome')
    for n in names:need(len(re.findall(r'^test [^\n]*::'+n+r' \.\.\. ok$',s,re.M))==1,'exact named native '+n)
    marks=sorted(re.findall(r'^R83_PART_LAYER_NATIVE[^\n]+$',s,re.M))
    need(marks==sorted([CONTROL]+([] if mode=='red' else list(DESIRED))) and not re.search(r'^error',err.decode(),re.M),'exact native raw markers and no other compile error')
    return dict(classification='old_healthy_control' if mode=='red' else STATUS['green'],rc=rc,passed=len(names),namedTests=list(names),markers=marks,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1,'actual official single result')
    want=dict(scope=SCOPE,revision='188',coreSha256=CORE_SHA,rows=[dict(active=v,bits=b) for v,b in zip(ACT,SELECTED,strict=True)],hidden=0,restored=15,onePartEquivalent=13,after=15,unsignedHigh=HIGH,authoredMeshChildren=4)
    need(L(raw)==want,'exact pin official separate-mesh mathematical membership reference')
    return dict(classification='official_part_layer_reference',rc=rc,rawBytes=len(raw),rawSha256=H(raw),witness=want)
def self_test():
    def tap(mode):
        lines=['TAP version 13']
        for i,((entry,title,_,healthy),w) in enumerate(zip(TITLES,cases(mode),strict=True)):
            lines+= [MARK+json.dumps(w,separators=(',',':')),('ok' if mode=='green' or healthy else 'not ok')+f' {i+1} - {entry}: R83 {title}']
            if mode=='red' and not healthy:
                lines+=["  ---","  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  operator: 'fail'","  ..."]
        n=3 if mode=='red' else 8;lines+=['1..8','# tests 8','# suites 0',f'# pass {n}',f'# fail {8-n}','# cancelled 0','# skipped 0','# todo 0','# duration_ms 1']
        return ('\n'.join(lines)+'\n').encode()
    red=tap('red');green=tap('green');before=node(red,1,'red');node(green,0,'green',before)
    for code,suffix in (('TS2339',''),('TS2551'," Did you mean 'setDrawLayerMask'?")):
        raw=''.join(f"r83-part-layer-mask.types.ts({a},{b}): error {code}: Property 'setDrawLayerMaskAt' does not exist on type 'Scene'.{suffix}\n" for a,b in TS_EXPECTED).encode()
        types(raw,2,'red')
    types(b'',0,'green')
    # Independent wrong-pixel, wrong sentinel and wrong diagnostic must deny.
    for bad in [green.replace(H(literal(9)).encode(),b'0'*64,1),red.replace(SENTINEL.encode(),b'UNRELATED',1)]:
        try:node(bad,1 if b'not ok' in bad else 0,'red' if b'not ok' in bad else 'green',before)
        except ValueError:pass
        else:raise ValueError('guard accepted mutation')
    try:types(b"r83-part-layer-mask.types.ts(4,38): error TS2551: Property 'setDrawLayerMaskAt' does not exist on type 'Scene'. Did you mean 'setScale'?\n",2,'red')
    except ValueError:pass
    else:raise ValueError('guard accepted unrelated TS diagnostic')
    print('R83 strict guard pure: full raster oracle, ordered expected old/current TAP and exact two declaration spans; mutation denials pass')
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--self-test',action='store_true')
    p.add_argument('--write-official',type=Path)
    p.add_argument('--kind',choices=('node','types','native-compile','native-host','official'))
    p.add_argument('--mode',choices=('red','green'),default='red')
    p.add_argument('--stdout',type=Path);p.add_argument('--stderr',type=Path);p.add_argument('--exit',type=Path);p.add_argument('--prior',type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    if a.write_official is not None:
        need(not a.write_official.exists(),'do not overwrite actual reference source');a.write_official.write_text(OFFICIAL_SOURCE);return
    need(a.kind and a.stdout and a.exit,'required actual raw source and exit')
    raw=a.stdout.read_bytes();err=a.stderr.read_bytes() if a.stderr else b'';rc=int(a.exit.read_text());prior=L(a.prior.read_bytes()) if a.prior else None
    if a.kind=='node':need(not err,'actual Node stderr empty');out=node(raw,rc,a.mode,prior)
    elif a.kind=='types':need(not err,'actual TypeScript stderr empty');out=types(raw,rc,a.mode)
    elif a.kind=='native-compile':out=native_compile(raw,err,rc)
    elif a.kind=='native-host':out=native_host(raw,err,rc,a.mode)
    else:need(not err,'actual official stderr empty');out=official(raw,rc)
    print(json.dumps(out,sort_keys=True,indent=2))
if __name__=='__main__':main()
