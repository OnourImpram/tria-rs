#!/usr/bin/env python3
"""Archive-only R99 old CPU gate, exact genuine negative and healthy actuals."""
import copy,gzip,json,os,re,sys
from pathlib import Path,PurePosixPath
import raw_guard as raw
HERE=Path(__file__).resolve().parent
P=raw.pin;need=raw.need
PROFILES=('debug','release')
PRIOR_NAMES={
    'r98-legacy':('r98_static_frustum_legacy','r98_static_frustum_legacy_observation'),
    'r98-desired':('r98_static_frustum_desired','r98_static_frustum_desired_observation'),
    'r98-work':('--lib','raster::r98_static_frustum_tests::r98_static_frustum_old_screenmesh_observation'),
    'r98-margin':('--lib','raster::r98_static_frustum_tests::r98_static_frustum_corner_margin_observation'),
}
PRIVATE_NAMES=raw.PRIVATE_NAMES
META={'root-source.txt','source-before.json','source-after.json','official.json','oracle-actual.json','host.json','commands.tsv','verified.json','bound-source-pins.json','base-source.sha256','canonical-source.sha256','helper-pins.sha256','fixture-pins.json','prior-r98-identity.json','prior-r98-compact.json.gz','expected.json'}
def j(p):return raw.strict(p.read_bytes())
def actual_exit(root,label):
    b=(root/'captures'/f'{label}.exit').read_bytes();need(re.fullmatch(rb'(0|101)\n',b),'literal captured exit '+label);return int(b)
def command_rows():
    out=['fetch\tcargo +1.101.0 fetch --locked --manifest-path crates/tria-render/Cargo.toml']
    for p in PROFILES:
        base=['cargo','+1.101.0','test','--locked','--offline','--manifest-path','crates/tria-render/Cargo.toml']
        if p=='release':base+=['--release']
        targets={'api':['--test','r99_local_light_list_api','--no-run','--message-format=json'],
                 'legacy':['--test','r99_local_light_list_legacy','--','r99_local_light_list_legacy_observation','--exact','--show-output','--test-threads=1']}
        for key,name in PRIVATE_NAMES.items():targets[key]=['--lib','--',name,'--exact','--show-output','--test-threads=1']
        for key,(target,name) in PRIOR_NAMES.items():
            targets[key]=(['--lib']if target=='--lib'else ['--test',target])+['--',name,'--exact','--show-output','--test-threads=1']
        need(len(targets)==10,'exact ten offline calls')
        for k,a in targets.items():out.append(p+'/'+k+'\t'+' '.join(base+a))
    return out
def compile_red(stdout,stderr,host):
    lines=stdout.decode('utf-8').splitlines()
    need(lines and all(l.startswith('{')for l in lines),'actual structured Cargo JSON only')
    objs=[raw.strict(l)for l in lines]
    errors=[o for o in objs if o.get('reason')=='compiler-message'and o.get('message',{}).get('level')=='error']
    need(len(errors)==1,'exact sole structured error')
    o=errors[0];m=o['message'];t=o['target'];ws=host['GITHUB_WORKSPACE'];src='crates/tria-render/tests/r99_local_light_list_api.rs';target='r99_local_light_list_api'
    need(t=={'name':target,'kind':['test'],'crate_types':['bin'],'src_path':ws+'/'+src,'edition':'2024','doc':False,'doctest':False,'test':True}and o['manifest_path']==ws+'/crates/tria-render/Cargo.toml'and o['package_id']=='path+file://'+ws+'/crates/tria-render#1.0.0','exact compiler source target/package')
    need(m.get('code',{}).get('code')=='E0599'and "no method named `render_with_conservative_local_light_lists`" in m['message'] and 'SoftwareFramebuffer' in m['message'],'exact missing method/receiver')
    sp=[s for s in m['spans']if s['is_primary']];need(len(sp)==1,'one primary span');s=sp[0]
    need(s['file_name']==src and (s['byte_start'],s['byte_end'],s['line_start'],s['line_end'],s['column_start'],s['column_end'])==(359,401,9,9,15,57),'frozen method span byte359..401 line9 col15..57')
    need(len(s['text'])==1 and s['text'][0]['text']=='    let _ = t.render_with_conservative_local_light_lists(&f, 1);'and (s['text'][0]['highlight_start'],s['text'][0]['highlight_end'])==(15,57),'exact compiler span text/columns')
    end=[x for x in objs if x.get('reason')=='build-finished'];need(len(end)==1 and end[0].get('success')is False and objs[-1]==end[0],'actual terminal failed compiler')
    need(not any(x.get('reason')=='compiler-artifact'and x.get('target',{}).get('name')==target for x in objs),'missing old API no executable')
    e=stderr.decode('utf-8');need(sum('could not compile `tria-render` (test "r99_local_light_list_api") due to 1 previous error' in l for l in e.splitlines())==1 and 'test result:'not in e and not re.search(r'(?m)^\s*Running .*r99_local_light_list_api',e),'actual exact compiler fail no API runtime')
    return {'diagnostic':{'code':'E0599','message':m['message'],'span':s,'target':t,'package':o['package_id']},'stdout':P(stdout),'stderr':P(stderr),'actualExit':101,'noAPIExecutable':True}
