#!/usr/bin/env python3
"""Bind the sole already-built current Pages Studio to the actual provider host."""
import argparse,base64,gzip,hashlib,io,json,os,re,subprocess,sys
from pathlib import Path

def safe(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p,p
    return p.read_bytes()
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:dict(bytes=len(b),sha256=H(b))
def main():
    p=argparse.ArgumentParser()
    for k in ('root','pages','binding','out'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();r,pages,b,e=(x.resolve()for x in (a.root,a.pages,a.binding,a.out))
    g=lambda *v:subprocess.check_output(['git','-C',str(r),*v])
    commit,tree=g('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    assert commit==os.environ['GITHUB_SHA'] and not g('status','--porcelain','--untracked-files=no')
    run,attempt,job=int(os.environ['GITHUB_RUN_ID']),int(os.environ['GITHUB_RUN_ATTEMPT']),os.environ['GITHUB_JOB']
    assert run>0 and attempt>0 and job=='build'
    html=safe(pages/'studio/index.html');bb=safe(b);binding=json.loads(bb)
    assert (binding['schema'],binding['kind'],binding['mode'])==('tria-build-input-binding-v1','studio','fresh_build')
    assert len(html)<=8*1024*1024 and b'__WASM__'not in html
    sys.path.insert(0,str(r/'scripts'))
    from artifact_inputs import input_snapshot,verify_binding,STUDIO_CONTRACT
    from package import project,validate_studio,STUDIO
    from build_pages import collect_pages_static,validate_landing,verify_output
    names={n for n,_ in project(r)}
    verify_binding(r,names,'studio',binding,{STUDIO:pages/'studio/index.html'})
    static=collect_pages_static(r,names);verify_output(static,pages,validate_landing(static))
    assert input_snapshot(r,names,'studio')==binding['inputs'] and binding['options']['contract']==STUDIO_CONTRACT
    for n,h in binding['inputs']['files'].items():assert H(g('show','HEAD:'+n))==H(safe(r/n))==h,n
    m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html);assert m
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as z:wasm=z.read(64*1024*1024+1)
    assert 8<=len(wasm)<=64*1024*1024 and wasm[:8]==b'\0asm\1\0\0\0'
    assert H(wasm)==binding['embedded_wasm_sha256']==validate_studio(pages/'studio/index.html')
    studio={**pair(html),'binding':pair(bb),'embeddedWasm':pair(wasm),'inputCount':len(binding['inputs']['files']),'inputSha256':binding['inputs']['sha256']}
    host=dict(commit=commit,tree=tree,buildCommit=commit,buildTree=tree,hostCommit=commit,hostTree=tree,runId=run,attempt=attempt,job=job)
    origin=dict(schema='tria-r100-studio-redo-selection-origin-v1',source=dict(commit=commit,tree=tree),studio=studio,mode='fresh_for_observation',compileOrigin=dict(runId=run,attempt=attempt,job=job))
    assert e.is_dir()
    for name,val in [('origin.json',origin),('expected-host.json',host)]:
        with (e/name).open('x')as f:json.dump(val,f,sort_keys=True,indent=2);f.write('\n')
    print(json.dumps(dict(result='PASS',reusedCurrentPagesBuild=True,pagesFiles=len(validate_landing(static)),studio=studio,host=host),sort_keys=True))
if __name__=='__main__':main()
