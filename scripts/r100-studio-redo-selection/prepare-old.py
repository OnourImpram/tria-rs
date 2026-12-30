#!/usr/bin/env python3
"""Materialize the existing exact R99 main Studio artifact; never build or fetch."""
import argparse,base64,gzip,hashlib,io,json,os,re,subprocess,sys,zipfile
from pathlib import Path

BASE='cbb08792f5fd235deb08765d616d39da9b6d7da5'
TREE='17cec5b0d434d328a4d15879d3483603a9ee7715'
LIB='apps/studio/src/lib.rs'
NATIVE='apps/studio/src/r100_redo_selection_tests.rs'
FIXTURE='scripts/r100-studio-redo-selection/fixture.glb'
REGISTRATION=b'\n#[cfg(test)]\nmod r100_redo_selection_tests;\n'
TRANSPORT=dict(runId=52830746115,jobId=163539555638,artifactId=18273224053,
               bytes=11483058,sha256='66e192d3ef4009fe5609bef1ffbb486b306f6a7b4d49aa7d78aa9512b29d1d59',
               originalArtifactId=18274120084,
               originalArtifactSha256='fd0b9fd8146493a5c1bd34b2d0300f06b3d6dde403755dd9cbc778790930faae')
STUDIO=dict(bytes=3642325,sha256='f044dda37d0d9699ee9bc114350d9f73b828c65f8d901d692a82387db2024af2',
            binding=dict(bytes=39189,sha256='21484141d16fd9af3813bc648ad8b972db01a4c30581c647f87106485d93b586'),
            embeddedWasm=dict(bytes=6645447,sha256='ec04f4401bfcc5b5ed3bb8f4d83ffec53fe8b9133a1aa5813e36a57b1bcd1d03'),
            inputCount=328,inputSha256='560645200d4d157448310decca82ca6ffd10da0902bde6b5197af11436229cfa')
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:dict(bytes=len(b),sha256=H(b))
g=lambda r,*a:subprocess.check_output(['git','-C',str(r),*a])
def source(r):
    assert not g(r,'status','--porcelain','--untracked-files=no')
    return g(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
def verify(b,h,t,archive):
    assert source(b)==[BASE,TREE]
    test_commit,test_tree=source(t);host_commit,host_tree=source(h)
    assert host_commit==os.environ['GITHUB_SHA']
    assert g(t,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[BASE]
    diff=sorted(g(t,'diff','--name-status','--no-renames',BASE,'HEAD').decode().strip().splitlines())
    assert diff==sorted(['A\t'+NATIVE,'A\t'+FIXTURE,'M\t'+LIB])
    for n in [NATIVE,FIXTURE]:assert g(t,'show','HEAD:'+n)==g(h,'show','HEAD:'+n)
    assert g(t,'show','HEAD:'+LIB)==g(b,'show','HEAD:'+LIB)+REGISTRATION
    raw=archive.read_bytes();assert pair(raw)=={k:TRANSPORT[k]for k in ('bytes','sha256')}
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
        html=z.read('Tria-Studio.html');binding=z.read('Tria-Studio.html.build.json')
    m=json.loads(binding);assert (m['schema'],m['kind'],m['mode'])==('tria-build-input-binding-v1','studio','fresh_build')
    assert m['outputs']=={'dist/Tria-Studio.html':H(html)}
    sys.path.insert(0,str(b/'scripts'));import artifact_inputs
    names={x.decode()for x in g(b,'ls-tree','-r','--name-only','-z','HEAD').split(b'\0')if x}
    snap=artifact_inputs.input_snapshot(b,names,'studio')
    assert snap==m['inputs'] and m['options']['contract']==artifact_inputs.STUDIO_CONTRACT
    w=gzip.decompress(base64.b64decode(re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html)[1],validate=True))
    assert w[:8]==b'\0asm\1\0\0\0' and H(w)==m['embedded_wasm_sha256']
    studio={**pair(html),'binding':pair(binding),'embeddedWasm':pair(w),'inputCount':len(snap['files']),'inputSha256':snap['sha256']}
    assert studio==STUDIO
    # Original Linux job produced the build; successful targeted continuation only transported exact identical bytes.
    origin=dict(schema='tria-r100-studio-redo-selection-origin-v1',
                source=dict(commit=BASE,tree=TREE),studio=studio,mode='reused_verified_main_diagnostics',
                compileOrigin=dict(runId=52824997757,attempt=1,job='graphics-linux'),transport=TRANSPORT)
    run=int(os.environ['GITHUB_RUN_ID']);attempt=int(os.environ['GITHUB_RUN_ATTEMPT']);job=os.environ['GITHUB_JOB']
    assert run>0 and run not in (52824997757,52830746115) and attempt>0 and re.fullmatch(r'[A-Za-z0-9_-]+',job)
    host=dict(commit=test_commit,tree=test_tree,buildCommit=BASE,buildTree=TREE,hostCommit=host_commit,
              hostTree=host_tree,runId=run,attempt=attempt,job=job)
    return html,binding,origin,host,diff
def main():
    p=argparse.ArgumentParser()
    for k in ['accepted-root','host-root','test-root','archive','output']:p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();b,h,t,arc,o=[x.resolve()for x in (a.accepted_root,a.host_root,a.test_root,a.archive,a.output)]
    assert not o.exists()
    html,binding,origin,host,diff=verify(b,h,t,arc)
    (o/'pages/studio').mkdir(parents=True)
    (o/'pages/studio/index.html').write_bytes(html)
    (o/'studio.build.json').write_bytes(binding)
    for name,value in [('origin.json',origin),('expected-host.json',host)]:
        (o/name).write_text(json.dumps(value,sort_keys=True,indent=2)+'\n')
    receipt=dict(result='PASS',source=origin['source'],studio=origin['studio'],transport=TRANSPORT,
                 origin=pair((o/'origin.json').read_bytes()),providerHost=host,testOnlyDiff=diff,
                 actualWasmBuild=False)
    (o/'prepare-receipt.json').write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n')
    print(json.dumps(receipt,sort_keys=True))
if __name__=='__main__':main()
