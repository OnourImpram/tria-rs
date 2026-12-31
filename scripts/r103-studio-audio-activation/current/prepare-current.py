#!/usr/bin/env python3
"""R103 isolated targeted NEW source + same-job fresh Studio build provenance."""
import argparse,base64,gzip,hashlib,io,json,os,re,subprocess,sys
from pathlib import Path

BASE='ac966eebf065259d76d2672d8a2316fd93d3de56'
TREE='45ba926f9e5c3dc0a8ae3791bdde2ce3354e8096'
DIR='scripts/r103-studio-audio-activation/'
PRODUCT='apps/studio/index.html'
PRODUCT_SHA='ac7b127a0f0e13a1d25bb6b79332eaf9d8438fca43eb42350418a654cb49ea1c'
PRODUCT_TREE='d47a88c50f7d7171351dd5f921e026f7d2747d5b'
PINS={
 DIR+'README.md':'209ec01175445103b5345d8d2891367f80ce8475ec1804b6bf1d31ddd5a6fa70',
 DIR+'browser.cjs':'7158b2e78b777b801f92223fe9b17644e3771c6b8c7fc481e5318b048ccfa3f7',
 DIR+'old-baseline.json':'e42d95de6add98d3d64775a661c42b63844a79b95af6744e41c102602d16f3d0',
 DIR+'run-old.sh':'6502bfa6bc56684370061fcc250218fca8065a83348f9590e5be82264947f4c5',
 DIR+'verify.py':'726c7194499abd12fe94e7213c309fc28aeb89e871260c7e06eaf4ad6fb4ecf0',
 DIR+'current/source-controls.cjs':'61b90b400e8b830c498029e65daf5a95b34101708a7272cbe9984ed6ad096d0d',
}
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def read(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p,p
    return p.read_bytes()
def git(r,*a):
    return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
def ct(r):
    c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    assert re.fullmatch('[a-f0-9]{40}',c) and re.fullmatch('[a-f0-9]{40}',t)
    assert not git(r,'status','--porcelain','--untracked-files=no')
    return dict(commit=c,tree=t)
def direct(r,n):
    b=read(r/n);assert b==git(r,'show','HEAD:'+n),n
    return b
def save(p,q):
    with p.open('x')as f:json.dump(q,f,sort_keys=True,indent=2);f.write('\n')
def check_source(t,b):
    host,build=ct(t),ct(b)
    assert host['commit']==os.environ['GITHUB_SHA'] and host!=build and build['tree']==PRODUCT_TREE
    assert git(t,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[build['commit']]
    assert git(b,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[BASE]
    assert git(b,'rev-parse',BASE+'^{tree}').decode().strip()==TREE
    # This targeted NEW stage accepts only the audited Studio HTML product change.
    assert git(b,'diff','--name-only',BASE,'HEAD').decode().splitlines()==[PRODUCT]
    assert H(direct(b,PRODUCT))==PRODUCT_SHA
    for n,h in PINS.items():assert H(direct(t,n))==h,n
    old=json.loads(direct(t,DIR+'old-baseline.json'))
    assert old['source']==dict(commit=BASE,tree=TREE)
    for n,p in old['sourceFiles'].items():
        if n!=PRODUCT:assert M(direct(b,n))==p,n
    run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
    assert run>0 and attempt>0 and run!=old['compileOrigin']['runId'] and re.fullmatch('[A-Za-z0-9_-]+',job)
    runner=dict(runId=run,attempt=attempt,job=job)
    return dict(host=host,build=build,runner=runner)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--stage',choices=('source','built'),required=True)
    for k in ('test-source','build-source','pages','binding','out'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    t,b,pages,bp,e=(x.resolve()for x in (a.test_source,a.build_source,a.pages,a.binding,a.out))
    host=check_source(t,b)
    assert e.is_dir() and pages.is_relative_to(e) and bp.is_relative_to(e)
    if a.stage=='source':
        assert not pages.exists()and not bp.exists()
        save(e/'expected-host.json',host)
        print(json.dumps(dict(result='PASS',scope='exact targeted Studio-only product source',productSHA256=PRODUCT_SHA,**host),sort_keys=True))
        return
    assert json.loads(read(e/'expected-host.json'))==host and read(e/'build.exit')==b'0\n'
    html=read(pages/'studio/index.html');bb=read(bp);d=json.loads(bb)
    assert (d['schema'],d['kind'],d['mode'])==('tria-build-input-binding-v1','studio','fresh_build')
    assert len(html)<=8*1024*1024 and b'__WASM__'not in html
    sys.path.insert(0,str(b/'scripts'))
    from artifact_inputs import input_snapshot,verify_binding
    from package import project,validate_studio,STUDIO
    names={n for n,_ in project(b)}
    verify_binding(b,names,'studio',d,{STUDIO:pages/'studio/index.html'})
    assert input_snapshot(b,names,'studio')==d['inputs']
    for n,h in d['inputs']['files'].items():assert H(direct(b,n))==h,n
    assert d['inputs']['files'][PRODUCT]==PRODUCT_SHA
    m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html);assert m
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as f:wasm=f.read(64*1024*1024+1)
    assert wasm[:8]==b'\0asm\1\0\0\0' and len(wasm)<=64*1024*1024
    assert H(wasm)==d['embedded_wasm_sha256']==validate_studio(pages/'studio/index.html')
    built={**M(html),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(d['inputs']['files']),'inputSha256':d['inputs']['sha256']}
    origin=dict(schema='tria-r103-studio-audio-current-origin-v1',source=host['build'],compileOrigin=host['runner'],studio=built)
    save(e/'origin.json',origin)
    save(e/'build-receipt.json',dict(result='PASS',source=host['build'],compileOrigin=host['runner'],studio=built,buildCommand='python3 -B scripts/studio.py --output <evidence>/build/pages/studio/index.html --report <evidence>/build/studio-pages.build.json',actualBuildExit=0,actualBuildStdout=M(read(e/'build.stdout')),actualBuildStderr=M(read(e/'build.stderr')),freshBuild=True))
    print(json.dumps(dict(result='PASS',source=host['build'],compileOrigin=host['runner'],studio=built,origin=M(read(e/'origin.json'))),sort_keys=True))
if __name__=='__main__':main()
