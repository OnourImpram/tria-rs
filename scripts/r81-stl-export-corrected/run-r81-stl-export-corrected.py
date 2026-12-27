#!/usr/bin/env python3
"""R81 corrected STL owner: isolated native runtime or same fresh Web actual logs."""
import argparse,base64,hashlib,io,json,re,subprocess,sys,tarfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
GUARD='scripts/verify-r81-stl-export.py'
TEST_JS='packages/tria-web/test/r81-stl-export.test.mjs'
TEST_TS='packages/tria-web/test/r81-stl-export.types.ts'
OLD_SHA='5d67ca8172099dcbd4863edab843c386049265ae69878c61eba56b19ecd11fe6'
OLD_BASE='32835f0edf17eb1a71c06105e9f91d9aaa6988f6'
OLD_TEST='d9e7b5799c7ae1612655d5f03c4a16dc47c623c7'
OLD_HELPER='d3b970d9b02682211489484cb3a15e239162c0fa'
V2_TEST='3c6b96eb204e0041b2ae92e89238d4cfae2fe370'
V2_TREE='a4bc06de49527b4c6703930db4d67ff8a77d046b'
MARK='R81_STL_EXPORT_WEB '

def need(x,msg):
    if not x: raise ValueError(msg)
def H(b):return hashlib.sha256(b).hexdigest()
def pair(b):return dict(bytes=len(b),sha256=H(b))
def unique(items):
    out={}
    for k,v in items:
        need(k not in out,'duplicate JSON key '+k);out[k]=v
    return out
