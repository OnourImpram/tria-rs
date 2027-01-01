#!/usr/bin/env python3
"""Read-only bind exact accepted R105 Pages artifact and real embedded WASM."""
import base64,gzip,hashlib,io,json,os,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
B='827fcf19ead697b1dbd6f53f69fdf1b98658bb22'
BT='63e7d0e4fb8154e955d89b589541c2beff28cde1'
BASE='scripts/r106-studio-gizmo-config/'
TRACK=['apps/studio/index.html','apps/studio/src/lib.rs','apps/studio/src/browser.rs','crates/tria-extras/src/gizmo.rs','scripts/r97-studio-history-preview/fixtures.json']
def need(x,m): 
    if not x: raise AssertionError(m)
def read(p):
    need(p.is_file() and not p.is_symlink() and p.resolve()==p,'regular '+str(p));return p.read_bytes()
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
def ct(r):
    c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    need(not git(r,'status','--porcelain','--untracked-files=no'),'clean source');return dict(commit=c,tree=t)
def main():
    need(len(sys.argv)==5,'host exact-base Pages accepted-binding')
    t,b,p,bp=(Path(x).resolve() for x in sys.argv[1:]);host,src=ct(t),ct(b)
    runner=dict(runId=int(os.environ['GITHUB_RUN_ID']),attempt=int(os.environ['GITHUB_RUN_ATTEMPT']),job=os.environ['GITHUB_JOB'])
    need(host['commit']==os.environ['GITHUB_SHA'] and runner['runId']>0 and runner['attempt']>0 and re.fullmatch('[A-Za-z0-9_-]+',runner['job']),'actual runner identity')
    need(src==dict(commit=B,tree=BT) and git(t,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[B],'exact main and sole parent')
    s=t/BASE;ob=read(s/'accepted-origin.json');old=json.loads(ob)
    need(H(ob)=='3cb4df600a0390db64dad95cf7993edfeb4255ec12cd7733986fe4ff2e300845' and old['source']==src,'frozen accepted actual main')
    bb=read(bp);need(bb==read(s/'accepted-binding.json') and M(bb)==old['binding'],'literal accepted binding')
    binding=json.loads(bb);html=read(p/'studio/index.html')
    need((binding['schema'],binding['kind'],binding['mode'])==('tria-build-input-binding-v1','studio','fresh_build'),'actual fresh accepted Studio')
    sys.path.insert(0,str(b/'scripts'))
    from artifact_inputs import input_snapshot,verify_binding
    from package import project,validate_studio,STUDIO
    from build_pages import collect_pages_static,validate_landing,verify_output
    names={n for n,_ in project(b)};verify_binding(b,names,'studio',binding,{STUDIO:p/'studio/index.html'})
    static=collect_pages_static(b,names);verify_output(static,p,validate_landing(static))
    files={x.relative_to(p).as_posix():M(read(x)) for x in p.rglob('*') if x.is_file()}
    need(files==old['pagesFiles'] and len(files)==37,'literal exact accepted Pages files')
    need(binding['inputs']==input_snapshot(b,names,'studio') and len(binding['inputs']['files'])==348 and binding['inputs']['sha256']=='08ce532e9681c7e2e18e14989250eecdb093fe42b662a60b91fee07683ed1658','accepted compiler closure')
    for n,h in binding['inputs']['files'].items():
        need(H(git(b,'show','HEAD:'+n))==H(read(b/n))==h,n)
    m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html)
    need(m and b'__WASM__'not in html and len(html)<=8*1024*1024,'literal built HTML')
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as z:wasm=z.read(64*1024*1024+1)
    need(wasm[:8]==b'\0asm\1\0\0\0' and len(wasm)<=64*1024*1024 and H(wasm)==binding['embedded_wasm_sha256']==validate_studio(p/'studio/index.html'),'embedded WASM')
    studio={**M(html),'binding':M(bb),'embeddedWasm':M(wasm),'inputCount':348,'inputSha256':binding['inputs']['sha256']}
    need(M(html)==files['studio/index.html'] and M(wasm)==dict(bytes=old['studio']['embeddedWasmBytes'],sha256=old['studio']['embeddedWasmSha256']),'accepted actual build bytes')
    pins={}
    for n in TRACK:
        data=read(b/n);need(data==git(b,'show','HEAD:'+n)==git(t,'show','HEAD:'+n),'unchanged old literal source '+n);pins[n]=M(data)
    f=read(s/'fixture.glb');need(M(f)==old['fixture']['wire'] and len(f)==1344 and H(f)=='c29453cdf018667aaddb74425403d78d2781b568a349fefad19313e14aa0036f','literal transformed GLB')
    result=dict(schema='tria-r106-gizmo-config-old-prepared-v1',host=host,source=src,runner=runner,compileOrigin=old['compileOrigin'],acceptedOrigin=M(ob),studio=studio,files=files,sourcePins=pins,fixture=M(f),reusedAcceptedMain=True)
    print(json.dumps(result,sort_keys=True,separators=(',',':')))
if __name__=='__main__':main()
