#!/usr/bin/env python3
"""Consume the ONE fresh shared Web package; no build, install or provider fetch.

Requires exact external producer pinned candidate tree/TAR SHA, installed package,
actual OLD V2 strict receipt, and both frozen V2 test scripts in candidate source.
Always seals local evidence, including any actual browser/guard failure.
"""
import argparse, hashlib, io, json, os, pathlib, re, subprocess, sys, tarfile, traceback
B='d2ce05970fe1e72fd85031e0190c756adf1bfb98'
B_TREE='4714661f803ed381b5c853979b78e7e261266b55'
OLD='0a9aa56f877f5ce6039bee48e470db6be0037032660f5f88ed7128efca520bb0'
PRODUCT='5ba3cd583cb8d7c2211a49b17074c289c2360b74e2f91c834f9adef762587284'
PINS={
 'packages/tria-web/src/gpu.ts':'8e2b23e2007c925abd87ae8858646b375258093e5910ac3a47da9e15be40a20a',
 'scripts/verify-r109-webgl2-restore-generation-browser.cjs':'049489c376168fed0a66bb253fc6031f5dc0d169e138e13143f7964a6b059c11',
 'scripts/verify-r109-webgl2-restore-generation-browser.py':'06fb58b7ae175499fa944bf1722ff397de24c2f6301ffa8230bb6a17e18e287e',
 'scripts/browser-launch.cjs':'120ff7b2688b40ab3b24ea1af6427461ce0b47246a4aa969fbc98a8e1cbb9eeb',
 'scripts/studio-gpu-fence.cjs':'2f3fa06106e9f72c12f1d9fa8c752db1b93424c6b60683468ec35b33345a1b97'
}
OLD_CANONICAL='afd4d813393c0f05bc9677231a02506fd3be727a4c2a1cd378e21b547f4884b4'
OLD_DIST='e73869b368a5e816083a4bd1094526bed07e0bfca8517dda765980b55777eb76'
def require(x,msg):
    if not x:raise ValueError(msg)
def H(b):return hashlib.sha256(b).hexdigest()
def M(b):return {'bytes':len(b),'sha256':H(b)}
def read(p):
    require(p.is_file() and not p.is_symlink(),'regular file required: '+str(p));return p.read_bytes()
def write(p,b):
    with p.open('xb') as f:f.write(b)
def J(b):
    def unique(pairs):
        d={}
        for k,v in pairs:
            require(k not in d,'duplicate JSON '+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique)
def emit(p,x):write(p,(json.dumps(x,sort_keys=True,indent=2)+'\n').encode())
def safe(n):
    p=pathlib.PurePosixPath(n)
    require(bool(n) and not n.startswith('/') and '\\' not in n and ':'not in n and p.as_posix()==n and all(x not in ('','.','..') for x in n.split('/')),'unsafe TAR member '+repr(n))
    return n
def digest_tree(root):
    d={}
    for p in sorted(root.rglob('*')):
        require(not p.is_symlink(),'symlink evidence/package member '+str(p))
        if p.is_file():d[str(p.relative_to(root))]=M(read(p))
        else:require(p.is_dir(),'unexpected filesystem member')
    return d
