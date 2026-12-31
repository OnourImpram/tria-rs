#!/usr/bin/env python3
"""Bind frozen R103 browser scenarios to the sole current, same-job Pages build."""
import argparse,base64,gzip,hashlib,io,json,os,re,subprocess,sys
from pathlib import Path

D='scripts/r103-studio-audio-activation/'
PINS={
 D+'README.md':'209ec01175445103b5345d8d2891367f80ce8475ec1804b6bf1d31ddd5a6fa70',
 D+'browser.cjs':'7158b2e78b777b801f92223fe9b17644e3771c6b8c7fc481e5318b048ccfa3f7',
 D+'old-baseline.json':'e42d95de6add98d3d64775a661c42b63844a79b95af6744e41c102602d16f3d0',
 D+'run-old.sh':'6502bfa6bc56684370061fcc250218fca8065a83348f9590e5be82264947f4c5',
 D+'verify.py':'726c7194499abd12fe94e7213c309fc28aeb89e871260c7e06eaf4ad6fb4ecf0',
 D+'current/source-controls.cjs':'61b90b400e8b830c498029e65daf5a95b34101708a7272cbe9984ed6ad096d0d',
}
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def read(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p,p
    return p.read_bytes()
def git(r,*a):
    return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
def direct(r,n):
    b=read(r/n);assert b==git(r,'show','HEAD:'+n),n
    return b
def save(p,q):
    with p.open('x')as f:json.dump(q,f,sort_keys=True,indent=2);f.write('\n')
def main():
    p=argparse.ArgumentParser()
    for k in ('root','pages','binding','out'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    r,pages,bp,e=(x.resolve()for x in (a.root,a.pages,a.binding,a.out))
    c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    assert re.fullmatch('[a-f0-9]{40}',c) and re.fullmatch('[a-f0-9]{40}',t)
    assert c==os.environ['GITHUB_SHA'] and not git(r,'status','--porcelain','--untracked-files=no')
    host=dict(commit=c,tree=t)
    assert pages==r/'pages' and bp==Path(os.environ['RUNNER_TEMP']).resolve()/'studio-pages.build.json'
    assert e==Path(os.environ['RUNNER_TEMP']).resolve()/'pages-browser-evidence/studio-audio-activation'
    assert e.is_dir()
    for name,h in PINS.items():assert H(direct(r,name))==h,name
    old=json.loads(direct(r,D+'old-baseline.json'))
    assert host!=old['source']
    run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
    assert run>0 and attempt>0 and run!=old['compileOrigin']['runId'] and job=='build'
    runner=dict(runId=run,attempt=attempt,job=job)
    html=read(pages/'studio/index.html');bb=read(bp);d=json.loads(bb)
    assert (d['schema'],d['kind'],d['mode'])==('tria-build-input-binding-v1','studio','fresh_build')
    assert len(html)<=8*1024*1024 and b'__WASM__'not in html
    sys.path.insert(0,str(r/'scripts'))
    from artifact_inputs import input_snapshot,verify_binding,STUDIO_CONTRACT
    from package import project,validate_studio,STUDIO
    from build_pages import collect_pages_static,validate_landing,verify_output
    names={n for n,_ in project(r)}
    verify_binding(r,names,'studio',d,{STUDIO:pages/'studio/index.html'})
    static=collect_pages_static(r,names);expected=validate_landing(static);verify_output(static,pages,expected)
    assert input_snapshot(r,names,'studio')==d['inputs'] and d['options']['contract']==STUDIO_CONTRACT
    for n,h in d['inputs']['files'].items():assert H(direct(r,n))==h,n
    m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html);assert m
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as f:wasm=f.read(64*1024*1024+1)
    assert wasm[:8]==b'\0asm\1\0\0\0' and len(wasm)<=64*1024*1024
    assert H(wasm)==d['embedded_wasm_sha256']==validate_studio(pages/'studio/index.html')
    built={**M(html),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(d['inputs']['files']),'inputSha256':d['inputs']['sha256']}
    origin=dict(schema='tria-r103-studio-audio-current-origin-v1',source=host,compileOrigin=runner,studio=built)
    save(e/'expected-host.json',dict(host=host,build=host,runner=runner))
    save(e/'origin.json',origin)
    print(json.dumps(dict(result='PASS',reusedCurrentPagesBuild=True,pagesFiles=len(expected),source=host,compileOrigin=runner,studio=built,origin=M(read(e/'origin.json'))),sort_keys=True))
if __name__=='__main__':main()