def prior_reports():
    hist=j(HERE/'prior-r98-identity.json');buf=(HERE/'prior-r98-compact.json.gz').read_bytes()
    d=gzip.decompress(buf);need(P(buf)==hist['gzip']and P(d)==hist['compact'],'literal previous actual compact')
    prior=raw.strict(d)
    need(hist['independentReceipt']==prior['independentReceipt']=={'bytes':514371,'sha256':'89ce1316d34505eba0d5a43248ab455c81f1f59a2c1fb9f12a598c584214af1f'}and hist['original']==prior['original']=={'run':52686842094,'job':163054156007,'artifact':18213962341,'terminal':'SUCCESS','archive':{'bytes':457479,'sha256':'a2b71614afc50eb8db1f166c4ab9a1c5b85e4a33d508fadc21e73e78f9712d78'},'log':{'bytes':658277,'sha256':'ad79f4fff64c87d6106c18b4c267b4d3ede790e92ac576d177dd77e1af0dc760'}},'exact scoped original prior success, whole-run failure separate')
    need(len(prior['actualPrimaryRaw'])==256 and set(prior['actualMarkers'])==set(PROFILES) and all(set(v)==set(PRIOR_NAMES)and sum(len(z)for z in v.values())==70 for v in prior['actualMarkers'].values()),'complete targeted prior exact scope')
    return hist,prior
def verify(root):
    raw.verify_oracle()
    hist,prior=prior_reports()
    need((root/'oracle-actual.json').read_bytes()==(HERE/'expected.json').read_bytes(),'literal actual pure oracle')
    for a,b in [('bound-source-pins.json','source-pins.json'),*[(n,n)for n in ('base-source.sha256','canonical-source.sha256','helper-pins.sha256','fixture-pins.json','prior-r98-identity.json','prior-r98-compact.json.gz','expected.json')]]:
        need((root/a).read_bytes()==(HERE/b).read_bytes(),'literal owner/source receipt copy '+a)
    need((root/'source-before.json').read_bytes()==(root/'source-after.json').read_bytes(),'exact before/after source receipt')
    source=j(root/'source-before.json')
    need(source['allCurrentGitAndDiskLiteral']is True and source['baseRows']==410 and source['currentRows']==len((root/'canonical-source.sha256').read_bytes().splitlines()),'complete actual focused source scope')
    host=j(root/'host.json')
    need(set(host)=={'GITHUB_JOB','GITHUB_RUN_ATTEMPT','GITHUB_RUN_ID','GITHUB_SHA','RUNNER_ARCH','RUNNER_OS','GITHUB_WORKSPACE','RUNNER_TEMP','CARGO_TARGET_DIR'}and host['GITHUB_JOB']=='r99-cpu-old'and host['RUNNER_OS']=='Linux'and host['RUNNER_ARCH']=='X64'and host['GITHUB_SHA']==source['helper']['commit']and all(host[n].isdigit()for n in ('GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT')),'exact actual hosted identity')
    for n in ('GITHUB_WORKSPACE','RUNNER_TEMP','CARGO_TARGET_DIR'):
        need(host[n].startswith('/home/runner/')and '..'not in PurePosixPath(host[n]).parts,'actual safe runner path')
    need(host['CARGO_TARGET_DIR']==host['RUNNER_TEMP']+'/tria-r99-cpu-old-target','exact target root')
    need((root/'commands.tsv').read_bytes()==('\n'.join(command_rows())+'\n').encode()and len(command_rows())==21,'exact 1 locked fetch +20 offline commands')
    need(actual_exit(root,'fetch')==0,'actual fetch ready')
    of=j(root/'official.json')
    need(of=={'source':{'bytes':4490394,'sha256':'6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'},'modules':raw.OFFICIAL,'conceptOnlyNotAlgorithmParity':True},'exact shared source and concept-only reference')
    join={};rawpins={}
    for p in PROFILES:
        cap=root/'captures'/p
        need(actual_exit(root,p+'/api')==101,'actual old absent API compile-only')
        red=compile_red((cap/'api.stdout').read_bytes(),(cap/'api.stderr').read_bytes(),host)
        results={}
        need(actual_exit(root,p+'/legacy')==0,'actual legacy public healthy')
        results['legacy']=raw.verify_public(cap/'legacy.stdout','legacy')
        for k in PRIVATE_NAMES:
            need(actual_exit(root,p+'/'+k)==0,'actual healthy private runtime '+k)
            results[k]=raw.verify_private(cap/(k+'.stdout'),k)
        cur=raw.raw_inventory(root/'raw'/p/'current','legacy')
        need(len(cur)==136,'complete own old current profile raw')
        for k,(t,n)in PRIOR_NAMES.items():
            need(actual_exit(root,p+'/'+k)==0,'actual prior adjacent selector '+k)
            r=raw.read_named(cap/(k+'.stdout'),n,'R98_FRUSTUM_')
            need(r['markers']==prior['actualMarkers'][p][k],'literal previous admitted stdout markers '+p+'/'+k)
            results[k]=r
        rd=root/'raw'/p/'retained'
        retained={p+'/'+q.name:P(q.read_bytes())for q in rd.iterdir()if q.is_file()and not q.is_symlink()}
        want={n:v for n,v in prior['actualPrimaryRaw'].items()if n.startswith(p+'/')}
        need(len(retained)==len(list(rd.iterdir()))==128 and retained==want,'all exact 128 adjacent R98 raw per profile')
        need(sum(len(v['markers'])for v in results.values())==165,'95 current plus70 retained actual marker rows')
        rawpins[p]={'current':{p+'/'+n:v for n,v in cur.items()},'retained':retained}
        join[p]={'actualOldCompileOnly':red,'selectedRuntime':results,'currentRaw':len(cur),'adjacentRaw':len(retained)}
    for subset in ('current','retained'):
        need({k.split('/',1)[1]:v for k,v in rawpins['debug'][subset].items()}=={k.split('/',1)[1]:v for k,v in rawpins['release'][subset].items()},'actual debug/release whole literal '+subset)
    want=set(META)
    for c in command_rows():
        name=c.split('\t',1)[0]
        for ext in ('stdout','stderr','exit'):want.add(f'captures/{name}.{ext}')
    for p in PROFILES:
        for subset in ('current','retained'):
            for n in rawpins[p][subset]:want.add('raw/'+p+'/'+subset+'/'+n.split('/',1)[1])
    got={q.relative_to(root).as_posix()for q in root.rglob('*')if q.is_file()}
    need(got==want and len(want)==607 and all(not(root/n).is_symlink()for n in got),'exact 607 pre-final members')
    return {'status':'PASS','source':source,'actualOldApiCompileOnlyMissingProfiles':2,'actualHealthyNamedPerProfile':5,'actualPriorNamedPerProfile':4,'actualCurrentWholeRaw':272,'actualPriorWholeRaw':256,'actualMarkerRowsPerProfile':165,'actualCurrentAndRetainedWorkerProfileRawLiteral':True,'newAPIWasNotRun':True,'allLegacyActual':join,'rawPins':rawpins,'priorActualIndependentReceipt':hist['independentReceipt'],'priorOriginalPhysicalRereadAtPreparation':True,'priorOriginalRereadInHostedJob':False,'prefinalFiles':607}
