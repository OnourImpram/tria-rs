#!/usr/bin/env python3
"""Independent R84 old/corrected camera matrix bridge evidence; no runtime substitution."""
import argparse, hashlib, json, math, re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
MARK='# R84_VIEW_MATRIX '
SENTINEL='R84_VIEW_MATRIX_REQUIRED'
STATUS={'red':'confirmed_guarded_red','green':'no_gap_observed'}
TITLES=tuple((entry,title,case,healthy) for entry in ('CPU','GPU-capable CPU') for title,case,healthy in (
 ('retained camera projection rays resize and complete pixels','control',True),
 ('perspective full and cropped matrices exact owned packet','perspective',False),
 ('asymmetric orthographic crop preserves authored pose and depth','ortho',False),
 ('malformed region packet and disposed owner denials','denials',False)))
NAMES=('r84_view_matrix_native_existing_camera_controls','r84_view_matrix_native_perspective_packet','r84_view_matrix_native_asymmetric_orthographic_packet','r84_view_matrix_native_atomic_denials')
CONTROL='R84_VIEW_MATRIX_NATIVE controls=5 full_crop_exact=true near_far=true rolled=true resize=true complete_rgba=true json_exact=true representation_denial=true no_render_query=true'
DESIRED=(
 'R84_VIEW_MATRIX_NATIVE perspective=3 full_crop_packet48=true represented_exact=true near_far=true rolled=true resize=true owned=true complete_rgba=true no_render_query=true',
 'R84_VIEW_MATRIX_NATIVE ortho=2 asymmetric=true crop=true represented_exact=true depth_rows_exact=true resize_projection_fixed=true complete_rgba=true no_render_query=true',
 'R84_VIEW_MATRIX_NATIVE native_denials=11 zero_viewports=2 legal_edge_regions=2 representation_denial=true atomic=true complete_rgba=true')