def J(b):return json.loads(b,object_pairs_hook=unique)
def canonical(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def put(e,n,x):
    p=e/n;need(not p.exists(),'never overwrite evidence '+n);p.write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
def git(r,*x):return subprocess.check_output(['git','-C',str(r),*x])
def capture(e,n,args,cwd):
    q=subprocess.run([str(x) for x in args],cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    raw=(q.stdout,q.stderr,f'{q.returncode}\n'.encode())
    for k,b in zip(('stdout','stderr','exit'),raw,strict=True):(e/(n+'.'+k)).write_bytes(b)
    put(e,n+'.command.json',dict(argv=[str(x) for x in args],cwd=str(cwd),exit=q.returncode))
    return q.stdout,q.stderr,q.returncode

def source(a,e):
    p=J((HERE/'source-pins.json').read_bytes());r=a.repo
    need(p['oldMapSha256']==OLD_SHA and len(p['chain'])==4 and p['chain'][-2]==dict(commit=V2_TEST,tree=V2_TREE) and p['chain'][-1]['commit']==OLD_BASE,'frozen exact sibling V2 ancestry')
    old_bytes=(HERE/'old-map.json').read_bytes();need(H(old_bytes)==OLD_SHA,'immutable admitted old source map');old_pin=J(old_bytes)['sourcePin']
    need(old_pin['test']==OLD_TEST and len(old_pin['files'])==6,'exact original old fixture source pin')
    for n,proof in old_pin['files'].items():
        v=git(r,'show',V2_TEST+':'+n);need(pair(v)=={k:proof[k] for k in ('bytes','sha256')} and git(r,'rev-parse',V2_TEST+':'+n).decode().strip()==proof['git_blob'],'sibling V2 own six files exact old '+n)
    head,tree=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    status=git(r,'status','--porcelain','--untracked-files=all').decode().splitlines()
    if a.lane=='native':need(not status,'clean exact native helper')
    else:
        # The single fresh build has already produced tracked WASM outputs.
        # Admit only the exact preexisting ten generated package paths; every
        # source/helper pin below remains byte-exact to immutable Git.
        generated=set(git(r,'ls-files','packages/tria-web/wasm').decode().splitlines())
        need(len(generated)==10 and all(line.startswith(' M ') and line[3:] in generated for line in status),'only actual generated Web paths may differ')
    child=head
    for row in p['chain']:
        need(git(r,'show','-s','--format=%P',child).decode().split()==[row['commit']],'exact direct corrected chain '+child)
        need(git(r,'rev-parse',row['commit']+'^{tree}').decode().strip()==row['tree'],'exact chain tree');child=row['commit']
    current=p['chain'][0]['commit'];need(len(p['files'])==12,'exact scoped source closure')
    for n,proof in p['files'].items():
        b=(r/n).read_bytes();need(pair(b)==proof and b==git(r,'show',current+':'+n)==git(r,'show',head+':'+n),'exact current normalized source '+n)
    put(e,'source-pin.json',dict(helper=head,helperTree=tree,sourcePins=pair((HERE/'source-pins.json').read_bytes()),**p))
    scope={'__name__':'r81_stl_corrected_guard'};exec(compile((r/GUARD).read_bytes(),GUARD,'exec'),scope)
    return p,scope

def old(scope,e):
    b=(HERE/'old-map.json').read_bytes();need(H(b)==OLD_SHA,'exact genuinely admitted old map');o=J(b)
    need(o['base']==OLD_BASE and o['test']==OLD_TEST and o['helper']==OLD_HELPER and o['run']==52127622409,'exact actual old origin')
    s=o['scopes'];need({k:v['artifact'] for k,v in s.items()}==dict(native=17983656844,node=17983361307,official=17982997696),'exact original prior artifacts')
    def dec(x):
        return (base64.b64decode(x['stdout'],validate=True),base64.b64decode(x['stderr'],validate=True),int(base64.b64decode(x['exit'],validate=True)))
    ret={}
    for f in ('base','assets'):
        for p in ('debug','release'):
            for t in ('missing','r81','r69','r77'):
                n=f'native-{f}-{p}-{t}';raw=dec(s['native']['captures'][n]);v=scope['native_host'](*raw,'old-missing' if t=='missing' else 'old-healthy','r81' if t=='missing' else t)
                if t=='missing':need('r81_stl_export_tests.rs:5:54' in raw[1].decode() and 'r81_stl_export_tests.rs:15:7' in raw[1].decode(),'old intended compiler spans')
                else:
                    x={k:v[k] for k in ('passed','namedTests','markers')};need(ret.setdefault(t,x)==x,'old actual retained profiles')
    need(ret==s['native']['retained']['semantics'],'old native exact original join')
    nodes={}
    for n in ('source','installed','source-type-Bundler','source-type-NodeNext','installed-type-Bundler','installed-type-NodeNext'):
        raw=dec(s['node']['captures'][n]);v=scope['types_host' if '-type-' in n else 'node_host'](*raw,'old');nodes[n]=v
        if '-type-' in n:need(raw[2]==2 and {tuple(map(int,re.search(r'\((4|5),(\d+)\): error',x).groups())) for x in v['diagnostics']}=={(4,39),(5,40)},'old exact TS spans')
    need(nodes['source']['markers']==nodes['installed']['markers']==s['node']['join']['markers'],'old exact actual source and installed controls')
    ref=scope['official_host'](*dec(s['official']['captures']['oracle']));need(ref==s['official']['receipt'] and all(x['payloadExact'] and x['semanticExact'] for x in ref['rows']),'old genuine upstream wire reference')
    put(e,'old-replay.json',dict(allExact=True,run=o['run'],mapSha256=H(b),artifacts={k:dict(artifact=v['artifact'],job=v['job'],original=v['original'],log=v['log']) for k,v in s.items()},nativeSemantics=ret,webMarkers=nodes['source']['markers'],official=ref))
    return ret,nodes['source']['markers'],ref

def native(a,e,p,scope,ret):
    for n,args,prefix in (('rustc',['rustc','-vV'],b'rustc 1.101.0 '),('cargo',['cargo','--version'],b'cargo 1.101.0 ')):
        b,s,v=capture(e,n,args,a.repo);need(v==0 and not s and b.startswith(prefix),'actual pinned Rust1.101')
    current={}
    for feature in ('base','assets'):
        for profile in ('debug','release'):
            cmd=['cargo','test','--locked','--manifest-path','crates/tria-wasm/Cargo.toml','--lib','--no-default-features']
            if feature=='assets':cmd+=['--features','assets']
            if profile=='release':cmd+=['--release']
            for target,filt in (('r81','r81_stl_export_native_'),('r69','r69_stl_'),('r77','r77_ply_export_native_')):
                n=f'native-{feature}-{profile}-{target}';raw=capture(e,n,cmd+[filt,'--','--show-output','--test-threads=1'],a.repo)
                v=scope['native_host'](*raw,'corrected',target);put(e,n+'.receipt.json',v)
                sem={k:v[k] for k in ('passed','namedTests','markers')}
                need(current.setdefault(target,sem)==sem,'complete exact current across four actual profiles')
                if target!='r81':need(sem==ret[target],'current retained prior exact raw semantics '+target)
                else:
                    need(all(x in sem['markers'] for x in ret['r81']['markers']),'actual current legacy STL exact old marker')
                    need(sem['passed']==4 and len(sem['markers'])==4,'four scoped actual tests per profile')
    put(e,'native-join.json',dict(allExact=True,profiles=4,passedCurrentPerProfile=4,priorR69PerProfile=4,priorR77PerProfile=4,oldLegacyExact=True,retainedPriorExact=True,semantics=current))

def lines_between(data,start,stop):
    return data[start:stop]
def extract_web(a,e,p,scope,oldrows):
    fresh=a.fresh.resolve();need(a.out.resolve()==fresh/'stl-export','one canonical fresh owner subdirectory')
    for n in ('sdk.exit','npm-consumer.exit'):
        need((fresh/n).read_bytes()==b'0\n','actual full exit '+n)
    src=(fresh/'sdk.log').read_bytes();installed=(fresh/'npm-consumer.log').read_bytes();S=src.decode();I=installed.decode()
    expected=[entry+': R81 '+title for entry in scope['ENTRIES'] for title in scope['CASES'].values()]
    names=re.findall(r'(?m)^✔ ((?:CPU|GPU-capable CPU): R81 .+?) \([\d.]+ms\)$',S)
    # The shared camera fixture also begins R81. Match exactly our eight names;
    # no unknown R81 STL title can be substituted for a required name.
    need([x for x in names if x in expected]==expected and len(expected)==8,'full source actual STL test names')
    source_lines=[l for l in S.splitlines() if l.startswith(MARK)]
    need(len(source_lines)==8,'eight actual source marker rows')
    first=installed.index(('# '+MARK).encode());start=installed.rfind(b'TAP version 13\n',0,first);need(start>=0,'unique complete actual installed TAP prefix')
    end=installed.find(b'# duration_ms ',first);need(end>=0,'complete actual installed TAP summary');end=installed.find(b'\n',end);need(end>=0,'newline terminated actual installed slice');end+=1
    block=lines_between(installed,start,end);need(installed.count(block)==1 and sum(l.startswith('# '+MARK) for l in I.splitlines())==8,'unique complete actual installed STL block')
    (e/'installed-actual.tap').write_bytes(block);(e/'source-actual-markers.log').write_bytes(('\n'.join(source_lines)+'\n').encode())
    iv=scope['node_host'](block,b'',0,'corrected');sv=[J(l[len(MARK):]) for l in source_lines]
    need(sv==iv['markers'],'actual source/installed corrected eight byte-valued markers agree')
    old_by={(x['entry'],x['case']):x for x in oldrows}
    for x in sv:
        k=(x['entry'],x['case']);prev=old_by[(k[0],k[1] if k[1]=='legacy-control' else k[1]+'-absent')]
        need(x['gold']==prev['gold'] and (k[1]!='legacy-control' or x==prev),'every actual prior complete wire/render/GLB/range reference retained')
    archive=fresh/'npm/tria-rs-web-1.0.0.tgz';report=fresh/'npm/web-package-report.json';emission=fresh/'sdk-emission.json'
    b=archive.read_bytes();r=J(report.read_bytes());em=J(emission.read_bytes());w=r['stlExportWitness']
    need(r['archiveBytes']==len(b) and r['archiveSha256']==H(b) and w['cases']==sv and w['tests']==8 and w['literalReplacements']==6 and w['inverseExact'],'one actual canonical package/report exact witness')
    need(w['sourceFixtureSha256']==H((a.repo/TEST_JS).read_bytes()) and w['installedFixtureSha256']=='d8f17113941cb574677b2cb3fa5af7175b48ca0ac8a2f5d8af6873ab953d9bd2','exact source/installed owner fixture bytes')
    need(w['types']==dict(fixtureSha256=H((a.repo/TEST_TS).read_bytes()),resolutions=['Bundler','NodeNext']),'ordinary packed strict types both modes')
    need(all(w[k] is True for k in ('ownedLocalBinaryStl','noMutation','retainedOldReferenceExact')) and (w['completeFileCap'],w['storedVertexCap'],w['facetCap'],w['invalidJsAndDisposedRawCalls'])==(8388608,250000,167770,0),'exact canonical scoped witness policy')
    need(I.count('Packed strict declarations passed: Bundler')==1 and I.count('Packed strict declarations passed: NodeNext')==1,'actual packed strict compiler modes')
    files={}
    with tarfile.open(fileobj=io.BytesIO(b),mode='r:gz') as t:
        for m in t:
            name=m.name.removeprefix('package/');need(m.isfile() and m.name.startswith('package/') and all(x not in ('','.','..') for x in name.split('/')) and '\\' not in name and name not in files,'safe exact canonical package member');files[name]=t.extractfile(m).read()
    need(len(files)==len({n.casefold() for n in files})==70 and r['files']==[dict(path=n,**pair(v)) for n,v in sorted(files.items())] and r['unpackedBytes']==sum(map(len,files.values())),'actual canonical all70 exact')
    need(all(H(v)==em['outputHashes'][n] for n,v in files.items() if n.startswith('dist/')),'actual same-run TS output bytes')
    need(all(v==(a.repo/'packages/tria-web'/n).read_bytes() for n,v in files.items() if not n.startswith('dist/')),'actual same-run tracked package and generated WASM bytes')
    compiler=a.repo/'packages/tria-web/node_modules/typescript/bin/tsc';v=capture(e,'typescript-version',['node',compiler,'--version'],a.repo);need(v==(b'Version 6.0.2\n',b'',0),'same pinned existing compiler')
    modes=[]
    for mode,res in (('ESNext','Bundler'),('NodeNext','NodeNext')):
        n='source-type-'+res;cfg=dict(compilerOptions=dict(target='ES2022',module=mode,moduleResolution=res,strict=True,skipLibCheck=False,noEmit=True,types=[],lib=['ES2022','DOM'],allowImportingTsExtensions=True,paths={'@tria-rs/web/gpu':[str(a.repo/'packages/tria-web/src/gpu.ts')],'@tria-rs/web':[str(a.repo/'packages/tria-web/src/index.ts')]}),files=[str(a.repo/TEST_TS)])
        put(e,n+'.json',cfg);raw=capture(e,n,['node',compiler,'--project',e/(n+'.json'),'--pretty','false'],a.repo);receipt=scope['types_host'](*raw,'corrected');put(e,n+'.receipt.json',receipt);modes.append(res)
    put(e,'stl-export-join.json',dict(allExact=True,allEightCases=True,priorExactControls=True,sourceMarkers=sv,installedMarkers=iv['markers'],sourceTests=expected,sourceStrictModes=modes,installedStrictModes=w['types']['resolutions'],canonicalWitness=w,package=pair(b),report=pair(report.read_bytes()),emission=pair(emission.read_bytes()),sourceLog=pair(src),consumerLog=pair(installed),installedSlice=dict(start=start,end=end,**pair(block)),sourceMarkersRaw=pair((e/'source-actual-markers.log').read_bytes())))

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--repo',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--fresh',type=Path);p.add_argument('--lane',choices=('native','web'),required=True);a=p.parse_args();a.repo=a.repo.resolve();a.out=a.out.resolve();e=a.out
    need(not e.exists(),'new external owner evidence, never overwrite');e.mkdir(parents=True);rc=1
    try:
        q,scope=source(a,e);ret,web,_=old(scope,e)
        if a.lane=='native':native(a,e,q,scope,ret)
        else:extract_web(a,e,q,scope,web)
        put(e,'summary.json',dict(classification='no_gap_observed',lane=a.lane,failedGuards=[]));rc=0
    except Exception as x:put(e,'summary.json',dict(classification='inconclusive',lane=a.lane,error=type(x).__name__+': '+str(x)))
    finally:put(e,'manifest.json',dict(scope='R81 corrected owner actual',files={x.name:pair(x.read_bytes()) for x in sorted(e.iterdir()) if x.is_file()}))
    print((e/'summary.json').read_text(),end='');sys.exit(rc)
if __name__=='__main__':main()
