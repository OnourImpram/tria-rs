#!/usr/bin/env python3
"""Independent R85 old/corrected supplemental indexed triangle surface evidence, never run a replacement runtime."""
import argparse,hashlib,json,re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
MARK="# R85_DRAW_SURFACE "
SENTINEL="R85_DRAW_SURFACE_REQUIRED"
STATUS={"red":"confirmed_guarded_red","green":"no_gap_observed"}
TITLES=tuple((entry,title,case,healthy) for entry in ("CPU","GPU-capable CPU") for title,case,healthy in (
 ("retained old ordered draws, triangle source order and complete pixels","control",True),
 ("original indexed vertices and barycentric weights in owned packet","surface",False),
 ("reflected parent, projection and active-layer surface controls","transforms",False),
 ("bounded draw query and intrinsic packet denials remain atomic","denials",False)))
NAMES=("r85_draw_surface_native_existing_controls","r85_draw_surface_native_order_vertices_weights","r85_draw_surface_native_reflection_and_pose","r85_draw_surface_native_atomic_denials")
CONTROL="R85_DRAW_SURFACE_NATIVE old_reference=true original_winding=true near_per_draw=true same_node=true tie=true edge_vertex=true off_camera=true zero_distance=true active_layers=true reflected_nonuniform=true morph_skin_pose=true invalid_pose=true complete_rgba=true old_raw9=true no_render_query=true"
DESIRED=(
 "R85_DRAW_SURFACE_NATIVE ordered=true packet15=true old_raw9_first_words_exact=true original_vertices=true barycentric=true near_per_draw=true same_node=true tie=true edge_vertex=true off_camera=true zero_distance=true both_projections=true active_layers=true owned=true complete_rgba=true no_render_query=true",
 "R85_DRAW_SURFACE_NATIVE reflected_nonuniform=true parent_transform=true morph_then_skin=true posed_not_rest=true exact_source_vertex_order=true exact_weights=true old_raw9_first_words_exact=true no_render_query=true",
 "R85_DRAW_SURFACE_NATIVE native_denials=9 invalid_full_pose=true max_inclusive=true atomic=true old_raw9_first_words_exact=true complete_rgba=true no_render_query=true")
TS_EXPECTED=((6,19),(7,21))
CORE_SHA="d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7"
SCOPE="Official Three.js r188 Mesh.raycast nearest per mesh, original face indices and barycoord; actual morph plus explicit translation, no skin/renderer parity"
def need(v,m):
    if not v:raise ValueError(m)
def uniq(xs):
    d={}
    for k,v in xs:
        need(k not in d,"duplicate JSON "+k);d[k]=v
    return d
L=lambda b:json.loads(b,object_pairs_hook=uniq)
def M(b):return dict(bytes=len(b),sha256=H(b))
def literal():
    b=bytearray(bytes([0,0,0,255])*(96*72));i=4*(36*96+48);b[i:i+4]=bytes((255,0,0,255));return bytes(b)
def cases(mode):
    need(mode in STATUS,"mode")
    gold=dict(rgba=M(literal()),oldHitCounts=[3,3,3,3,1,0,2],
              frontIndices=[5,3,4,2,0,1],backIndices=[1,2,0],interiorABC=[.625,.25,.125])
    rows=[]
    for entry,_,case,healthy in TITLES:
        c=dict(entry=entry,case=case,gold=gold)
        if mode=="red" and not healthy:c.update(case=case+"-absent",types=["undefined"]*2,unchanged=True,errorClass="TypeError")
        elif case=="control":c.update(oldRaw9=True,nearestPerDraw=True,tieDrawOrder=True,edgeVertex=True,offCamera=True,closedRay=True,activeLayers=True,reflectedNonuniform=True,legacyPicks=True,completeRgba=True,noRenderQuery=True)
        elif case=="surface":c.update(rawPacket15=True,oldRaw9FirstWordsExact=True,originalTriplet=True,analyticWeights=True,nearestPerDraw=True,tieDrawOrder=True,edgeVertex=True,offCamera=True,closedRay=True,owned=True,completeRgba=True,noRenderQuery=True)
        elif case=="transforms":c.update(reflectedNonuniform=True,parentTransform=True,bothProjections=True,activeLayers=True,hiddenAncestor=True,sourceTriplet=True,analyticWeights=True,oldRaw9FirstWordsExact=True,completeRgba=True,noRenderQuery=True)
        elif case=="denials":c.update(invalidJs=24,invalidJsRawCalls=0,coercions=0,readOnce=True,nativeOrWebDenials=3,rawDenials=4,maxInclusive=True,reentrantLaterReads=0,disposedRawCalls=0,malformedPackets=25,foreignOffsetOwned=True,signedZero=True,metadataReads=0,atomic=True,completeRgba=True)
        else:raise ValueError("unknown case")
        rows.append(c)
    return rows
