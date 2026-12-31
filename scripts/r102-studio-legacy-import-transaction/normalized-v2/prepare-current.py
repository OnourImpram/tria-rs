#!/usr/bin/env python3
"""Bind R102 normalized V2 to the sole already-produced current Pages Studio; no build."""
import argparse,base64,gzip,hashlib,io,json,os,re,subprocess,sys
from pathlib import Path

PINS={'scripts/r102-studio-legacy-import-transaction/README.md': '3d9e4fbc600a439c30ebf2fed225222967bf3b10a7463c7638a6829e9150d804', 'scripts/r102-studio-legacy-import-transaction/browser.cjs': 'ee9476b69f441323be46ae7c8a3a42ea1d101d9d601594d295a5b195bf14b065', 'scripts/r102-studio-legacy-import-transaction/normalized-v2/README.md': 'bcd5f8dfe9af8c62928809a8f23fe969f49429705f4c62835b8456eb12726c6e', 'scripts/r102-studio-legacy-import-transaction/normalized-v2/browser.cjs': '2a28343d0eb500747d4ca9b86d0f22c5d98162a208eae15b0be472eaf5e315e8', 'scripts/r102-studio-legacy-import-transaction/normalized-v2/source-check.cjs': '8e7a2582154188fe432861b71c641d5a1b0b8ebf96f986318294103978e5a198', 'scripts/r102-studio-legacy-import-transaction/normalized-v2/verify.py': '8cf1cf23e5707f247132d69edb0c1dd32f8e04b95c26d6fe419f31efdd12e7e1', 'scripts/r102-studio-legacy-import-transaction/old-baseline.json': 'e2da87f6a990bff88d8d1d9d864ca60674697e03e4a60b21f03b2fbe78b4a832', 'scripts/r102-studio-legacy-import-transaction/verify.py': '8a05f17f4b637655d5263cb73220ba97b1cbb6afd506fa1d964dd05283332553'}

def safe(path):
    assert path.is_file() and not path.is_symlink() and path.resolve()==path,path
    return path.read_bytes()
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:dict(bytes=len(b),sha256=H(b))
def g(root,*cmd):return subprocess.check_output(['git','-C',str(root),*cmd])
def ct(root):
    c,t=g(root,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    assert all(re.fullmatch('[0-9a-f]{40}',x)for x in (c,t))
    assert not g(root,'status','--porcelain','--untracked-files=no')
    return dict(commit=c,tree=t)
def main():
    p=argparse.ArgumentParser()
    for k in ('test-source','build-source','pages','binding','out'):
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();t,b,pages,bp,e=(x.resolve()for x in (a.test_source,a.build_source,a.pages,a.binding,a.out))
    host,build=ct(t),ct(b)
    assert host['commit']==os.environ['GITHUB_SHA']
    assert build['commit']!='b81ccdda7a5fadb7279e458c78d9221f6ff46bf8'
    # Ordinary Pages builds the actual host. A targeted producer may use a
    # distinct exact clean candidate checkout that is the helper's sole parent.
    assert host==build or g(t,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[build['commit']]
    run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
    assert run>0 and attempt>0 and re.fullmatch('[A-Za-z0-9_-]+',job)
    # Literal original and versioned normalized test sources from prior old admission.
    for name,expected in PINS.items():
        assert H(safe(t/name))==H(g(t,'show','HEAD:'+name))==expected,name
    html=safe(pages/'studio/index.html');bb=safe(bp);binding=json.loads(bb)
    assert (binding['schema'],binding['kind'],binding['mode'])==('tria-build-input-binding-v1','studio','fresh_build')
    assert len(html)<=8*1024*1024 and b'__WASM__'not in html
    sys.path.insert(0,str(b/'scripts'))
    from artifact_inputs import input_snapshot,verify_binding,STUDIO_CONTRACT
    from package import project,validate_studio,STUDIO
    from build_pages import collect_pages_static,validate_landing,verify_output
    names={n for n,_ in project(b)}
    verify_binding(b,names,'studio',binding,{STUDIO:pages/'studio/index.html'})
    static=collect_pages_static(b,names);verify_output(static,pages,validate_landing(static))
    assert input_snapshot(b,names,'studio')==binding['inputs'] and binding['options']['contract']==STUDIO_CONTRACT
    for n,h in binding['inputs']['files'].items():
        assert H(g(b,'show','HEAD:'+n))==H(safe(b/n))==h,n
    m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html);assert m
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as z:wasm=z.read(64*1024*1024+1)
    assert 8<=len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0'
    assert H(wasm)==binding['embedded_wasm_sha256']==validate_studio(pages/'studio/index.html')
    studio={**pair(html),'bindingSha256':H(bb),'bindingBytes':len(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(binding['inputs']['files']),'inputSha256':binding['inputs']['sha256']}
    runner=dict(runId=run,attempt=attempt,job=job)
    origin=dict(schema='tria-r102-studio-legacy-import-current-origin-v2',mode='fresh_for_observation',normalization='gizmo-overlay-paired-hidden-full-frame-v2',source=build,compileOrigin=runner,studio=studio)
    expected=dict(host=host,build=build,runner=runner)
    assert e.is_dir()
    for name,val in [('origin.json',origin),('expected-host.json',expected)]:
        with (e/name).open('x')as f:json.dump(val,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(dict(result='PASS',reusedCurrentPagesBuild=True,pagesFiles=len(validate_landing(static)),host=host,build=build,compileOrigin=runner,studio=studio),sort_keys=True))
if __name__=='__main__':main()
