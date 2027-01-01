#!/usr/bin/env python3
"""Bind exactly one fresh current product-only Pages build; never builds."""
import base64,gzip,hashlib,io,json,os,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
B='0e579d037f6efdcce8376e1d4838f16261943333'
BT='10c59554dfed2a94ade304525ba84038a31d1d37'
CT='b08c3a0da8be2025facaed47e19689a3d3102045'
HTML='d5b3bff9ff60af619b0003af223c9f4f6b6a3c3cc0fa0ed646c98a31571b6da4'
INPUT='56f1027c7f7acb2584c2392e27223c701a9eecf2638d18b94521399ab782b14d'
BASE='scripts/r107-studio-gizmo-camera/'
def need(x,m):
    if not x:raise AssertionError(m)
def read(p):
    need(p.is_file() and not p.is_symlink() and p.resolve()==p,'regular '+str(p));return p.read_bytes()
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
def ct(r):
    c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    need(not git(r,'status','--porcelain','--untracked-files=no'),'clean source');return dict(commit=c,tree=t)
def main():
    need(len(sys.argv)==5,'host product-source current-Pages fresh-binding')
    t,b,p,bp=(Path(x).resolve()for x in sys.argv[1:]);host,src=ct(t),ct(b)
    runner=dict(runId=int(os.environ['GITHUB_RUN_ID']),attempt=int(os.environ['GITHUB_RUN_ATTEMPT']),job=os.environ['GITHUB_JOB'])
    need(host['commit']==os.environ['GITHUB_SHA'] and runner['runId']>0 and runner['attempt']>0 and re.fullmatch('[A-Za-z0-9_-]+',runner['job']),'actual runner identity')
    for r in (t,b):need(git(r,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[B],'exact sole accepted base parent')
    need(src['tree']==CT and src['commit']!=host['commit'] and git(b,'rev-parse','HEAD^1^{tree}').decode().strip()==BT and git(b,'diff','--name-only',B,'HEAD').decode().splitlines()==['apps/studio/index.html'],'exact one-file product-only source lane')
    S=t/BASE;ob=read(S/'accepted-origin.json');old=json.loads(ob);priorB=read(S/'accepted-binding.json');prior=json.loads(priorB)
    ab=read(S/'current/accepted-old.json');actual= json.loads(ab)
    need(H(ob)=='a0cfdcf7f91a58e391cc63c2f503ed4739358af799f79c0c35cc376e69c89615' and H(priorB)=='26852bfe78461fb92d836b0707bc6298e1f647f5171f1dc8ea6ae3acf36a2682' and H(ab)=='5ddb34a9338ff39d18bf17c5a42e0a384e944de8de0eb8d29f2bb7992754faf9','frozen old authentic reference carriers')
    need(actual['source']==old['source']==dict(commit=B,tree=BT) and actual['sourceProductTree']==CT and actual['sourceProductHtml']==dict(bytes=190750,sha256=HTML) and actual['currentExpectedInputs']==dict(count=351,sha256=INPUT),'exact tested product parent and old evidence')
    template=read(b/'apps/studio/index.html')
    need(M(template)==actual['sourceProductHtml'] and template==git(b,'show','HEAD:apps/studio/index.html'),'exact changed literal product')
    bb=read(bp);binding=json.loads(bb);html=read(p/'studio/index.html')
    need((binding['schema'],binding['kind'],binding['mode'])==('tria-build-input-binding-v1','studio','fresh_build') and bb!=priorB,'fresh current binding, not previous accepted build')
    sys.path.insert(0,str(b/'scripts'))
    from artifact_inputs import input_snapshot,verify_binding
    from package import project,validate_studio,STUDIO
    from build_pages import collect_pages_static,validate_landing,verify_output
    names={n for n,_ in project(b)};verify_binding(b,names,'studio',binding,{STUDIO:p/'studio/index.html'})
    static=collect_pages_static(b,names);verify_output(static,p,validate_landing(static))
    files={x.relative_to(p).as_posix():M(read(x))for x in p.rglob('*')if x.is_file()}
    need(len(files)==37 and set(files)==set(old['pagesFiles']) and all(files[n]==v for n,v in old['pagesFiles'].items()if n!='studio/index.html') and files['studio/index.html']!=old['pagesFiles']['studio/index.html'],'36 exact static assets plus fresh actual corrected page')
    expect=dict(prior['inputs']['files']);expect['apps/studio/index.html']=HTML
    need(binding['inputs']==input_snapshot(b,names,'studio') and binding['inputs']['files']==expect and len(expect)==351 and binding['inputs']['sha256']==INPUT,'exact 351 inputs; only new template differs')
    for n,h in binding['inputs']['files'].items():need(H(git(b,'show','HEAD:'+n))==H(read(b/n))==h,n)
    m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html)
    need(m and b'__WASM__'not in html and len(html)<=8*1024*1024,'literal current built HTML')
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as z:wasm=z.read(64*1024*1024+1)
    need(wasm[:8]==b'\0asm\1\0\0\0' and len(wasm)<=64*1024*1024 and H(wasm)==binding['embedded_wasm_sha256']==validate_studio(p/'studio/index.html'),'actual current embedded WASM')
    segments=[]
    for a,z in [(b'function syncGizmoControls() {',b'// Numeric inputs are only a draft.'),(b'function resetCamera() {',b'function syncSceneHeader(i) {'),(b'const scaleZoom = factor => {',b'function dropGizmoOwner('),(b'function syncGizmoGestureControls() {',b'vp.onpointermove = e => {'),(b'// Keyboard shortcuts (1-9, 0 switch scenes;',b'new ResizeObserver(')]:
        need(template.count(a)==template.count(z)==html.count(a)==html.count(z)==1,'unique current handler literals')
        q=template[template.index(a):template.index(z)];need(q==html[html.index(a):html.index(z)],'actual corrected handlers emitted byte exact');segments.append(M(q))
    f=read(S/'fixture.glb');need(M(f)==actual['fixture'] and H(f)=='c29453cdf018667aaddb74425403d78d2781b568a349fefad19313e14aa0036f','unchanged actual browser fixture')
    studio={**M(html),'binding':M(bb),'embeddedWasm':M(wasm),'inputCount':351,'inputSha256':INPUT}
    result=dict(schema='tria-r107-gizmo-camera-current-prepared-v1',host=host,source=src,runner=runner,compileOrigin=runner,acceptedOrigin=M(ob),acceptedOld=M(ab),studio=studio,files=files,productTemplate=M(template),handlerSegments=segments,fixture=M(f),reusedCurrentPagesBuild=True,reusedAcceptedMain=False)
    print(json.dumps(result,sort_keys=True,separators=(',',':')))
if __name__=='__main__':main()