def run(a,o):
    repo=a.source.resolve();package=a.installed.resolve()
    def git(*x):return subprocess.check_output(['git','-C',str(repo),*x],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
    commit,tree=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    parents=git('rev-list','--parents','-n','1','HEAD').decode().split()[1:]
    require(tree==a.expected_tree and parents==[B] and git('rev-parse',B+'^{tree}').decode().strip()==B_TREE,'candidate must be exact direct B tree, not OLD/other branch')
    require(re.fullmatch('[a-f0-9]{40}',tree) and tree!=B_TREE,'candidate tree')
    status=git('status','--porcelain','--untracked-files=no').decode().splitlines()
    # A shared Web producer may have regenerated tracked WASM output. Its
    # build binding is separately validated. No other tracked mutation allowed.
    require(all(re.fullmatch(r' [M] packages/tria-web/wasm/[^\r\n]+',s) for s in status),'unexpected source mutation after candidate build: '+str(status))
    src={}
    for name,expected in PINS.items():
        b=read(repo/name);require(b==git('show','HEAD:'+name) and H(b)==expected,'literal frozen candidate/test file '+name);src[name]=M(b)
    oldb=read(a.old_receipt.resolve());require(H(oldb)==OLD,'exact actual OLD strict receipt');old=J(oldb)
    require(old['schema']=='tria-r109-genuine-v2-actual-old-independent-strict-v1' and old['run']==53123204379 and old['job']['id']==164502915530 and old['artifact']['id']==18394742318 and old['runnerExit']==1 and old['providerSuccess'] and not old['desiredClaim'] and not old['physicalClaim'],'actual OLD expected red receipt scope')
    require(old['actualFrames']==9 and old['trustedEvents']==10 and old['canonicalTar']['sha256']==OLD_CANONICAL,'exact OLD proof')
    for i,c in enumerate(old['cases']):
        require(c['status']==('STALE_FALSE_READY' if i<2 else 'ORDINARY_READY'),'actual OLD case')
        require(([q['codes']for q in c['oldDisposal']]==[[1282,0]])==(i<2),'exact OLD stale disposal diagnostic')
    write(o/'old-v2-strict-reference.json',oldb)
    tar=read(a.canonical.resolve());require(re.fullmatch('[a-f0-9]{64}',a.canonical_sha) and H(tar)==a.canonical_sha and H(tar)!=OLD_CANONICAL,'fresh canonical TAR is not the OLD package')
    members={}
    with tarfile.open(fileobj=io.BytesIO(tar),mode='r:gz')as t:
        for i in t:
            require(i.isfile() and i.name.startswith('package/') and not i.linkname and not i.pax_headers,'canonical member type')
            n=safe(i.name.removeprefix('package/'));require(n not in members,'duplicate canonical member')
            f=t.extractfile(i);require(f is not None,'canonical member content');b=f.read()
            require(len(b)==i.size and b==read(package/n),'installed exact canonical bytes '+n)
            members[n]=M(b)
    require(len(members)==70 and members==digest_tree(package),'exact 70 installed canonical files')
    require(members['src/gpu.ts']==src['packages/tria-web/src/gpu.ts'] and members['dist/gpu.js']['sha256']!=OLD_DIST,'exact patched installed source and non-OLD emitted JS')
    emit(o/'fresh-canonical-join.json',members)
    # The root producer owns fresh dual-WASM source/build binding and overall
    # package acceptance; this runner explicitly consumes, never rebuilds.
    source_receipt={'schema':'tria-r109-webgl2-new-consumer-input-v1','source':{'commit':commit,'tree':tree,'parents':parents,'generatedTrackedStatus':status},'productPatchSha256':PRODUCT,'literalSources':src,'canonical':M(tar),'canonicalMembers':70,'oldReference':M(oldb),'isFreshCanonicalNotOld':True,'sharedProducerBuildBindingRequiredSeparate':True}
    emit(o/'source-origin.json',source_receipt)
    env={**os.environ,'TRIA_SDK_FEATURE_BACKEND':'webgl2','TRIA_PACKAGE_DIR':str(package),'TRIA_R109_GL2_BROWSER_EVIDENCE_DIR':str(o/'genuine-webgl2')}
    env.pop('CHROME_BIN',None);env.pop('TRIA_CHROMIUM_PROFILE',None)
    if a.node_path is not None:env['NODE_PATH']=str(a.node_path.resolve())
    # No implicit installs and no browser substitution.
    cmd=['node','-e',"const x=require('playwright/package.json').version; if(x!=='1.62.1')process.exit(1); console.log(x)"]
    dependency=subprocess.run(cmd,cwd=repo,env=env,capture_output=True,timeout=30)
    write(o/'playwright-version.stdout',dependency.stdout);write(o/'playwright-version.stderr',dependency.stderr)
    require(dependency.returncode==0 and dependency.stdout==b'1.62.1\n' and not dependency.stderr,'pinned actual browser dependency')
    browser_script=repo/'scripts/verify-r109-webgl2-restore-generation-browser.cjs'
    with (o/'browser.stdout').open('xb') as out,(o/'browser.stderr').open('xb')as err:
        try:rc=subprocess.run(['node',str(browser_script)],cwd=repo,env=env,stdout=out,stderr=err,timeout=900).returncode
        except subprocess.TimeoutExpired:rc=124
    write(o/'browser.exit',f'{rc}\n'.encode())
    # Refuse incomplete, OLD red, timeout or any unexpected browser output.
    require(rc==0 and (o/'browser.stderr').stat().st_size==0,'genuine desired browser not clean: actual exit '+str(rc))
    browser_report=J(read(o/'genuine-webgl2/report.json'))
    require(browser_report['browser']=='151.0.7922.34' and browser_report['status']=='OBSERVED_CORRECTED' and browser_report['exit']==0,'exact software Chromium and desired result')
    argv=[sys.executable,'-B',str(repo/'scripts/verify-r109-webgl2-restore-generation-browser.py'),'--evidence',str(o/'genuine-webgl2'),'--package',str(package),'--expect','desired','--runner-exit','0']
    verification=subprocess.run(argv,capture_output=True,timeout=90)
    write(o/'guard.stdout',verification.stdout);write(o/'guard.stderr',verification.stderr);write(o/'guard.exit',f'{verification.returncode}\n'.encode())
    require(verification.returncode==0 and not verification.stderr,'frozen V2 desired guard failed')
    guard=J(verification.stdout)
    require(guard['schema']=='tria-r109-genuine-gl2-generation-guard-v2' and guard['mode']=='desired' and (guard['cases'],guard['actualFrames'],guard['trustedEvents'],guard['rawFiles'])==(3,9,10,40),'exact desired guard receipt')
    newrows=browser_report['cases'];require([c['case']for c in newrows]==[c['case']for c in old['cases']],'same OLD/NEW case identities')
    comparisons=[]
    for i,(n,oldcase)in enumerate(zip(newrows,old['cases'])):
        require(n['status']==('STALE_REJECTED_FRESH_RECOVERY' if i<2 else 'ORDINARY_READY') and n['controlsPass'] and n['barrierObserved'],'corrected same owner')
        require(n['oldDisposalOnlyDiagnostic'] is None and all(not x['oldDisposal'] and (x['codes'] is None if x['nativeLost'] else x['codes']==[0]) for x in n['final']['glErrorProbes']),'every live desired probe clean; no OLD exception')
        frames=[]
        for ix,(newframe,oldframe)in enumerate(zip(n['frames'],oldcase['actualFrames'])):
            require(newframe['name']==['initial','recovered','fresh-reference'][ix],'actual frame order')
            frame={}
            for k,suffix in [('cpu','-cpu.rgba'),('gpu','-gpu.rgba'),('scene','.scene.json')]:
                b=read(o/'genuine-webgl2'/n['case']/(newframe['name']+suffix));actual=M(b)
                require(actual==oldframe[k] and actual=={x:newframe[k][x]for x in ['bytes','sha256']},'actual OLD↔NEW raw identity '+n['case']+' '+k)
                frame[k]=actual
            frames.append(frame)
        require(len(frames)==3,'three actual frames per case')
        comparisons.append({'case':n['case'],'status':n['status'],'exactOldNewRaw':frames})
    emit(o/'independent-new-receipt.json',{'schema':'tria-r109-genuine-webgl2-new-consumer-independent-v1','status':'PASS','source':source_receipt,'frozenGuard':guard,'actualOldNewComparisons':comparisons,'exactActualRawPairs':27,'actualFrames':9,'trustedEvents':10,'cleanDesiredSameOwner':True,'oldExceptionUsed':False,'physicalClaim':False})
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ['source','canonical','installed','old-receipt','out']:p.add_argument('--'+n,type=pathlib.Path,required=True)
    p.add_argument('--expected-tree',required=True);p.add_argument('--canonical-sha',required=True);p.add_argument('--node-path',type=pathlib.Path)
    a=p.parse_args();o=a.out.resolve();o.mkdir()
    rc=1
    try:
        run(a,o);rc=0
    except Exception:
        write(o/'gate-error.txt',traceback.format_exc().encode())
        print((o/'gate-error.txt').read_text(),file=sys.stderr)
    finally:
        write(o/'gate.exit',f'{rc}\n'.encode())
        # Always seal even incomplete actual runs; no gate result substituted.
        m=digest_tree(o)
        write(o/'SHA256SUMS',''.join(f"{d['sha256']}  ./{name}\n" for name,d in m.items()).encode())
    return rc
if __name__=='__main__':sys.exit(main())
