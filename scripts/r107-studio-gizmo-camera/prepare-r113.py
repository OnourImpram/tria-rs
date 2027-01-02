#!/usr/bin/env python3
"""R109 version of the same-job current Pages source binder; historical preparer stays frozen."""
import base64,gzip,hashlib,io,json,os,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
B='0e579d037f6efdcce8376e1d4838f16261943333'
BT='10c59554dfed2a94ade304525ba84038a31d1d37'
BASE='scripts/r107-studio-gizmo-camera/'
SEGMENTS=[
 (b'function syncGizmoControls() {',b'// Numeric inputs are only a draft.','697c1eff29fb49cf97c49f73f91b0db4d4dc9528d9c9c09a73a5fbf0eb11bba2'),
 (b'function resetCamera() {',b'function syncSceneHeader(i) {','e6999b426045c8895091c7939f90c917dd1de243e4a658ddcd9bffc8dc0d986b'),
 (b'const scaleZoom = factor => {',b'function dropGizmoOwner(','bb838f65f8c48732e7058a86ecf80c58b7b2a90c34f678b8837e9b2799693c7b'),
 (b'function syncGizmoGestureControls() {',b'vp.onpointermove = e => {','a137d8fb088c28abee944132a89d069e1218de499a8ae71403a8b2273b7bea1e'),
 (b'// Keyboard shortcuts (1-9, 0 switch scenes;',b'new ResizeObserver(','d7b203c1a0f61829e16e1614fc8ba4cdd9d9dec220f896835988e52ace5d23bd')]
def need(x,m):
    if not x:raise AssertionError(m)
def read(p):
    need(p.is_file()and not p.is_symlink()and p.resolve()==p,'regular '+str(p));return p.read_bytes()
def pairs(xs):
    d={}
    for k,v in xs:need(k not in d,'duplicate JSON '+k);d[k]=v
    return d
def J(b):return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in()).throw(ValueError(x)))
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
def ct(r):
    c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    need(not git(r,'status','--porcelain','--untracked-files=no'),'clean exact source');return dict(commit=c,tree=t)
def verify_r109_gesture_segment(q):
    """Admit the exact current handler and its two reviewed sibling sync calls."""
    need(len(q)==2176 and H(q)=='a48de1bb50de92a39ce35ab61941335fbed810bbc562d6a55473548ee2468990','exact R109 captured gesture handler')
    lines=q.splitlines(keepends=True)
    additions=(b'  syncAuthoredMetallicControls();\n',b'        syncAuthoredMetallicControls();\n')
    need(all(lines.count(line)==1 for line in additions),'exactly one metallic sync at each reviewed location')
    prior=b''.join(line for line in lines if line not in additions)
    need(len(prior)==2102 and H(prior)=='f7a2ff7b03016a26570a406e01bfc692c567e25bf33dca9d5a97b3ef853637d3','inverse exact historical captured gesture handler')
    return True
def verify_r113_gesture_segment(q):
    need(len(q)==2238 and H(q)=='a137d8fb088c28abee944132a89d069e1218de499a8ae71403a8b2273b7bea1e','exact R113 captured gesture handler')
    line=b'        capturedOrbitYaw = mode === 10 ? lastOrbitYaw : null;\n'
    need(q.count(line)==1,'one exact captured yaw admission')
    return verify_r109_gesture_segment(q.replace(line,b'',1))