def self_test():
    ws='/home/runner/work/tria-rs/tria-rs';src='crates/tria-render/tests/r99_local_light_list_api.rs';target='r99_local_light_list_api'
    span={'file_name':src,'byte_start':359,'byte_end':401,'line_start':9,'line_end':9,'column_start':15,'column_end':57,'is_primary':True,'text':[{'text':'    let _ = t.render_with_conservative_local_light_lists(&f, 1);','highlight_start':15,'highlight_end':57}]}
    o={'reason':'compiler-message','message':{'level':'error','code':{'code':'E0599'},'message':'no method named `render_with_conservative_local_light_lists` found for struct `SoftwareFramebuffer`','spans':[span]},'target':{'name':target,'kind':['test'],'crate_types':['bin'],'src_path':ws+'/'+src,'edition':'2024','doc':False,'doctest':False,'test':True},'manifest_path':ws+'/crates/tria-render/Cargo.toml','package_id':'path+file://'+ws+'/crates/tria-render#1.0.0'}
    end={'reason':'build-finished','success':False}
    encode=lambda x:('\n'.join(json.dumps(v)for v in x)+'\n').encode()
    stderr=b'error: could not compile `tria-render` (test "r99_local_light_list_api") due to 1 previous error\n'
    host={'GITHUB_WORKSPACE':ws};compile_red(encode([o,end]),stderr,host)
    neg=0
    variants=[]
    for field,val in [('byte_start',358),('byte_end',402),('column_end',56),('line_start',8),('file_name','other.rs'),('is_primary',False)]:
        a=copy.deepcopy(o);a['message']['spans'][0][field]=val;variants.append(([a,end],stderr))
    a=copy.deepcopy(o);a['message']['code']['code']='E0308';variants.append(([a,end],stderr))
    a=copy.deepcopy(o);a['package_id']='wrong';variants.append(([a,end],stderr))
    variants.extend([([o,o,end],stderr),([o,{'reason':'build-finished','success':True}],stderr),([o,{'reason':'compiler-artifact','target':{'name':target}},end],stderr),([o,end],stderr+b'test result: ok. 1 passed\n'),([o,end],b'')])
    for arr,e in variants:
        try:compile_red(encode(arr),e,host)
        except ValueError:neg+=1
        else:raise ValueError('compiler tamper accepted')
    return {'compilerTamperDenials':neg,**raw.self_test()}
if __name__=='__main__':
    if sys.argv[1:]==['--self-test']:print(json.dumps(self_test(),sort_keys=True))
    else:print(json.dumps(verify(Path(sys.argv[1])),sort_keys=True,indent=2))
