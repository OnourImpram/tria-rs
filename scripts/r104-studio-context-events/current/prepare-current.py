#!/usr/bin/env python3
"""Source-bind fresh current Pages build already produced in this hosted job."""
import argparse,base64,gzip,hashlib,io,json,os,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def read(p):
    need(p.is_file()and not p.is_symlink()and p.resolve()==p,'literal regular '+str(p));return p.read_bytes()
def pairs(items):
    d={}
    for k,v in items:need(k not in d,'duplicate JSON key '+k);d[k]=v
    return d
J=lambda b:json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def git(r,*xs):return subprocess.check_output(['git','-C',str(r),*xs],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
def ct(r):
    c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    need(not git(r,'status','--porcelain','--untracked-files=no'),'clean exact source');return dict(commit=c,tree=t)
def main():
    p=argparse.ArgumentParser();p.add_argument('host',type=Path);p.add_argument('source',type=Path);p.add_argument('pages',type=Path);p.add_argument('binding',type=Path);a=p.parse_args()
    t,r,pages,bp=map(lambda x:x.resolve(),(a.host,a.source,a.pages,a.binding));s=Path(__file__).resolve().parent
    host,source=ct(t),ct(r);runner=dict(runId=int(os.environ['GITHUB_RUN_ID']),attempt=int(os.environ['GITHUB_RUN_ATTEMPT']),job=os.environ['GITHUB_JOB'])
    need(host['commit']==os.environ['GITHUB_SHA'] and runner['runId']>0 and runner['attempt']>0 and re.fullmatch('[A-Za-z0-9_-]+',runner['job']),'actual current hosted runner')
    B='af32491d0322505f51a4ea17528c97a077cb59b8';T='c2e4fdb7c212944e47befcc3dabb931e480b8f4a'
    need(host['commit']!=source['commit'] and git(t,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[B] and git(r,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[B] and git(r,'rev-parse',B+'^{tree}').decode().strip()==T,'actual control host and isolated product-only lane both sole B children')
    need(source['tree']=='7f15a79fa41e59fdce1823d85d1fd04a2085d09b' and git(r,'diff','--name-only',B,'HEAD').decode().splitlines()==['apps/studio/index.html'],'exact isolated corrected Studio lane only')
    need(H(git(t,'show','HEAD:apps/studio/index.html'))=='ac7b127a0f0e13a1d25bb6b79332eaf9d8438fca43eb42350418a654cb49ea1c','test-only host product remains accepted B')
    template=read(r/'apps/studio/index.html')
    need(H(template)=='6ccfa2942f7ca6fb7d642448c4f1f5cac4552dbe28e85d4fd863729bcd516954'and template==git(r,'show','HEAD:apps/studio/index.html')and git(r,'rev-parse','HEAD:apps/studio/index.html').decode().strip()=='f01f66a96b51180c3cfb2438ff4acf3dc8495bd8','exact narrow corrected Studio template')
    start=b'function resetGpuCanvas() {';end=b'let lastTelemetry = null;'
    need(template.count(start)==template.count(end)==1 and H(template[template.index(start):template.index(end)])=='a9f0b6eae286c64170f208919a116b7c9b7b75219f941548378710d5b2671eaf','exact corrected inline handler block')
    old=read(s.parent/'browser/accepted-origin.json');o=J(old)
    need(H(old)=='0ca8aaed979a0a320f6ae63e8862247cff84fb16315da9da1ffcf61f301b1e30'and runner['runId']!=o['compileOrigin']['runId'] and source!=o['source'],'correction is not old build')
    frozen_files={}
    for n in ('scripts/studio-gpu-fence.cjs','scripts/browser-evidence.cjs','scripts/browser-launch.cjs','scripts/r101-studio-export-gesture/verify.py'):
        b=read(r/n);need(M(b)==o['sourceFiles'][n]and b==git(r,'show','HEAD:'+n),'literal unchanged native frame/PNG tool '+n);frozen_files[n]=M(b)
    bb=read(bp);binding=J(bb)
    need((binding['schema'],binding['kind'],binding['mode'])==('tria-build-input-binding-v1','studio','fresh_build'),'fresh actual current binding only')
    sys.path.insert(0,str(r/'scripts'))
    from artifact_inputs import input_snapshot,verify_binding
    from package import project,validate_studio,STUDIO
    from build_pages import collect_pages_static,validate_landing,verify_output
    names={n for n,_ in project(r)}
    need(names==set(git(r,'ls-files','-z').decode().rstrip('\0').split('\0'))-{'BUNDLE.json','SHA256SUMS'},'exact tracked project')
    static=collect_pages_static(r,names);expected=validate_landing(static);verify_output(static,pages,expected)
    verify_binding(r,names,'studio',binding,{STUDIO:pages/'studio/index.html'})
    need(binding['inputs']==input_snapshot(r,names,'studio'),'literal current compiler scope')
    for n,h in binding['inputs']['files'].items():
        b=read(r/n);need(H(b)==h and b==git(r,'show','HEAD:'+n),'literal current input '+n)
    html=read(pages/'studio/index.html');m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html)
    need(m and len(html)<=8*1024*1024 and H(html)!=o['studio']['sha256'],'actual fresh corrected standalone')
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as z:wasm=z.read(64*1024*1024+1)
    need(len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0' and H(wasm)==binding['embedded_wasm_sha256']==validate_studio(pages/'studio/index.html'),'literal current embedded WASM')
    files={}
    for p in sorted(pages.rglob('*')):
        if p.is_file():files[p.relative_to(pages).as_posix()]=M(read(p))
    need(set(files)==set(expected),'exact actual current Pages inventory')
    studio={**M(html),'binding':M(bb),'embeddedWasmSha256':H(wasm),'embeddedWasmBytes':len(wasm),'inputCount':len(binding['inputs']['files']),'inputSha256':binding['inputs']['sha256']}
    result={'schema':'tria-r104-studio-current-prepared-pages-v1','host':host,'source':source,'compileOrigin':runner,'studio':studio,'files':files,'pagesFiles':len(files),'previousAcceptedOrigin':M(old),'unchangedFrameTools':frozen_files,'currentBuildReused':True,'scope':'same-job current fresh Pages binding/output verified; no browser or extra compiler execution'}
    print(json.dumps(result,sort_keys=True,indent=2))
if __name__=='__main__':main()
