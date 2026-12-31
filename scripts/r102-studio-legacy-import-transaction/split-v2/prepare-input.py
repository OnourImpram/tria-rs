#!/usr/bin/env python3
"""Once per split OLD workflow: verify original accepted Pages inputs, copy only the served bytes."""
import argparse,base64,gzip,hashlib,io,json,os,re,runpy,sys,tarfile
from pathlib import Path
parent=Path(__file__).resolve().parent.parent
v=runpy.run_path(str(Path(__file__).resolve().parent/'verify-source.py'))
need,pair,safe,strict,ct,tracked,git,H=(v[n]for n in ('need','pair','safe','strict','ct','tracked','git','H'))
MANIFEST_SHA='dc3f17a5c4b6088304a0f65b74c8cf0f49db0f95fbe284b60b858193d42e9a30'
# Exact accepted R100/R101 matcher: atob closes once before Uint8Array.from's
# mapping callback, not twice. Keep strict gzip, WASM and digest validation.
def verified_wasm(html,expected_sha):
    m=re.search(rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)",html)
    need(m,'embedded original WASM')
    with gzip.GzipFile(fileobj=io.BytesIO(base64.b64decode(m[1],validate=True)))as z:wasm=z.read(64*1024*1024+1)
    need(wasm[:8]==b'\0asm\1\0\0\0'and len(wasm)<=64*1024*1024 and H(wasm)==expected_sha,'actual embedded exact accepted WASM')
    return wasm
def producer(a):
    t,b=a.test_source.resolve(),a.build_source.resolve();host,build=ct(t),ct(b)
    old_bytes=tracked(t,v['BASE']+'old-baseline.json');old=strict(old_bytes)
    need(H(old_bytes)==v['OLD_PIN'] and build==old['source'] and host['commit']==os.environ['GITHUB_SHA'],'exact source tuple and historical baseline')
    need(git(t,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[old['source']['commit']],'exact direct child')
    run=dict(runId=int(os.environ['GITHUB_RUN_ID']),attempt=int(os.environ['GITHUB_RUN_ATTEMPT']),job=os.environ['GITHUB_JOB'])
    need(run['job']=='studio-input' and run['runId']>0 and run['attempt']>0 and run['runId']!=old['compileOrigin']['runId'],'actual new producer identity')
    for n,expected in old['sourceFiles'].items():need(pair(tracked(b,n))==pair(tracked(t,n))==expected,'actual product source unchanged '+n)
    # Provider download-artifact exposes extracted original ZIP members, not
    # the outer ZIP. Verify the earlier independently verified exact deployed
    # 37-file content manifest, binding, HTML, WASM and source closure.
    seen=set();files={};html=None
    with tarfile.open(fileobj=io.BytesIO(safe(a.tar.resolve())),mode='r:')as z:
        for m in z:
            if m.name=='.':need(not seen and m.isdir(),'sole root dir');seen.add('.');continue
            need(m.name.startswith('./'),'canonical relative tar name');n=m.name[2:].rstrip('/')
            need(n and not n.startswith('/')and '\\'not in n and '\0'not in n and all(x not in ('','.','..')for x in n.split('/'))and n.casefold() not in seen and (m.isdir()or m.isreg()),'safe unique regular tar member '+n)
            seen.add(n.casefold())
            if m.isdir():continue
            r=z.extractfile(m);need(r is not None,'regular tar file');data=r.read();need(len(data)==m.size,'tar extent');files[n]=pair(data)
            if n=='studio/index.html':html=data
    manifest=(json.dumps(files,sort_keys=True,indent=2)+'\n').encode()
    need(len(files)==37 and sum(x['bytes']for x in files.values())==4401984 and H(manifest)==MANIFEST_SHA,'exact previously accepted 37 deployed file manifest')
    need(html is not None and pair(html)=={k:old['studio'][k]for k in ('bytes','sha256')},'original exact HTML')
    bb=safe(a.binding.resolve());binding=strict(bb)
    need(pair(bb)==dict(bytes=old['studio']['bindingBytes'],sha256=old['studio']['bindingSha256']),'exact original binding bytes')
    need((binding['schema'],binding['kind'],binding['mode'])==('tria-build-input-binding-v1','studio','fresh_build')and binding['outputs']=={'dist/Tria-Studio.html':H(html)},'binding actual output')
    sys.path.insert(0,str(b/'scripts'));from artifact_inputs import input_snapshot
    names={n.decode()for n in git(b,'ls-tree','-r','--name-only','-z','HEAD').split(b'\0')if n};snap=input_snapshot(b,names,'studio')
    need(snap==binding['inputs'] and len(snap['files'])==old['studio']['inputCount'] and snap['sha256']==old['studio']['inputSha256'] and all(H(tracked(b,n))==h for n,h in snap['files'].items()),'exact full accepted Studio closure')
    need(binding['embedded_wasm_sha256']==old['studio']['embeddedWasmSha256'],'binding actual old WASM digest')
    wasm=verified_wasm(html,old['studio']['embeddedWasmSha256'])
    built={**pair(html),'bindingBytes':len(bb),'bindingSha256':H(bb),'embeddedWasmSha256':H(wasm),'inputCount':len(snap['files']),'inputSha256':snap['sha256']}
    need(built==old['studio'],'exact original built source join')
    out=a.output.resolve();need(not out.exists(),'new producer output');(out/'pages/studio').mkdir(parents=True)
    (out/'pages/studio/index.html').write_bytes(html);(out/'studio-pages.build.json').write_bytes(bb);(out/'deploy-manifest.json').write_bytes(manifest)
    rec=dict(schema='tria-r102-studio-shared-old-input-v2',host=host,build=build,runner=run,built=built,originalArtifacts=old['originalArtifacts'],priorManifest=pair(manifest),originalCompile=old['compileOrigin'],originalOuterRehashed=False,noBuild=True,outputFiles={'pages/studio/index.html':pair(html),'studio-pages.build.json':pair(bb),'deploy-manifest.json':pair(manifest)})
    (out/'input-receipt.json').write_text(json.dumps(rec,sort_keys=True,indent=2)+'\n')
    print(json.dumps(rec,sort_keys=True))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('test-source','build-source','tar','binding','output'):p.add_argument('--'+k,type=Path,required=True)
    producer(p.parse_args())
