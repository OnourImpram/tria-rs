#!/usr/bin/env python3
"""Partition-only strict R102 verification; all scenario/raw checks are frozen original guard functions."""
import argparse,json,runpy,re
from pathlib import Path
folder=Path(__file__).resolve().parent
v=runpy.run_path(str(folder/'verify-source.py'))
need,pair,safe,strict,tracked,H=(v[n]for n in ('need','pair','safe','strict','tracked','H'))
FILES=('browser.cjs','verify.py','prepare-input.py','join.py','verify-source.py','test-regex.py','README.md')
MANIFEST_SHA='dc3f17a5c4b6088304a0f65b74c8cf0f49db0f95fbe284b60b858193d42e9a30'
def verify(a):
    vname=a.view;row=next(x for x in v['VIEWS']if x[0]==vname);_,w,h=row
    rb=safe(a.raw.resolve());d=strict(rb)
    need(d['schema']=='tria-r102-studio-legacy-import-split-v2'and d['targetPassed']is False and d['playwright']=='1.62.1'and d['signals']==dict(errors=[],external=[],http=[]),'actual completed strict old partition')
    need(safe(a.runner_exit.resolve())==b'1\n'and safe(a.runner_stderr.resolve())==b'','specific old target red; no setup failure')
    # Unchanged original verifier joins exact accepted product, exact current
    # host direct parent, expected actual runner, full 336 closure, binding,
    # HTML & embedded WASM, immutable fixtures; no provenance weakening.
    s,wires=v['provenance'](a,d,False)
    need(s['job']=='studio-'+vname,'exact distinct hosted lane job')
    t=a.test_source.resolve();p=a.pages.resolve();source=(p.parent/'input-receipt.json').resolve();producer=safe(source);pr=strict(producer)
    old=strict(tracked(t,v['BASE']+'old-baseline.json'))
    need(pr['schema']=='tria-r102-studio-shared-old-input-v2'and pr['host']==dict(commit=s['commit'],tree=s['tree'])and pr['build']==old['source'] and pr['built']==old['studio']==s['built'],'shared producer exact old origin')
    need(pr['runner']==dict(runId=s['runId'],attempt=s['attempt'],job='studio-input')and pr['originalArtifacts']==old['originalArtifacts']and pr['originalCompile']==old['compileOrigin']and pr['originalOuterRehashed']is False and pr['noBuild']is True,'same real producer, exact accepted input origin')
    manifest=safe((p.parent/'deploy-manifest.json').resolve());need(H(manifest)==MANIFEST_SHA and pr['priorManifest']==pair(manifest),'exact previously accepted deploy manifest')
    need(pr['outputFiles']=={'pages/studio/index.html':pair(safe(p/'studio/index.html')),'studio-pages.build.json':pair(safe(a.binding.resolve())),'deploy-manifest.json':pair(manifest)},'actual shared input bytes')
    pins={v['BASE']+'split-v2/'+f:pair(tracked(t,v['BASE']+'split-v2/'+f))for f in FILES}
    need(d['partition']==dict(view=vname,w=w,h=h,sourceFiles=pins,producer=pair(producer)),'versioned partition source pins')
    # Direct full-file proof: only the main() orchestration is different.
    frozen=tracked(t,v['BASE']+'browser.cjs');partition=tracked(t,v['BASE']+'split-v2/browser.cjs')
    need(H(frozen)=='ee9476b69f441323be46ae7c8a3a42ea1d101d9d601594d295a5b195bf14b065' and frozen.split(b'async function main(){',1)[0]==partition.split(b'async function main(){',1)[0],'literal unchanged scenario, helpers and provenance code')
    frozen_guard=tracked(t,v['BASE']+'verify.py');versioned_guard=tracked(t,v['BASE']+'split-v2/verify-source.py')
    bad=rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)\)"
    good=rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)"
    need(H(frozen_guard)=='8a05f17f4b637655d5263cb73220ba97b1cbb6afd506fa1d964dd05283332553' and frozen_guard.count(bad)==1 and frozen_guard.replace(bad,good)==versioned_guard,'exact frozen raw/source guard with sole WASM prefix matcher correction')

    need(len(d['lanes'])==len(d['noJs'])==1,'one complete partition, not reduced scenario set')
    e=a.evidence.resolve();need(e.is_dir()and not e.is_symlink(),'safe raw evidence root')
    seen=set();lane=v['actual_lane'](d['lanes'][0],e,vname,w,h,False,wires,seen)
    n=d['noJs'][0];need(n['count']==[1,1,1,1]and n['hidden']==[True]*4 and isinstance(n['script'],str)and bool(n['script']),'same frozen no-JS control')
    need(len(seen)==196 and seen=={x.name for x in e.iterdir()}and all(x.is_file()and not x.is_symlink()for x in e.iterdir()),'exact complete single-lane raw files')
    need(lane['rows']==35 and lane['oldRedCount']==4 and lane['fixedCount']==0 and lane['actualChooserCount']==17 and len(lane['healthyRetained'])==7,'complete unmodified lane outcome')
    return dict(schema='tria-r102-studio-legacy-import-split-receipt-v2',classification='observed_valid_late_legacy_replacement_erased_intervening_transaction',result='old-partition',actualRunnerExit=1,actualTargetPassed=False,raw=pair(rb),rawFiles=196,source=s,partition=d['partition'],lane=lane,noJs=1,hdrPolicy='in_place_extension_and_magic_retained')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--view',choices=('desktop','mobile'),required=True)
    for k in ('raw','runner-exit','runner-stderr','test-source','build-source','pages','binding','origin','expected-host','evidence'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--expected-origin-sha',required=True)
    print(json.dumps(verify(p.parse_args()),sort_keys=True,indent=2))