def node(raw,rc,mode,prior=None):
    s=raw.decode();ls=s.splitlines();passed=2 if mode=='red' else 8
    need(rc==(1 if mode=='red' else 0) and ls[0]=='TAP version 13' and ls.count('1..8')==1,'actual exact TAP8 and exit')
    for k,n in (('tests',8),('suites',0),('pass',passed),('fail',8-passed),('cancelled',0),('skipped',0),('todo',0)):
        need(re.findall(r'^# '+k+r' (\d+)$',s,re.M)==[str(n)],'exact TAP '+k)
    want=[('ok' if mode=='green' or good else 'not ok',str(i+1),entry+': R85 '+title) for i,(entry,title,_,good) in enumerate(TITLES)]
    need(re.findall(r'^(ok|not ok) (\d+) - (.+)$',s,re.M)==want,'all eight ordered named results')
    blocks=re.findall(r'^not ok [^\n]+\n(.*?^  \.\.\.$)',s,re.M|re.S)
    need(len(blocks)==8-passed,'exact sentinel failures')
    for block in blocks:
        ll=block.splitlines()
        need(ll.count("  failureType: 'testCodeFailure'")==ll.count("  code: 'ERR_ASSERTION'")==ll.count("  name: 'AssertionError'")==1,'actual deliberate assertion class')
        need([x for x in ll if x.startswith('  error:')]==["  error: '"+SENTINEL+"'"],'only missing draw surface API reason')
    actual=[L(x[len(MARK):]) for x in ls if x.startswith(MARK)]
    need(json.dumps(actual,sort_keys=True,separators=(",",":"))==json.dumps(cases(mode),sort_keys=True,separators=(",",":")),'complete literal marker rows and independent frame hash')
    controls=[v for v,(_,_,_,good) in zip(actual,TITLES,strict=True) if good]
    if mode=='green':
        need(prior and prior['classification']==STATUS['red'] and prior['tests']==8 and prior['positive']==2 and prior['guardedRed']==6 and prior['controls']==controls and prior['witnesses']==cases('red'),'retain exact admitted old controls')
    return dict(classification=STATUS[mode],rc=rc,tests=8,positive=passed,guardedRed=8-passed,controls=controls,witnesses=actual,rawBytes=len(raw),rawSha256=H(raw))
def types(raw,rc,mode):
    if mode=='green':need(rc==0 and raw==b'','actual strict success');d=[]
    else:
        need(rc==2,'actual pinned TSC failure')
        pat=re.compile(r"(?:.*[/\\])?r85-draw-surface\.types\.ts\((\d+),(\d+)\): error TS2339: Property 'pickDrawSurfaceHits' does not exist on type 'TriaEngine'\.")
        ms=[pat.fullmatch(x) for x in raw.decode().splitlines()]
        need(len(ms)==2 and all(ms),'exact only two missing methods')
        d=[]
        for m,(line,col) in zip(ms,TS_EXPECTED,strict=True):
            need((int(m[1]),int(m[2]))==(line,col),'exact span')
            d.append(dict(line=line,column=col,code='TS2339',method='pickDrawSurfaceHits'))
    return dict(classification=STATUS[mode],rc=rc,diagnostics=d,rawBytes=len(raw),rawSha256=H(raw))
