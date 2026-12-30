#!/usr/bin/env python3
"""R99 Web V2 branch-only current proof. V1 failed whole and old actual remain immutable."""
import argparse, hashlib, io, json, re, runpy, sys, tarfile
from pathlib import Path, PurePosixPath

O='scripts/r99-static-branch-glb-web-v2'
ORIG='scripts/r99-static-branch-glb-corrected'
V1='cc209b00adf96bc1c4e0b9d8a8f8db138bfc0e2d'
V1T='dacc864d9077902f1788f778b2bea8fd0eff9219'
NORM='916587ac3300eec4c49d3545fce81a18abf43c7e'
NORMT='60ae356d5767b4daca8448a2b410e373cda1d6ad'
OLD_PROOF=dict(bytes=25165,sha256='074a43999de43c9474fbf32da0aab15cabb3c5464ced451bbefc7e4941582d96')
OLD_PINS=dict(bytes=203944,sha256='3363051cdd7be8accdf412577eb8be632ad2f30659360cb365fa1ce061bc879e')
PRIOR=dict(bytes=46834,sha256='ed02be812112828f90434d5816b9b4690614dee0d3d066118ea50503e7a92eeb')
JS='r99-static-branch-glb.test.mjs'
TS='r99-static-branch-glb.types.ts'
ENGINE='packages/tria-web/src/engine.ts'
SUPPLEMENT='packages/tria-web/test/r99-hierarchy-translation-consistency.test.mjs'
E1='dist/r99-combined-fresh-web/'
COUNTS=dict(source=983,installed=615,tap=81,strict=70,package=70)
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
DIG=lambda v:H(json.dumps(v,sort_keys=True,separators=(',',':')).encode())
def need(ok,msg):
    if not ok:raise ValueError(msg)
def prior(r,q):
    raw=(r/O/'prior-v1-actual.json').read_bytes()
    need(M(raw)==PRIOR,'exact independently admitted original failed V1 partial')
    d=q['load'](raw)
    need(d['allExact'] and d['archive']==dict(bytes=6954315,sha256='8a0f020e62dbf5a805baeda8daf68e598e67bacdc9fee184a33048de6e3c7a62')
         and d['providerLog']==dict(bytes=6937314,sha256='98cc5ebecb791e834da98e2ed253b4833b8f709bdd0e828ec9586f959b8d0e31')
         and [d[k]for k in ('run','job','artifact','rawMembers','sourceTests','sourcePassed','sourceFailed','sourceWholeExit','assetSourceActualPassed')]==[52731904390,163203269108,18232404320,51,979,977,2,1,8]
         and d['sourceHead']==V1 and d['sourceTree']==V1T and d['normalized']==NORM and d['sourcePins']==OLD_PINS
         and d['originalWholeFailureRetained'] and d['assetSourceWholeNotRelabeled']
         and d['canonicalReportAbsent'] and d['assetHardJoinFailed'] and d['assetOwnerObserverSkipped']
         and not d['assetInstalledActual'] and not d['assetFocusedSourceStrictActual'],
         'exact original V1 source scope, missing current installed/strict, original whole failure')
    return d
def proof_module(r):
    f=r/ORIG/'proof.py'
    need(M(f.read_bytes())==OLD_PROOF,'unchanged historical owner proof')
    q=runpy.run_path(str(f),run_name='r99_branch_v1_historical_pure')
    need(f.read_bytes()==q['direct'](r,V1,ORIG+'/proof.py'),'literal historical helper source')
    return q