def main():
    need(len(sys.argv)==5,'host current-source Pages actual-binding')
    t,b,p,bp=(Path(x).resolve()for x in sys.argv[1:]);host,src=ct(t),ct(b)
    runner=dict(runId=int(os.environ['GITHUB_RUN_ID']),attempt=int(os.environ['GITHUB_RUN_ATTEMPT']),job=os.environ['GITHUB_JOB'])
    need(host['commit']==os.environ['GITHUB_SHA']and runner['runId']>0 and runner['attempt']>0 and runner['job']=='build','actual ordinary hosted Pages build')
    need(t==b and host==src and src['commit']!=B and runner['runId'] not in (53081204523,53086399598,53087668724,53089081155),'actual ordinary current source and host, never old or isolated NEW')
    S=t/BASE;ob=read(S/'accepted-origin.json');old=J(ob);priorB=read(S/'accepted-binding.json');prior=J(priorB);ab=read(S/'current/accepted-old.json');actual=J(ab)
    need(H(ob)=='a0cfdcf7f91a58e391cc63c2f503ed4739358af799f79c0c35cc376e69c89615' and H(priorB)=='26852bfe78461fb92d836b0707bc6298e1f647f5171f1dc8ea6ae3acf36a2682' and H(ab)=='5ddb34a9338ff39d18bf17c5a42e0a384e944de8de0eb8d29f2bb7992754faf9' and actual['source']==old['source']==dict(commit=B,tree=BT),'literal actual prior accepted carriers')
    for q in (S/'accepted-origin.json',S/'accepted-binding.json',S/'current/accepted-old.json',S/'fixture.glb'):
        need(read(q)==git(t,'show','HEAD:'+q.relative_to(t).as_posix()),'literal tracked immutable input '+q.name)
    template=read(b/'apps/studio/index.html');need(template==git(b,'show','HEAD:apps/studio/index.html'),'literal actual current product source')
    current_helper=b/'scripts/r113-studio-timeline-gizmo/template-current.py';need(H(read(current_helper))=='cc06f90b591da8674be57adfbc0479d6551e087641426f6237e3ba150071ec31' and read(current_helper)==git(b,'show','HEAD:scripts/r113-studio-timeline-gizmo/template-current.py'),'exact current inverse observer')
    __import__('runpy').run_path(str(current_helper))['previous_template'](template)
    bb=read(bp);binding=J(bb);html=read(p/'studio/index.html')
    need((binding['schema'],binding['kind'],binding['mode'])==('tria-build-input-binding-v1','studio','fresh_build') and bb!=priorB,'actual fresh ordinary source binding, not accepted old')
    sys.path.insert(0,str(b/'scripts'))
    from artifact_inputs import input_snapshot,verify_binding
    from package import project,validate_studio,STUDIO
    from build_pages import collect_pages_static,validate_landing,verify_output
    names={n for n,_ in project(b)}
    need(names==set(git(b,'ls-files','-z').decode().rstrip('\0').split('\0'))-{'BUNDLE.json','SHA256SUMS'},'exact tracked ordinary source inventory')
    verify_binding(b,names,'studio',binding,{STUDIO:p/'studio/index.html'})
    static=collect_pages_static(b,names);expected=validate_landing(static);verify_output(static,p,expected)
    files={x.relative_to(p).as_posix():M(read(x))for x in p.rglob('*')if x.is_file()}
    need(len(files)==37 and set(files)==set(expected) and read(p/'.nojekyll')==b'' and files['studio/index.html']!=old['pagesFiles']['studio/index.html'],'actual full current 37 Pages including hidden marker, corrected build')
    need(binding['inputs']==input_snapshot(b,names,'studio'),'literal actual current compiler closure')
    for n,h in binding['inputs']['files'].items():need(H(git(b,'show','HEAD:'+n))==H(read(b/n))==h,'literal current input '+n)
    m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html)
    need(m and b'__WASM__'not in html and len(html)<=8*1024*1024,'literal current built standalone')
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as z:wasm=z.read(64*1024*1024+1)
    need(wasm[:8]==b'\0asm\1\0\0\0' and len(wasm)<=64*1024*1024 and H(wasm)==binding['embedded_wasm_sha256']==validate_studio(p/'studio/index.html'),'literal current embedded WASM')
    segments=[]
    for a,z,h in SEGMENTS:
        need(template.count(a)==template.count(z)==html.count(a)==html.count(z)==1,'unique admitted current handler literals')
        q=template[template.index(a):template.index(z)];need(H(q)==h and q==html[html.index(a):html.index(z)],'literal admitted correction emitted byte exact')
        if a==b'function syncGizmoGestureControls() {':verify_r113_gesture_segment(q)
        segments.append(M(q))
    f=read(S/'fixture.glb');need(M(f)==actual['fixture'] and H(f)=='c29453cdf018667aaddb74425403d78d2781b568a349fefad19313e14aa0036f','unchanged actual fixture')
    studio={**M(html),'binding':M(bb),'embeddedWasm':M(wasm),'inputCount':len(binding['inputs']['files']),'inputSha256':binding['inputs']['sha256']}
    result=dict(schema='tria-r107-gizmo-camera-ordinary-prepared-v1',host=host,source=src,runner=runner,compileOrigin=runner,acceptedOrigin=M(ob),acceptedOld=M(ab),studio=studio,files=files,productTemplate=M(template),handlerSegments=segments,fixture=M(f),reusedCurrentPagesBuild=True,reusedAcceptedMain=False)
    print(json.dumps(result,sort_keys=True,separators=(',',':')))
if __name__=='__main__':main()