def native_compile(raw,err,rc):
    need(rc==101,'actual old missing raw method compile')
    rows=[L(x) for x in raw.splitlines()]
    need(rows and rows[-1]==dict(reason='build-finished',success=False),'actual Cargo failure')
    errors=[x['message'] for x in rows if x.get('reason')=='compiler-message' and x['message']['level']=='error']
    coded=[x for x in errors if x.get('code') is not None];extra=[x for x in errors if x.get('code') is None]
    need(len(coded)==1 and coded[0]['code']['code']=='E0599' and (not extra or len(extra)==1 and extra[0]['message']=='aborting due to 1 previous error'),'only exact missing native method')
    m=coded[0];spans=[s for s in m['spans'] if s['is_primary']]
    need('no method named `pick_draw_surface_hits`' in m['message'] and 'TriaEngine' in m['message'] and len(spans)==1 and spans[0]['file_name'].replace('\\','/').endswith('src/graph/r85_draw_surface_tests.rs') and spans[0]['line_start']==spans[0]['line_end']==6 and spans[0]['column_start']==7 and spans[0]['column_end']==29,'exact frozen native method and span')
    need('could not compile `tria-wasm`' in err.decode() and 'due to 1 previous error' in err.decode() and not re.search(r'^error(?!: could not compile)',err.decode(),re.M),'no unrelated Cargo error')
    return dict(classification=STATUS['red'],rc=rc,diagnostics=[dict(code='E0599',file=spans[0]['file_name'],line=6,column=7,method='pick_draw_surface_hits',message=m['message'])],stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def native_host(raw,err,rc,mode):
    need(rc==0,'actual old healthy or corrected native')
    s=raw.decode();names=NAMES[:1] if mode=='red' else NAMES
    need(re.findall(r'^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;',s,re.M)==[str(len(names))],'exact native outcome')
    for n in names:need(len(re.findall(r'^test [^\n]*::'+n+r' \.\.\. ok$',s,re.M))==1,'exact named native '+n)
    marks=sorted(re.findall(r'^R85_DRAW_SURFACE_NATIVE[^\n]+$',s,re.M))
    need(marks==sorted([CONTROL]+([] if mode=='red' else list(DESIRED))) and not re.search(r'^error',err.decode(),re.M),'exact native marker inventory')
    return dict(classification='old_healthy_control' if mode=='red' else STATUS['green'],rc=rc,passed=len(names),namedTests=list(names),markers=marks,stdoutBytes=len(raw),stdoutSha256=H(raw),stderrBytes=len(err),stderrSha256=H(err))
def official(raw,rc):
    need(rc==0 and len(raw.decode().splitlines())==1,"actual official single JSON row")
    d=L(raw);need(set(d)=={"scope","revision","coreSha256","rows"} and d["scope"]==SCOPE and d["revision"]=="188" and d["coreSha256"]==CORE_SHA,"exact official reference pin")
    front=lambda x,y,w:dict(triangle=1,vertices=[2,0,1],weights=w,distance=6,point=[x,y,2],uv=[w[1],w[2]])
    back=lambda x,y,z,d:dict(triangle=0,vertices=[1,2,0],weights=[.125,.25,.625],distance=d,point=[x,y,z],uv=[.25,.125])
    want=[
        ("near-not-far",[12.5,.25,8],2,front(12.5,.25,[.625,.25,.125])),
        ("vertex-A",[12,0,8],2,front(12,0,[1,0,0])),
        ("edge-AB",[13,0,8],2,front(13,0,[.5,.5,0])),
        ("edge-AC",[12,1,8],2,front(12,1,[.5,0,.5])),
        ("back-winding",[12.5,.25,8],1,back(12.5,.25,0,8)),
        ("closed-ray",[12.5,.25,0],1,back(12.5,.25,0,0)),
        ("offscreen-source",[20.5,.25,8],1,back(20.5,.25,0,8)),
        ("reflected-nonuniform-parent",[15,.125,8],1,back(15,.125,0,8)),
        ("morph-and-explicit-translation",[13,.5,8],1,back(13,.5,.5,7.5)),
    ]
    need(json.dumps(d["rows"],sort_keys=True,separators=(",",":"))==json.dumps([dict(name=n,origin=o,allCount=c,nearest=h) for n,o,c,h in want],sort_keys=True,separators=(",",":")),"all nine actual nearest original face/weight/UV/point rows and candidate counts")
    return dict(classification="official_draw_surface_reference",rc=rc,rawBytes=len(raw),rawSha256=H(raw),witness=d)
def self_test():
    # Synthetic parser mutation checks, never accepted as actual observations.
    def tap(mode):
        rows=["TAP version 13"]
        for i,((entry,title,_,healthy),w) in enumerate(zip(TITLES,cases(mode),strict=True)):
            rows += [MARK+json.dumps(w,separators=(",",":")),("ok" if mode=="green" or healthy else "not ok")+f" {i+1} - {entry}: R85 {title}"]
            if mode=="red" and not healthy:rows += ["  ---","  failureType: 'testCodeFailure'","  error: '"+SENTINEL+"'","  code: 'ERR_ASSERTION'","  name: 'AssertionError'","  ..."]
        n=2 if mode=="red" else 8
        rows += ["1..8","# tests 8","# suites 0",f"# pass {n}",f"# fail {8-n}","# cancelled 0","# skipped 0","# todo 0","# duration_ms 1"]
        return ("\n".join(rows)+"\n").encode()
    red=tap("red");green=tap("green");prior=node(red,1,"red");node(green,0,"green",prior)
    raw="".join(f"r85-draw-surface.types.ts({a},{b}): error TS2339: Property 'pickDrawSurfaceHits' does not exist on type 'TriaEngine'.\n" for a,b in TS_EXPECTED).encode()
    types(raw,2,"red");types(b"",0,"green")
    for f in (lambda:node(red.replace(SENTINEL.encode(),b"OTHER",1),1,"red"),
              lambda:node(green.replace(H(literal()).encode(),b"0"*64,1),0,"green",prior),
              lambda:types(raw.replace(b"(6,19)",b"(6,18)",1),2,"red"),
              lambda:types(raw.replace(b"TS2339",b"TS2551",1),2,"red")):
        try:f()
        except ValueError:pass
        else:raise ValueError("guard accepted mutation")
    print("R85 pure guard: exact marker and source/installed span shapes; mutation denials pass")
def main():
    p=argparse.ArgumentParser();p.add_argument("--self-test",action="store_true")
    p.add_argument("--kind",choices=("node","types","native-compile","native-host","official"))
    p.add_argument("--mode",choices=("red","green"),default="red")
    p.add_argument("--stdout",type=Path);p.add_argument("--stderr",type=Path);p.add_argument("--exit",type=Path);p.add_argument("--prior",type=Path)
    a=p.parse_args()
    if a.self_test:self_test();return
    need(a.kind and a.stdout and a.exit,"actual original raw files and exit required")
    raw=a.stdout.read_bytes();err=a.stderr.read_bytes() if a.stderr else b"";rc=int(a.exit.read_text());prior=L(a.prior.read_bytes()) if a.prior else None
    if a.kind=="node":need(not err,"actual Node stderr empty");out=node(raw,rc,a.mode,prior)
    elif a.kind=="types":need(not err,"actual TS stderr empty");out=types(raw,rc,a.mode)
    elif a.kind=="native-compile":out=native_compile(raw,err,rc)
    elif a.kind=="native-host":out=native_host(raw,err,rc,a.mode)
    else:need(not err,"actual official stderr empty");out=official(raw,rc)
    print(json.dumps(out,sort_keys=True,indent=2))
if __name__=="__main__":main()