def source(r,q,d,hydrated=True):
    p=q['rd'](r/O/'source-pins.json');oldbytes=(r/ORIG/'source-pins.json').read_bytes()
    need(M(oldbytes)==OLD_PINS and oldbytes==q['direct'](r,V1,ORIG+'/source-pins.json'),'literal original source pin map')
    old=q['load'](oldbytes)
    need(p['bound'] and p['originalHelper']==V1 and p['originalHelperTree']==V1T
         and p['normalized']==NORM and p['normalizedTree']==NORMT and p['originalPins']==OLD_PINS
         and p['priorV1Actual']==PRIOR and p['counts']==COUNTS,'exact V2 source binding contract')
    effective,et=p['effective'],p['effectiveTree']
    head,tree=q['git'](r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    q['identity'](r,head,tree,[effective]);q['identity'](r,effective,et,[NORM]);q['identity'](r,V1,V1T,[NORM])
    ch=old['chain']
    need(ch[0]==[NORM,NORMT]and len(old['current'])==1197 and len(old['generated'])==10,'original immutable normalized closure')
    for i,(c,t)in enumerate(ch):q['identity'](r,c,t,[ch[i+1][0]]if i+1<len(ch)else old['acceptedMainParents'])
    need(set(p['changed'])=={ENGINE} and set(p['added'])=={SUPPLEMENT}
         and q['git'](r,'diff','--name-status',NORM,effective).decode().splitlines()==['M\t'+ENGINE,'A\t'+SUPPLEMENT],
         'only approved TS implementation and one supplemental fixture')
    current=dict(old['current'])
    for n,v in p['changed'].items():
        need(v['before']==current[n] and v['before']!=v['after'],'exact approved changed selected row')
        current[n]=v['after']
    need(not (set(p['added'])&set(current)),'only newly approved fixture')
    current.update(p['added']);need(len(current)==1198 and DIG(current)==p['currentMapSha256'],'complete 1198 effective selected closure')
    for n,v in old['current'].items():need(M(q['direct'](r,V1,n))==v==M(q['direct'](r,NORM,n)),'exact original selected row '+n)
    for n,v in current.items():
        b=(r/n).read_bytes()
        need(M(b)==v and b==q['direct'](r,effective,n)==q['direct'](r,head,n),'effective literal selected row '+n)
    for n,v in old['rootEvidence'].items():need(M(q['direct'](r,V1,n))==v,'original immutable root evidence '+n)
    history={ORIG+'/proof.py':OLD_PROOF,ORIG+'/source-pins.json':OLD_PINS,
             **{ORIG+'/'+n:v for n,v in old['historicalFiles'].items()},
             q['LEDGER']:old['rootEvidence'][q['LEDGER']]}
    need(p['literalHistoricalFiles']==history,'exact necessary archived owner/root ledger set')
    for n,v in history.items():
        b=(r/n).read_bytes()
        need(M(b)==v and b==q['direct'](r,V1,n)==q['direct'](r,head,n),'literal archived helper '+n)
    for n,v in p['rootV2Evidence'].items():
        b=(r/n).read_bytes();need(M(b)==v and b==q['direct'](r,head,n),'exact V2 root evidence '+n)
    need(p['generatedActual']==d['generated']and set(p['generatedActual'])==set(old['generated']),'carried actual ten generated map')
    if hydrated:
        for n,v in d['generated'].items():need(M((r/n).read_bytes())==v,'literal original actual generated '+n)
        need(set(q['git'](r,'diff','--name-only','HEAD').decode().splitlines())==set(d['generated']),
             'only exact ten tracked generated carried during actual V2')
    else:
        for n,v in old['generated'].items():
            b=(r/n).read_bytes();need(M(b)==v and b==q['direct'](r,effective,n)==q['direct'](r,head,n),'untouched tracked generated parent '+n)
        need(not q['git'](r,'status','--porcelain','--untracked-files=all'),'clean V2 source before hydration')
    need(not q['git'](r,'ls-files','--others','--exclude-standard'),'no unrelated untracked source')
    return dict(allExact=True,head=head,tree=tree,effective=effective,effectiveTree=et,normalized=NORM,normalizedTree=NORMT,
                originalFailedHelper=V1,originalFailedHelperTree=V1T,originalSourcePins=OLD_PINS,
                sourcePins=M((r/O/'source-pins.json').read_bytes()),currentSourceCount=len(current),
                currentMapSha256=DIG(current),changed=p['changed'],added=p['added'],
                originalWebV1WholeFailureRetained=True,generatedTenCarriedExact=hydrated,
                rootV2Evidence=p['rootV2Evidence'],literalHistoricalFiles=history)
def statuses(s,total,passed,failed):
    lines=s.splitlines()
    for k,v in (('tests',total),('suites',0),('pass',passed),('fail',failed),('cancelled',0),('skipped',0),('todo',0)):
        need([l for l in lines if l.startswith('ℹ '+k+' ')]==['ℹ '+k+' '+str(v)],'exact actual complete source summary '+k)
    initial=lines[:lines.index('ℹ tests '+str(total))]
    rows=[(m[1],m[2])for l in initial if(m:=re.fullmatch(r'^[ \t]*(✔|✖) (.+?) \([0-9.eE+-]+ms\)$',l))]
    need(len(rows)==total and len([x for x in rows if x[0]=='✔'])==passed and len([x for x in rows if x[0]=='✖'])==failed,
         'literal full actual named source statuses')
    return rows
def payloads(s,reporter):
    prefix='# 'if reporter=='tap'else''
    out=[]
    for tag,n in (('R99_BRANCH_WEB',8),('R99_BRANCH_WEB_BYTES',25)):
        stem=prefix+tag+' ';a=[l.removeprefix(stem)for l in s.splitlines()if l.startswith(stem)]
        need(len(a)==n,'exact bounded literal own reporter payload count '+tag)
        out.append(a)
    return out
def blocks(s):
    b=re.findall(r'(?ms)^TAP version 13\n.*?^# duration_ms [^\n]+\n',s)
    need(s.splitlines().count('TAP version 13')==len(b),'no unclosed or missing TAP block')
    return b
def old_v1(r,q,g,d,path):
    f=q['files'](path)
    need(len(f)==51 and {n:M(b)for n,b in f.items()}=={n:{k:v[k]for k in ('bytes','sha256')}for n,v in d['members'].items()},
         'all 51 literal original expanded V1 artifact members, prior ZIP CRC sealed independently')
    for n,v in d['actualProcessExits'].items():
        need(f[E1+n+'.exit']==(str(v['actualExit'])+'\n').encode()and f[E1+n+'-tee.exit']==(str(v['teeExit'])+'\n').encode(),
             'preserved actual V1 producer statuses '+n)
    sdk=f[E1+'sdk.log'].decode();npm=f[E1+'npm-consumer.log'].decode()
    named=statuses(sdk,979,977,2)
    need([n for x,n in named if x=='✖']==d['sourceFailureTitles'] and
         [list(x)for x in named if x[1]in g['TITLES']]==d['sourceNamedActualPositive']==[['✔',n]for n in g['TITLES']]
         and DIG([n for _,n in named])==d['originalSourceNamedSha256'],'genuine original whole failure and scoped asset eight actual positives')
    # The V1 global exit really was 1. Use only the independent literal marker
    # decoder here, never replace the original exit with an invented success.
    a=g['web_logical'](sdk,'spec');p=payloads(sdk,'spec');obs=d['sourceAssetObservation']
    need(a['markers']==obs['markers']and a['physicalRows']==25 and DIG(a['rawGroups'])==obs['rawGroupsCanonicalSha256']
         and a['markerRowsSha256']==obs['markerRowsSha256']
         and H('\n'.join(p[0]).encode())==obs['rawMarkerSha256']=='4740a025fbab9d666cddc744f52c449b3389cce64060c36a9a136fa819670e8e'
         and H('\n'.join(p[1]).encode())==obs['rawPhysicalMarkerSha256']=='20693f55ed29495baefb1e0d1879f3f692e16941f9d405d69961cf6164776f65',
         'original actual 8 logical and 25 physical decode, literal payload hashes')
    b=blocks(npm);ml=npm.splitlines()
    need(len(b)==79 and not any(any(n in x for n in g['TITLES'])for x in b)
         and not any(l.startswith(('# R99_BRANCH_WEB ','# R99_BRANCH_WEB_BYTES '))for l in ml)
         and [l for l in b[-1].splitlines()if l.startswith(('# tests ','# pass ','# fail '))]==['# tests 8','# pass 6','# fail 2']
         and all(n in b[-1]for n in d['sourceFailureTitles'])
         and ml.count('Packed strict declarations passed: Bundler')==ml.count('Packed strict declarations passed: NodeNext')==1
         and E1+'npm/web-package-report.json'not in f and E1+'strict-receipt.json'not in f
         and not any(n.startswith(E1+'static-branch-glb/')for n in f),
         'V1 stopped before asset installed and own focused source strict, genuine original declaration aggregate')
    bind=q['load'](f['packages/tria-web/wasm/BUILD_BINDING.json']);ins=bind['inputs']['files'];outs=bind['outputs']
    need(len(ins)==438 and len(outs)==11 and DIG(ins)==bind['inputs']['sha256']==d['actualWasmInputMapSha256']
         and not any(n.startswith('packages/tria-web/src/')for n in ins),'unchanged direct actual WASM compiler input closure separate from TS')
    for n,h in ins.items():need(H((r/n).read_bytes())==h,'current direct original WASM input '+n)
    for n,h in outs.items():need(H((r/n).read_bytes())==h,'current carried original WASM output '+n)
    need((r/'packages/tria-web/wasm/SOURCES.sha256').read_bytes()==f['packages/tria-web/wasm/SOURCES.sha256']
         ==''.join(f'{h}  {n}\n'for n,h in sorted({**ins,**outs}.items())).encode(),'literal carried complete input/output stamp')
    v=dict(allExact=True,run=d['run'],job=d['job'],artifact=d['artifact'],archive=d['archive'],rawMembers=51,
           providerLog=d['providerLog'],independent=PRIOR,sourceHead=V1,sourceTree=V1T,originalSourcePins=OLD_PINS,
           sourceSdkLog=d['sourceSdkLog'],sourceSdkExit=d['sourceSdkExit'],originalSourceExit=1,originalInstalledExit=1,
           originalSourceCounts=[979,977,2],originalInstalledTapBlocks=79,
           originalAssetSourceActual=8,originalAssetInstalledActual=False,originalAssetFocusedSourceStrictActual=False,
           originalCanonicalReportAbsent=True,originalWholeFailureRetained=True,originalScopedSourceNotRelabeled=True,
           markerRowsSha256=obs['markerRowsSha256'],rawMarkerSha256=obs['rawMarkerSha256'],
           rawPhysicalMarkerSha256=obs['rawPhysicalMarkerSha256'],physicalMarkerRows=25,
           generated=d['generated'],originalWasmInputs=438,originalWasmOutputs=11,
           originalWasmInputMapSha256=d['actualWasmInputMapSha256'])
    return v,p,a
def current(r,q,g,observe,s,d,p1,a1):
    for n in ('sdk','sdk-tee','npm-consumer','npm-consumer-tee','tsc','tsc-tee'):
        need((s/(n+'.exit')).read_bytes()==b'0\n','actual new one shared producer zero '+n)
    sdk=(s/'sdk.log').read_text();npm=(s/'npm-consumer.log').read_text()
    named=statuses(sdk,COUNTS['source'],COUNTS['source'],0)
    need([list(x)for x in named if x[1]in g['TITLES']]==[['✔',n]for n in g['TITLES']],'all eight new actual named branch source positives')
    bb=blocks(npm);own=[b for b in bb if '# R99_BRANCH_WEB 'in b]
    need(len(bb)==COUNTS['tap']and len(own)==1,'one actual own branch block among 81 new canonical TAP blocks')
    total=0
    for b in bb:
        lines=b.splitlines();v=[l for l in lines if l.startswith('# tests ')]
        need(len(v)==1 and bool(re.fullmatch(r'# tests [1-9][0-9]*',v[0])),'exact one positive installed TAP block count')
        n=int(v[0].split()[-1]);total+=n
        for k,t in (('pass',n),('fail',0),('cancelled',0),('skipped',0),('todo',0)):
            need([l for l in lines if l.startswith('# '+k+' ')]==['# '+k+' '+str(t)],'all actual current canonical block outcomes '+k)
    need(total==COUNTS['installed'],'exact 615 actual current canonical installed tests')
    block=own[0];a=observe(sdk,'spec');b=observe(block,'tap')
    need(a==b and len(a['markers'])==len(a['rawGroups'])==8 and a['physicalMarkerRows']==25
         and a['markers']==a1['markers']and a['rawGroups']==a1['rawGroups']
         and payloads(sdk,'spec')==payloads(block,'tap')==p1
         and a['rawMarkerSha256']==d['sourceAssetObservation']['rawMarkerSha256']
         and a['rawPhysicalMarkerSha256']==d['sourceAssetObservation']['rawPhysicalMarkerSha256'],
         'exact complete actual V1 source versus new source and installed 8/25 literal payloads')
    rep=q['rd'](s/'npm/web-package-report.json');w=rep['staticBranchGlbWitness']
    need(all(w[k]==v for k,v in a.items())and w['tests']==8 and w['literalReplacements']==6 and w['inverseExact']
         and w['sourceFixtureSha256']==H((r/'packages/tria-web/test'/JS).read_bytes())=='595840b109f1d73ca420526e2dad98be9ba4f60dff3a5fb111a186bc71cce250'
         and w['installedFixtureSha256']=='d70f5a4b17ea5b270f2320bd8f7fe615c5718fd0cc30d030d52c6f56cff7f4f7','exact new canonical own witness')
    tp=H((r/'packages/tria-web/test'/TS).read_bytes())
    need(tp=='8fa587a47bf160848fe05d0afed760caffc6e93094d0148377097e1b70ed20df'
         and w['sourceTypeFixtureSha256']==w['installedTypeFixtureSha256']==tp and w['typeLiteralReplacements']==0 and w['typeInverseExact']
         and w['types']==dict(fixtureSha256=tp,resolutions=['Bundler','NodeNext'])
         and npm.splitlines().count('Packed strict declarations passed: Bundler')==npm.splitlines().count('Packed strict declarations passed: NodeNext')==1,
         'both actual new installed canonical declaration modes including exact own immutable TS fixture')
    rows={x['path']:dict(bytes=x['bytes'],sha256=x['sha256'])for x in rep['files']};pm={}
    with tarfile.open(s/'npm/tria-rs-web-1.0.0.tgz','r:gz')as z:
        for m in z:
            n=m.name.removeprefix('package/')
            need(m.isfile() and m.name.startswith('package/')and PurePosixPath(n).as_posix()==n
                 and not PurePosixPath(n).is_absolute()and all(x not in ('','.','..')for x in n.split('/'))
                 and chr(92)not in n and n.casefold()not in {x.casefold()for x in pm},'safe current canonical member')
            raw=z.extractfile(m).read();need(len(raw)==m.size and M(raw)==rows[n]and raw==(r/'packages/tria-web'/n).read_bytes(),
                                             'actual new canonical tar/report/current package '+n);pm[n]=M(raw)
    need(len(pm)==len(rows)==len(rep['files'])==COUNTS['package'] and pm==rows and set(pm)==set(d['canonicalPackageMap']),
         'all new canonical 70 paths with same original selected names')
    emission=q['rd'](s/'sdk-emission.json')
    need(emission['compiler']=='Version 6.0.2'and len(emission['sourceHashes'])==10 and len(emission['outputHashes'])==30
         and all(pm[n]['sha256']==h for n,h in {**emission['sourceHashes'],**emission['outputHashes']}.items()),'actual new emitted source10/output30 exact')
    changed={n for n,v in pm.items()if d['canonicalPackageMap'][n]!=v}
    need(changed=={'src/engine.ts','dist/engine.js','dist/engine.js.map'}and
         all(pm[n.removeprefix('packages/tria-web/')]==v for n,v in d['generated'].items()),
         'only approved wrapper source and corresponding emitted JS/map changed; declarations and generated ten literal')
    return a,b,block.encode(),w,sorted(changed)
def join(r,q,g,observe,o,s,v1,path,setup,work,sp,d,f=None):
    names=q['names'];expected={'source-pin.json','source-after.json','old-node-origin.json','prior-old-source.stdout',
        'prior-old-source.exit','prior-v1-origin.json','source.receipt.json','installed.receipt.json','installed-canonical.stdout',
        'static-branch-glb-join.json','summary.json','manifest.json'}|set().union(*(names(n)for n,_,_,_ in q['toolspec']('web',r)))
    def put(n,v):
        if f is None:q['dump'](o/n,v)
        else:need(q['load'](f[n])==v,'exact archived current '+n)
    def raw(n,b):
        if f is None:(o/n).write_bytes(b)
        else:need(f[n]==b,'exact archived current raw '+n)
    h,p=q['historical'](r);old,a0=q['old_node'](r,g,h,p,path,setup)
    put('old-node-origin.json',old);raw('prior-old-source.stdout',a0['source.stdout']);raw('prior-old-source.exit',a0['source.exit'])
    origin,p1,a1=old_v1(r,q,g,d,v1);put('prior-v1-origin.json',origin)
    a,b,block,w,changed=current(r,q,g,observe,s,d,p1,a1)
    put('source.receipt.json',a);put('installed.receipt.json',b);raw('installed-canonical.stdout',block)
    if f is None:need(not work.exists()and not work.is_relative_to(r),'new isolated current two strict source configs');work.mkdir(parents=True)
    q['tools'](r,o,'web',f);pkg=r/'packages/tria-web';fixture=pkg/'test'/TS;compiler=pkg/'node_modules/typescript/bin/tsc';modes={}
    for mode,module in (('Bundler','ESNext'),('NodeNext','NodeNext')):
        n='source-type-'+mode;cfg=dict(compilerOptions=dict(strict=True,noEmit=True,skipLibCheck=False,allowImportingTsExtensions=True,
            module=module,moduleResolution=mode,target='ES2022',lib=['ES2022','DOM'],types=[],
            paths={'@tria-rs/web':[str(pkg/'src/index.ts')],'@tria-rs/web/gpu':[str(pkg/'src/gpu.ts')]}),files=[str(fixture)])
        expected|=names(n)|{n+'.json',n+'.receipt.json'};put(n+'.json',cfg)
        if f is None:q['dump'](work/(n+'.json'),cfg)
        args=['node',compiler,'--project',work/(n+'.json'),'--pretty','false']
        raw0=q['cmd'](f,n,args,work)if f is not None else q['capture'](o,n,args,work)
        modes[mode]=g['types'](raw0[0].decode(),raw0[1].decode(),raw0[2],'corrected');put(n+'.receipt.json',modes[mode])
    need(source(r,q,d)==sp,'exact unchanged effective source except carried generated ten');put('source-after.json',sp)
    v=dict(allExact=True,sourceTests=8,installedTests=8,packageMembers=70,sourceAndInstalledAllEightExact=True,
        oldScopedActualSuccess=True,allFourOldStrictMissingOnly=True,allFourCurrentStrictPassed=True,oldPriorOriginal70Retained=True,
        source=a,installed=b,currentCanonicalWitness=w,sourceStrictModes=modes,installedStrict=w['types'],
        oldNoBuildOrPack=True,noNewOwnerWebBuild=True,noNewOwnerPack=True,noNewOwnerCompilerInstall=True,noNewFocusedSourceRuntime=True,
        originalWebV1WholeFailureRetained=True,originalWebV1AssetInstalledAbsent=True,originalWebV1AssetFocusedSourceStrictAbsent=True,
        originalV1SourceAndCurrentAllEight25Exact=True,generatedTenCarriedExact=True,noNewWasmBuild=True,
        priorV1=origin,sharedAdoption=M((s/'adoption.json').read_bytes()),currentEffectiveSource=sp,changedCanonicalMembers=changed,
        **q['producer'](s))
    put('static-branch-glb-join.json',v)
    if f is not None:need(set(f)==expected,'exact complete current owner raw archive, no extra receipt')
    return v
def main():
    a=argparse.ArgumentParser();a.add_argument('action',choices=('run','verify','source'))
    for n in ('repo','out','prior-v1','old','old-setup','suite','work'):a.add_argument('--'+n,type=Path,required=n=='repo')
    v=a.parse_args();r=v.repo.resolve();q=proof_module(r);d=prior(r,q);sp=source(r,q,d,v.action!='source')
    if v.action=='source':
        q['historical'](r);print(json.dumps(sp,sort_keys=True));return
    g,observe=q['guards'](r);o=v.out.resolve();s=v.suite.resolve()
    cls=dict(classification='no_gap_observed',lane='web',failedGuards=[]);scope='R99 V2 current bounded static branch GLB web with immutable V1 whole failure'
    def call(f=None):return join(r,q,g,observe,o,s,v.prior_v1.resolve(),v.old.resolve(),v.old_setup.resolve(),v.work.resolve(),sp,d,f)
    if v.action=='verify':
        f=q['files'](o)
        need(q['load'](f['manifest.json'])==dict(scope=scope,files={n:M(b)for n,b in f.items()if n!='manifest.json'})
             and q['load'](f['summary.json'])==cls and q['load'](f['source-pin.json'])==sp,'exact current complete manifested owner actual')
        call(f);print(json.dumps(dict(allExact=True,lane='web',rawMembers=len(f),manifest=M(f['manifest.json'])),sort_keys=True));return
    need(not o.exists()and o.is_relative_to(s),'new isolated current owner output');o.mkdir(parents=True)
    rc=1;summary=cls
    try:q['dump'](o/'source-pin.json',sp);call();rc=0
    except Exception as e:summary=dict(classification='inconclusive',lane='web',failedGuards=[str(e)],type=type(e).__name__)
    finally:q['dump'](o/'summary.json',summary);q['dump'](o/'manifest.json',dict(scope=scope,files={n:M(b)for n,b in q['files'](o).items()if n!='manifest.json'}))
    print((o/'summary.json').read_text(),end='');raise SystemExit(rc)
if __name__=='__main__':main()
