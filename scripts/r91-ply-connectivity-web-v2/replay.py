#!/usr/bin/env python3
"""R91 V2 PLY scoped supplemental verifier: one immutable prior actual, zero new runtime."""
import argparse,hashlib,json,os,runpy,subprocess,sys
from pathlib import Path,PurePosixPath
HERE=Path('scripts/r91-ply-connectivity-web-v2');OLD=Path('scripts/r91-ply-connectivity-corrected')
PREFIX='dist/r91-combined-fresh-web/';GP='packages/tria-web/wasm/'
H=lambda b:hashlib.sha256(b).hexdigest();M=lambda b:dict(bytes=len(b),sha256=H(b));J=lambda v:(json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def need(v,m):
    if not v:raise ValueError(m)
def L(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,'duplicate JSON '+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def mm(d):return {n:M(b)for n,b in sorted(d.items())}
def safe(n):
    q=PurePosixPath(n);need(not q.is_absolute()and q.as_posix()==n and '\\'not in n and all(x not in ('','.','..')for x in n.split('/')),'safe raw path '+n)
def files(p):
    need(p.is_dir()and not p.is_symlink()and p.resolve()==p,'exact regular directory')
    d={}
    for x in p.rglob('*'):
        need(not x.is_symlink()and x.resolve()==x,'exact regular raw file')
        if x.is_file():n=x.relative_to(p).as_posix();safe(n);d[n]=x.read_bytes()
        else:need(x.is_dir(),'regular directory only')
    need(len(d)==len({n.casefold()for n in d}),'distinct source members')
    return d
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def replay(r,e,origin,node,setup):
    pins=L((r/HERE/'pins.json').read_bytes());need(pins['schema']=='R91 PLY V2 pure supplementary actual rejoin only; original failed hosted observation retained','exact bounded supplemental scope')
    for n,v in pins['originalSourceFiles'].items():
        b=(r/n).read_bytes();need(M(b)==v and b==git(r,'show','HEAD:'+n),'original V1 witness literal unchanged '+n)
    need(M((r/HERE/'projected-proof.py').read_bytes())==pins['projectedProof'],'exact independently reviewed helper projection')
    q=runpy.run_path(str(r/HERE/'projected-proof.py'),run_name='R91_PLY_V2_pure_projection');source=q['source'](r,True)
    need(source['head']!=pins['v1']['helper']and source['normalized']['commit']==pins['normalized']['commit']and source['normalized']['tree']==pins['normalized']['tree'],'exact distinct V2 helper sole prior normalized unchanged')
    raw=files(origin);need(len(raw)==99 and mm(raw)==pins['originalMembers'],'literal all99 original V1 combined Web payloads')
    old_partial={n[len(PREFIX+'ply-connectivity/'):]:b for n,b in raw.items()if n.startswith(PREFIX+'ply-connectivity/')}
    need(set(old_partial)=={'source-pin.json','failure.json','manifest.json'}and L(old_partial['failure.json'])==dict(classification='inconclusive',error='all6 current spec reporter names',type='ValueError')and L(old_partial['manifest.json'])==dict(lane='web',files=mm({n:b for n,b in old_partial.items()if n!='manifest.json'}))and PREFIX+'strict-receipt.json'not in raw,'literal original failure, missing owner join and strict not run')
    expected_v1=source|{'head':pins['v1']['helper'],'tree':pins['v1']['tree']}
    need(L(old_partial['source-pin.json'])==expected_v1 and mm(old_partial)==pins['v1Partial'],'exact original hosted V1 direct source plus generated checkout')
    need(files(e/'prior-v1-ply-failure')==old_partial,'preserve original three partial files at separate explicit path')
    for n,b in raw.items():
        if n.startswith(PREFIX+'ply-connectivity/'):continue
        if n.startswith(PREFIX):need((e/n.removeprefix(PREFIX)).read_bytes()==b,'one exact prior producer raw reused '+n)
        elif n.startswith(GP):need((r/n).read_bytes()==b,'exact actual previous compiled native WASM bytes '+n)
        else:raise ValueError('unexpected original member '+n)
    need(len(source['checkoutStatus'])==10 and set(source['checkoutStatus'])=={' M '+n for n in raw if n.startswith(GP)},'exact ten inherited actual generated mutations, no new compile')
    # Re-run only pure archived raw comparison, never old/current Node, compiler, install or package commands.
    original=runpy.run_path(str(r/OLD/'proof.py'),run_name='R91_PLY_original_failure_pure')
    try:original['current_web'](r,e,node,setup)
    except ValueError as ex:need(str(ex)=='all6 current spec reporter names','original exact failure still reproduces')
    else:raise ValueError('original hosted reporter must remain failed')
    v=q['current_web'](r,e,node,setup);join=J(v)
    need(M(join)==pins['independentDerivedJoin']and v['sourceSpecProjection']['original']==v['sourceSpecProjection']['inverse']==pins['sourceLog']and v['rawRowsSha256']==pins['rawRowsSha256'],'literal independently admitted supplemental current raw witness')
    provenance=dict(scope='exact R91 V2 hosted pure supplementary PLY rejoin; V1 actual original failure retained',v1=pins['v1'],v1IndependentActual=pins['independentActual'],v1OriginalMembers=99,v1OriginalPartial=mm(old_partial),v1ObserverFailed=True,v1GlobalStrictNotRun=True,v1MandatoryOwnerJoinFailed=True,originalExactFailureReproduced=True,actualV1SourceSDKRuntimeReused=True,actualV1CanonicalInstalledRuntimeReused=True,actualV1GeneratedBytesReused=True,priorNativeAlreadyAccepted=True,derivedOwnerJoin=M(join),allExact=True,newSourceSdkRuntime=False,newCompiler=False,newWasmBuild=False,newPack=False,newInstall=False,newBrowserRuntime=False,newNativeRuntime=False)
    return {'source-pin.json':J(source),'ply-connectivity-join.json':join,'supplemental-origin.json':J(provenance)}
def main():
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['run','verify'])
    for n in ('repo','evidence','v1-original','old-node','old-setup'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();r,e,v1,node,setup=(v.resolve()for v in (a.repo,a.evidence,a.v1_original,a.old_node,a.old_setup));o=e/'ply-connectivity'
    if a.mode=='run':
        need(not o.exists(),'fresh separately derived owner receipt; never overwrite V1 original')
        o.mkdir()
        try:
            rows=replay(r,e,v1,node,setup)
            for n,b in rows.items():(o/n).write_bytes(b)
        except Exception as ex:
            (o/'failure.json').write_bytes(J(dict(classification='inconclusive',error=str(ex),type=type(ex).__name__)));raise
        finally:(o/'manifest.json').write_bytes(J(dict(lane='web-v2-supplemental',files=mm({n:b for n,b in files(o).items()if n!='manifest.json'}))))
        print('R91 PLY V2 PURE supplemental observer PASS; V1 actual raw and original failure retained')
    else:
        rows=replay(r,e,v1,node,setup);want=rows|{'manifest.json':J(dict(lane='web-v2-supplemental',files=mm(rows)))}
        need(files(o)==want,'every exact supplemental owner member and prior original bytes')
        print('R91 PLY V2 PURE supplemental hard join PASS 4 members; no new runtime')
if __name__=='__main__':main()