TS_EXPECTED=((5,36),(6,38))
CORE_SHA='d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7'
SCOPE='Official Three.js r188 camera clone plus setViewOffset, WebGPU depth; independent matrix and edge math, no renderer comparison'
OFFICIAL_SOURCE="import { readFileSync } from \"node:fs\";\nimport { createHash } from \"node:crypto\";\nimport { pathToFileURL } from \"node:url\";\nimport assert from \"node:assert/strict\";\nconst file=process.argv[2],coreSha256=createHash(\"sha256\").update(readFileSync(file)).digest(\"hex\");\nassert.equal(coreSha256,\"d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7\");\nconst { REVISION, PerspectiveCamera, OrthographicCamera, Matrix4, Vector3, WebGPUCoordinateSystem }=await import(pathToFileURL(file).href);\nassert.equal(REVISION,\"188\");\nconst rows=[];\nfunction matrices(c){\n  return {view:[...c.matrixWorldInverse.elements],projection:[...c.projectionMatrix.elements],viewProjection:[...new Matrix4().multiplyMatrices(c.projectionMatrix,c.matrixWorldInverse).elements]};\n}\nfunction check(a,b){assert.equal(a.length,b.length);a.forEach((x,i)=>assert.ok(Number.isFinite(x)&&Math.abs(x-b[i])<1e-9,JSON.stringify([i,x,b[i]])));}\nfor(const [width,rolled,ortho] of [[96,false,false],[144,false,false],[96,true,false],[96,true,true],[144,true,true]]){\n  const height=72,c=ortho?new OrthographicCamera(-1,3,2.5,-.5,1,17):new PerspectiveCamera(90,width/height,1,17);\n  c.coordinateSystem=WebGPUCoordinateSystem;assert.equal(c.reversedDepth,false);\n  c.up.set(...(rolled?[1,0,0]:[0,1,0]));c.position.set(0,0,8);c.lookAt(0,0,0);c.updateProjectionMatrix();c.updateMatrixWorld(true);\n  const full=matrices(c),copy=c.clone();copy.setViewOffset(width,height,width/4,0,width/2,height/2);copy.updateMatrixWorld(true);\n  const crop=matrices(copy);assert.deepEqual(matrices(c),full);assert.equal(c.view,null);\n  const expectedView=rolled?[0,1,0,0,-1,0,0,0,0,0,1,0,0,0,-8,1]:[1,0,0,0,0,1,0,0,0,0,1,0,0,0,-8,1],sx=height/width;\n  check(full.view,expectedView);check(crop.view,expectedView);\n  const fp=ortho?[.5,0,0,0,0,2/3,0,0,0,0,-1/16,0,-.5,-2/3,-1/16,1]:[sx,0,0,0,0,1,0,0,0,0,-17/16,-1,0,0,-17/16,0];\n  const cp=ortho?[1,0,0,0,0,4/3,0,0,0,0,-1/16,0,-1,-7/3,-1/16,1]:[2*sx,0,0,0,0,2,0,0,0,1,-17/16,-1,0,0,-17/16,0];\n  check(full.projection,fp);check(crop.projection,cp);\n  const points=[],world=(x,y,z)=>rolled?[y,-x,z]:[x,y,z];\n  for(const z of [7,-9]){\n    const depth=z===7?0:1,d=8-z;\n    for(const [x,y,nx,ny] of ortho?[[0,1,-1,-1],[2,2.5,1,1]]:[[-d*width/height/2,0,-1,-1],[d*width/height/2,d,1,1]]){\n      const w=world(x,y,z),a=new Vector3(...w).project(c).toArray(),b=new Vector3(...w).project(copy).toArray();\n      check(a,[nx/2,(ny+1)/2,depth]);check(b,[nx,ny,depth]);points.push({world:w,full:a,crop:b});\n    }\n  }\n  rows.push({width,height,rolled,ortho,full,crop,points,originalUnchanged:true});\n}\nconsole.log(JSON.stringify({scope:\"Official Three.js r188 camera clone plus setViewOffset, WebGPU depth; independent matrix and edge math, no renderer comparison\",revision:REVISION,coreSha256,rows}));\n"
def need(v,m):
    if not v:raise ValueError(m)
def uniq(xs):
    d={}
    for k,v in xs:
        need(k not in d,'duplicate JSON '+k);d[k]=v
    return d
L=lambda b:json.loads(b,object_pairs_hook=uniq)
def M(b):return dict(bytes=len(b),sha256=H(b))
def literal(w):
    b=bytearray(bytes([0,0,0,255])*(w*72));i=4*(36*w+w//2)
    b[i:i+4]=bytes((255,0,0,255));return bytes(b)
def cases(mode):
    need(mode in STATUS,'mode')
    gold=dict(initial=M(literal(96)),wide=M(literal(144)),rows=5)
    result=[]
    for entry,_,case,healthy in TITLES:
        c=dict(entry=entry,case=case,gold=gold)
        if mode=='red' and not healthy:c.update(case=case+'-absent',types=['undefined']*2,unchanged=True,errorClass='TypeError')
        elif case=='control':c.update(legacyRows=5,existingRays=True,existingInverse=True,rawPicks=True,completeRgba=True,glbJsonExact=True,noRenderQuery=True)
        elif case=='perspective':c.update(rows=3,fullCropExact=True,rawPacketFloats=48,threeOwnedArrays=True,nearFar=True,rolled=True,resize=True,completeRgba=True,noRenderQuery=True)
        elif case=='ortho':c.update(rows=2,asymmetric=True,crop=True,depthRowsExact=True,fullResizeExact=True,threeOwnedArrays=True,completeRgba=True,noRenderQuery=True)
        elif case=='denials':c.update(invalidJs=53,invalidJsRawCalls=0,coercions=0,readEachOnce=True,invalidBounds=7,legalEdgeRegions=2,malformedPackets=10,foreignOffsetOwned=True,signedZero=True,metadataReads=0,disposedRawCalls=0,reentrantLaterReads=0,representationDenial=True,atomic=True,completeRgba=True)
        else:raise ValueError('unknown case')
        result.append(c)
    return result
def node(raw,rc,mode,prior=None):
    s=raw.decode();ls=s.splitlines();passed=2 if mode=='red' else 8
    need(rc==(1 if mode=='red' else 0) and ls[0]=='TAP version 13' and ls.count('1..8')==1,'actual exact TAP8 and exit')
    for k,n in (('tests',8),('suites',0),('pass',passed),('fail',8-passed),('cancelled',0),('skipped',0),('todo',0)):
        need(re.findall(r'^# '+k+r' (\d+)$',s,re.M)==[str(n)],'exact TAP '+k)
    want=[('ok' if mode=='green' or good else 'not ok',str(i+1),entry+': R84 '+title) for i,(entry,title,_,good) in enumerate(TITLES)]
    need(re.findall(r'^(ok|not ok) (\d+) - (.+)$',s,re.M)==want,'all eight ordered named results')
    blocks=re.findall(r'^not ok [^\n]+\n(.*?^  \.\.\.$)',s,re.M|re.S)
    need(len(blocks)==8-passed,'exact sentinel failures')
    for block in blocks:
        ll=block.splitlines()
        need(ll.count("  failureType: 'testCodeFailure'")==ll.count("  code: 'ERR_ASSERTION'")==ll.count("  name: 'AssertionError'")==1,'actual deliberate assertion class')
        need([x for x in ll if x.startswith('  error:')]==["  error: '"+SENTINEL+"'"],'only missing camera API reason')
    actual=[L(x[len(MARK):]) for x in ls if x.startswith(MARK)]
    need(actual==cases(mode),'complete literal marker rows and independent frame hash')
    controls=[v for v,(_,_,_,good) in zip(actual,TITLES,strict=True) if good]
    if mode=='green':
        need(prior and prior['classification']==STATUS['red'] and prior['tests']==8 and prior['positive']==2 and prior['guardedRed']==6 and prior['controls']==controls and prior['witnesses']==cases('red'),'retain exact admitted old controls')
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=passed,guardedRed=8-passed,controls=controls,witnesses=actual,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    if mode=='green':need(rc==0 and raw==b'','actual strict success');d=[]
    else:
        need(rc==2,'actual pinned TSC failure')
        pat=re.compile(r"(?:.*[/\\])?r84-camera-view-matrices\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'getViewMatrices' does not exist on type 'Camera'\.")
        ms=[pat.fullmatch(x) for x in raw.decode().splitlines()]
        need(len(ms)==2 and all(ms),'exact only two missing methods')
        d=[]
        for m,(line,col) in zip(ms,TS_EXPECTED,strict=True):
            need((int(m[1]),int(m[2]))==(line,col),'exact span')
            d.append(dict(line=line,column=col,code='TS2339',method='getViewMatrices'))
    return dict(classification=STATUS[mode],rc=rc,diagnostics=d,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc):
    need(rc==101,'actual old missing raw method compile')
    rows=[L(x) for x in raw.splitlines()]
    need(rows and rows[-1]==dict(reason='build-finished',success=False),'actual Cargo failure')
    errors=[x['message'] for x in rows if x.get('reason')=='compiler-message' and x['message']['level']=='error']
    coded=[x for x in errors if x.get('code') is not None];extra=[x for x in errors if x.get('code') is None]
    need(len(coded)==1 and coded[0]['code']['code']=='E0599' and (not extra or len(extra)==1 and extra[0]['message']=='aborting due to 1 previous error'),'only exact missing native method')
    m=coded[0];spans=[s for s in m['spans'] if s['is_primary']]
    need('no method named `camera_view_matrices`' in m['message'] and 'TriaEngine' in m['message'] and len(spans)==1 and spans[0]['file_name'].replace('\\','/').endswith('src/controls/r84_view_matrix_tests.rs') and spans[0]['line_start']==spans[0]['line_end']==5 and spans[0]['column_start']==61 and spans[0]['column_end']==81,'exact frozen native method and span')
    need('could not compile `tria-wasm`' in err.decode() and 'due to 1 previous error' in err.decode() and not re.search(r'^error(?!: could not compile)',err.decode(),re.M),'no unrelated Cargo error')
    return dict(classification=STATUS['red'],rc=rc,diagnostics=[dict(code='E0599',file=spans[0]['file_name'],line=5,column=61,method='camera_view_matrices',message=m['message'])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def native_host(raw,err,rc,mode):
    need(rc==0,'actual old healthy or corrected native')
    s=raw.decode();names=NAMES[:1] if mode=='red' else NAMES
    need(re.findall(r'^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;',s,re.M)==[str(len(names))],'exact native outcome')
    for n in names:need(len(re.findall(r'^test [^\n]*::'+n+r' \.\.\. ok$',s,re.M))==1,'exact named native '+n)
    marks=sorted(re.findall(r'^R84_VIEW_MATRIX_NATIVE[^\n]+$',s,re.M))
    need(marks==sorted([CONTROL]+([] if mode=='red' else list(DESIRED))) and not re.search(r'^error',err.decode(),re.M),'exact native marker inventory')
    return dict(classification='old_healthy_control' if mode=='red' else STATUS['green'],rc=rc,passed=len(names),namedTests=list(names),markers=marks,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def close(a,b):
    need(isinstance(a,list) and len(a)==len(b) and all(type(x) in (float,int) and math.isfinite(x) and abs(x-y)<1e-9 for x,y in zip(a,b,strict=True)),'actual independent official matrix/corner')
def expected(w,rolled,ortho,crop):
    view=[0,1,0,0,-1,0,0,0,0,0,1,0,0,0,-8,1] if rolled else [1,0,0,0,0,1,0,0,0,0,1,0,0,0,-8,1]
    sx=72/w
    if ortho:p=[1,0,0,0,0,4/3,0,0,0,0,-1/16,0,-1,-7/3,-1/16,1] if crop else [.5,0,0,0,0,2/3,0,0,0,0,-1/16,0,-.5,-2/3,-1/16,1]
    else:p=[2*sx,0,0,0,0,2,0,0,0,1,-17/16,-1,0,0,-17/16,0] if crop else [sx,0,0,0,0,1,0,0,0,0,-17/16,-1,0,0,-17/16,0]
    return dict(view=view,projection=p,viewProjection=[sum(p[4*k+i%4]*view[4*(i//4)+k] for k in range(4)) for i in range(16)])
def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1,'actual official single JSON result')
    d=L(raw);need(set(d)=={'scope','revision','coreSha256','rows'} and d['scope']==SCOPE and d['revision']=='188' and d['coreSha256']==CORE_SHA,'exact genuine official reference pin')
    need(len(d['rows'])==5,'full official matrix rows')
    for row,(w,rolled,ortho) in zip(d['rows'],((96,False,False),(144,False,False),(96,True,False),(96,True,True),(144,True,True)),strict=True):
        need(set(row)=={'width','height','rolled','ortho','full','crop','points','originalUnchanged'} and row['width']==w and row['height']==72 and row['rolled'] is rolled and row['ortho'] is ortho and row['originalUnchanged'] is True,'exact official row identity')
        for name,c in (('full',False),('crop',True)):
            exp=expected(w,rolled,ortho,c);need(set(row[name])==set(exp),'complete matrix packet')
            for k,v in exp.items():close(row[name][k],v)
        wanted=[]
        for z,depth in ((7,0),(-9,1)):
            dist=8-z
            for x,y,nx,ny in ((0,1,-1,-1),(2,2.5,1,1)) if ortho else ((-dist*w/72/2,0,-1,-1),(dist*w/72/2,dist,1,1)):
                wanted.append(dict(world=[y,-x,z] if rolled else [x,y,z],full=[nx/2,(ny+1)/2,depth],crop=[nx,ny,depth]))
        need(len(row['points'])==4,'all crop edge and depth rows')
        for actual,want in zip(row['points'],wanted,strict=True):
            need(set(actual)==set(want),'exact point keys')
            for name,v in want.items():close(actual[name],v)
    return dict(classification='official_camera_view_matrix_reference',rc=rc,rawBytes=len(raw),rawSha256=H(raw),witness=d)
def self_test():
    def tap(mode):
        lines=['TAP version 13']
        for i,((entry,title,_,healthy),w) in enumerate(zip(TITLES,cases(mode),strict=True)):
            lines += [MARK+json.dumps(w,separators=(',',':')),('ok' if mode=='green' or healthy else 'not ok')+f' {i+1} - {entry}: R84 {title}']
            if mode=='red' and not healthy:lines += ['  ---',"  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  ..."]
        n=2 if mode=='red' else 8;lines += ['1..8','# tests 8','# suites 0',f'# pass {n}',f'# fail {8-n}','# cancelled 0','# skipped 0','# todo 0','# duration_ms 1']
        return ('\n'.join(lines)+'\n').encode()
    red=tap('red');green=tap('green');prior=node(red,1,'red');node(green,0,'green',prior)
    raw=''.join(f"r84-camera-view-matrices.types.ts({a},{b}): error TS2339: Property 'getViewMatrices' does not exist on type 'Camera'.\n" for a,b in TS_EXPECTED).encode()
    types(raw,2,'red');types(b'',0,'green')
    for f in (lambda:node(red.replace(SENTINEL.encode(),b'OTHER',1),1,'red'),lambda:node(green.replace(H(literal(96)).encode(),b'0'*64,1),0,'green',prior),lambda:types(raw.replace(b'(5,36)',b'(5,35)',1),2,'red'),lambda:types(raw.replace(b'TS2339',b'TS2551',1),2,'red')):
        try:f()
        except ValueError:pass
        else:raise ValueError('guard accepted mutation')
    # Analytic oracle shape is not a replacement for the actual r188 output.
    need(len(expected(96,True,True,True)['viewProjection'])==16,'complete independent projection model')
    print('R84 pure guard: exact source/installed marker shape, native/TS span and independent camera oracle; mutation denials pass')
def main():
    p=argparse.ArgumentParser();p.add_argument('--self-test',action='store_true');p.add_argument('--write-official',type=Path)
    p.add_argument('--kind',choices=('node','types','native-compile','native-host','official'));p.add_argument('--mode',choices=('red','green'),default='red')
    p.add_argument('--stdout',type=Path);p.add_argument('--stderr',type=Path);p.add_argument('--exit',type=Path);p.add_argument('--prior',type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    if a.write_official is not None:
        need(not a.write_official.exists(),'never overwrite actual reference source');a.write_official.write_text(OFFICIAL_SOURCE);return
    need(a.kind and a.stdout and a.exit,'actual raw files and exit required')
    raw=a.stdout.read_bytes();err=a.stderr.read_bytes() if a.stderr else b'';rc=int(a.exit.read_text());prior=L(a.prior.read_bytes()) if a.prior else None
    if a.kind=='node':need(not err,'actual Node stderr empty');out=node(raw,rc,a.mode,prior)
    elif a.kind=='types':need(not err,'actual TypeScript stderr empty');out=types(raw,rc,a.mode)
    elif a.kind=='native-compile':out=native_compile(raw,err,rc)
    elif a.kind=='native-host':out=native_host(raw,err,rc,a.mode)
    else:need(not err,'actual official stderr empty');out=official(raw,rc)
    print(json.dumps(out,sort_keys=True,indent=2))
if __name__=='__main__':main()
