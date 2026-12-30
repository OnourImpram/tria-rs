#!/usr/bin/env python3
"""Pure R99 CPU corrected archive verifier with one genuine previous original."""
import copy,gzip,io,json,re,sys,zipfile
from pathlib import Path,PurePosixPath
import raw_guard as raw
import old_verify as old
HERE=Path(__file__).resolve().parent
P=raw.pin;need=raw.need
PROFILES=old.PROFILES
PRIOR_NAMES=old.PRIOR_NAMES
PRIVATE_NAMES=raw.PRIVATE_NAMES
META={'root-source.txt','source-before.json','source-after.json','official.json','oracle-actual.json','host.json','commands.tsv','verified.json','bound-source-pins.json','base-source.sha256','canonical-source.sha256','helper-pins.sha256','fixture-pins.json','prior-r98-identity.json','prior-r98-compact.json.gz','expected.json','old-r99-identity.json','old-r99-archive-pins.json.gz','old-archive-replay.json','formatter-focus.json','product-pins.json','old-helper-pins.sha256','old-bound-source-pins.json','preformat-source.sha256','normalized-source.sha256','prior-old.zip'}
def j(p):return raw.strict(p.read_bytes())
def cmd_rows():
    out=[]
    for row in old.command_rows():
        out.append(row)
        if row.split('\t',1)[0].endswith('/legacy'):
            p=row.split('/',1)[0]
            out.append(row.replace(p+'/legacy\t',p+'/desired\t',1).replace('r99_local_light_list_legacy','r99_local_light_list_desired'))
    need(len(out)==23,'one locked fetch plus 22 named offline calls')
    return out
def compile_green(stdout,stderr,host,profile):
    lines=stdout.decode('utf-8').splitlines()
    need(lines and all(l.startswith('{')for l in lines),'actual Cargo structured JSON only')
    objs=[raw.strict(l)for l in lines]
    need(not any(o.get('reason')=='compiler-message'and o.get('message',{}).get('level')=='error'for o in objs),'no compiler error')
    target='r99_local_light_list_api';ws=host['GITHUB_WORKSPACE'];t=host['CARGO_TARGET_DIR'];src='crates/tria-render/tests/'+target+'.rs'
    artifacts=[o for o in objs if o.get('reason')=='compiler-artifact'and o.get('target',{}).get('name')==target]
    need(len(artifacts)==1,'one exact API target compiler artifact')
    o=artifacts[0]
    need(o['target']=={'name':target,'kind':['test'],'crate_types':['bin'],'src_path':ws+'/'+src,'edition':'2024','doc':False,'doctest':False,'test':True}and o['manifest_path']==ws+'/crates/tria-render/Cargo.toml'and o['package_id']=='path+file://'+ws+'/crates/tria-render#1.0.0'and o['features']==[]and type(o['fresh'])is bool,'exact API target/package/manifest metadata')
    want={'opt_level':'3'if profile=='release'else '0','debuginfo':0 if profile=='release'else 2,'debug_assertions':profile=='debug','overflow_checks':profile=='debug','test':True}
    need(o['profile']==want,'exact current debug/release compiler metadata')
    e=o.get('executable');prefix=re.escape(t+'/'+profile+'/');ename=re.escape(target)
    need(type(e)is str and o.get('filenames')==[e]and (re.fullmatch(prefix+r'deps/'+ename+r'-[0-9a-f]{16}',e)or re.fullmatch(prefix+r'build/tria-render/([0-9a-f]{16})/out/'+ename+r'-\1',e)),'exact profile deps or observed build/unit/out singleton executable')
    builds=[x for x in objs if x.get('reason')=='build-finished']
    need(len(builds)==1 and builds[0].get('success')is True and objs[-1]==builds[0],'actual Cargo terminal build success')
    err=stderr.decode('utf-8')
    need('test result:'not in err and not re.search(r'(?m)^\s*Running .*r99_local_light_list_api',err),'compile-only never run')
    return {'artifact':o,'exit':0,'stdout':P(stdout),'stderr':P(stderr),'compileOnlyNoRuntime':True}
def old_pins():
    info=j(HERE/'old-r99-identity.json')
    buf=(HERE/'old-r99-archive-pins.json.gz').read_bytes();d=gzip.decompress(buf)
    need(P(buf)==info['pinsGzip']and P(d)==info['pinsRaw'],'literal old independently observed whole ZIP member map')
    v=raw.strict(d);pins=v['members']
    need(v['independentReceipt']==info['independentReceipt']=={'bytes':255473,'sha256':'ab216ac40c482a2c51fe112c1ae271a405da358b3667f084593325b08fd8f7bd'},'exact actual previous independent result')
    need(info['original']=={'run':52723094718,'job':163173987061,'artifact':18229865451,'terminal':'SUCCESS','archive':{'bytes':427291,'sha256':'15c2d424fea53d922fb27b2f1dca6907c45003b863eba225d68ab4bf2952e6bb'},'log':{'bytes':359802,'sha256':'1a5e32ad1a1d3c1d98ebb4881938b87c43074fa57715f1b6f98eaf8cca880182'}}==v['original'],'exact previous actual old artifact/log origin')
    need(v['helper']==info['helper']=={'commit':'a232e404c98605c06f14fa53a438f551a423cea3','tree':'d4c227a924414aba084e4178be423a6706bee7ad'}and v['canonical']==info['canonical']=={'commit':'5134efd9b883f93dea8a60bb6629c37dfccf39ee','tree':'3c7f7c348218fc70bccb0d522f438f1f5fbedce0'},'exact previous source identities')
    need(type(pins)is dict and len(pins)==609 and all(type(p)is dict and set(p)=={'bytes','sha256'}and type(p['bytes'])is int and p['bytes']>=0 and re.fullmatch('[0-9a-f]{64}',p['sha256'])for p in pins.values()),'all 609 archived original member pins')
    need(all(not PurePosixPath(n).is_absolute()and PurePosixPath(n).as_posix()==n and '..'not in PurePosixPath(n).parts for n in pins),'all safe archive names')
    manifest=''.join(f'{p["sha256"]}  ./{n}\n'for n,p in sorted(pins.items())if n!='SHA256SUMS').encode()
    need(P(manifest)==pins['SHA256SUMS']==info['manifest']=={'bytes':68004,'sha256':'2b7cee292f93edba5108aba4d2c7e15382f1b95d212f8b370beaef337f9a1f05'},'exact original 608 digest manifest rebuilt')
    need(info['verified']==pins['verified.json']=={'bytes':137460,'sha256':'21cf12823c6b54075c9f65f7e2fb3c56e5d9bd15bb3a882543046a3523c171a2'},'exact archived original verified receipt')
    need(sum(n.startswith('raw/debug/current/')for n in pins)==136 and sum(n.startswith('raw/release/current/')for n in pins)==136 and sum(n.startswith('raw/debug/retained/')for n in pins)==128 and sum(n.startswith('raw/release/retained/')for n in pins)==128,'exact independent old raw scope')
    return info,pins,manifest
def verify_old_archive(path):
    info,pins,manifest=old_pins()
    need(path.is_file()and not path.is_symlink(),'one exact original archived old ZIP')
    buf=path.read_bytes()
    need(P(buf)==info['original']['archive'],'exact genuine original provider outer ZIP bytes')
    with zipfile.ZipFile(io.BytesIO(buf))as z:
        entries=z.infolist()
        need(len(entries)==609==len({i.filename for i in entries})and z.testzip()is None,'all original 609 ZIP CRC and unique member names')
        data={}
        for i in entries:
            n=PurePosixPath(i.filename)
            need(not i.is_dir()and not n.is_absolute()and n.as_posix()==i.filename and '..'not in n.parts and (i.external_attr>>16)&0o170000 not in (0o120000,0o040000),'only original safe regular ZIP members')
            data[i.filename]=z.read(i)
    need(set(data)==set(pins),'all original 609 archive members exact, no extra')
    for n,b in data.items():need(P(b)==pins[n],'exact genuinely old independently observed original member '+n)
    need(data['SHA256SUMS']==manifest and data['verify.exit']==b'0\n','literal actual archived old verifier success and whole608 digest rows')
    return info,pins,data
class ArchivePath:
    """Read-only actual original ZIP member view, no extraction or mutation."""
    def __init__(self,files,name=''):self.files=files;self.p=name
    def __truediv__(self,n):return ArchivePath(self.files,(self.p+'/' if self.p else '')+str(n))
    @property
    def name(self):return self.p.rsplit('/',1)[-1]
    def read_bytes(self):return self.files[self.p]
    def is_file(self):return self.p in self.files
    def is_symlink(self):return False
    def iterdir(self):
        prefix=(self.p+'/' if self.p else '')
        return iter(ArchivePath(self.files,prefix+n)for n in sorted({s[len(prefix):].split('/',1)[0]for s in self.files if s.startswith(prefix)}))
    def rglob(self,pattern):
        need(pattern=='*','all original prefinal paths')
        return iter(ArchivePath(self.files,n)for n in sorted(self.files)if not self.p or n.startswith(self.p+'/'))
    def relative_to(self,other):return PurePosixPath(self.p[len(other.p)+int(bool(other.p)):])
class OldOwner:
    def __init__(self,p):self.p=p
    def __truediv__(self,n):
        return self.p/('bound-source-pins.json' if n=='source-pins.json' else n)
def prior_replay(path):
    info,pins,data=verify_old_archive(path)
    orig_here=old.HERE;orig_path=raw.Path
    old.HERE=OldOwner(ArchivePath(data))
    raw.Path=lambda p:p if isinstance(p,ArchivePath)else orig_path(p)
    try:prior=old.verify(ArchivePath({n:b for n,b in data.items()if n not in ('verify.exit','SHA256SUMS')}))
    finally:
        old.HERE=orig_here;raw.Path=orig_path
    b=(json.dumps(prior,sort_keys=True,indent=2)+'\n').encode()
    need(b==data['verified.json']and P(b)==info['verified'],'literal entire genuine original old hosted gate replay')
    need(prior['status']=='PASS'and prior['actualOldApiCompileOnlyMissingProfiles']==2 and prior['actualCurrentWholeRaw']==272 and prior['actualPriorWholeRaw']==256 and prior['actualMarkerRowsPerProfile']==165 and prior['newAPIWasNotRun']is True and prior['prefinalFiles']==607,'actual genuine old missing API and all old positive controls')
    return prior
def verify(root,prior_root):
    need(prior_root.resolve()==(root/'prior-old.zip').resolve(),'original unchanged outer ZIP inside current proof')
    info,pins,prior_data=verify_old_archive(prior_root)
    b=(root/'old-archive-replay.json').read_bytes();need(b==prior_data['verified.json']and P(b)==info['verified'],'actual beforehand replay receipt exactly original old')
    prior=raw.strict(b);need(prior['status']=='PASS'and prior['actualCurrentWholeRaw']==272 and prior['actualPriorWholeRaw']==256 and prior['actualOldApiCompileOnlyMissingProfiles']==2 and prior['newAPIWasNotRun']is True,'actual old scope')
    raw.verify_oracle()
    need((root/'oracle-actual.json').read_bytes()==(HERE/'expected.json').read_bytes(),'literal current pure oracle')
    for a,s in [('bound-source-pins.json','source-pins.json'),*[(n,n)for n in ('base-source.sha256','canonical-source.sha256','preformat-source.sha256','normalized-source.sha256','helper-pins.sha256','fixture-pins.json','prior-r98-identity.json','prior-r98-compact.json.gz','expected.json','old-r99-identity.json','old-r99-archive-pins.json.gz','formatter-focus.json','product-pins.json','old-helper-pins.sha256','old-bound-source-pins.json')]]:
        need((root/a).read_bytes()==(HERE/s).read_bytes(),'literal current owner/source/previous receipt copy '+a)
    need((root/'source-before.json').read_bytes()==(root/'source-after.json').read_bytes(),'exact current source before and after')
    source=j(root/'source-before.json')
    need(source['allCurrentGitAndDiskLiteral']is True and source['baseRows']==410 and source['canonicalRows']==418 and source['currentRows']==len((root/'normalized-source.sha256').read_bytes().splitlines()),'actual complete normalized source closure')
    host=j(root/'host.json')
    need(set(host)=={'GITHUB_JOB','GITHUB_RUN_ATTEMPT','GITHUB_RUN_ID','GITHUB_SHA','RUNNER_ARCH','RUNNER_OS','GITHUB_WORKSPACE','RUNNER_TEMP','CARGO_TARGET_DIR'}and host['GITHUB_JOB']=='r99-cpu-corrected'and host['RUNNER_OS']=='Linux'and host['RUNNER_ARCH']=='X64'and host['GITHUB_SHA']==source['helper']['commit']and all(host[n].isdigit()for n in ('GITHUB_RUN_ID','GITHUB_RUN_ATTEMPT')),'actual current hosted identity')
    for n in ('GITHUB_WORKSPACE','RUNNER_TEMP','CARGO_TARGET_DIR'):
        need(host[n].startswith('/home/runner/')and '..'not in PurePosixPath(host[n]).parts,'actual safe runner path')
    need(host['CARGO_TARGET_DIR']==host['RUNNER_TEMP']+'/tria-r99-cpu-corrected-target','exact current target root')
    commands=cmd_rows()
    need((root/'commands.tsv').read_bytes()==('\n'.join(commands)+'\n').encode(),'all23 actual current commands')
    need(all(old.actual_exit(root,c.split('\t',1)[0])==0 for c in commands),'all23 actual current exit0')
    need(j(root/'official.json')=={'source':{'bytes':4490394,'sha256':'6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'},'modules':raw.OFFICIAL,'conceptOnlyNotAlgorithmParity':True},'same exact shared r188 concept reference')
    hist,r98=old.prior_reports()
    join={};rawpins={}
    for p in PROFILES:
        cap=root/'captures'/p
        green=compile_green((cap/'api.stdout').read_bytes(),(cap/'api.stderr').read_bytes(),host,p)
        selected={'legacy':raw.verify_public(cap/'legacy.stdout','legacy'),'desired':raw.verify_public(cap/'desired.stdout','desired')}
        for k in PRIVATE_NAMES:selected[k]=raw.verify_private(cap/(k+'.stdout'),k)
        for k in ('legacy',*PRIVATE_NAMES):
            need(selected[k]['markers']==prior['allLegacyActual'][p]['selectedRuntime'][k]['markers'],'literal genuinely old actual healthy/private marker rows '+p+'/'+k)
        r=root/'raw'/p
        l=raw.raw_inventory(r/'legacy','legacy');d=raw.raw_inventory(r/'desired','desired')
        need(len(l)==len(d)==136 and {n.replace('legacy-','desired-',1):v for n,v in l.items()}==d,'exact whole current legacy/desired mapped raw pins')
        for n in l:
            need((r/'legacy'/n).read_bytes()==(r/'desired'/n.replace('legacy-','desired-',1)).read_bytes()==prior_data['raw/'+p+'/current/'+n],'all literal old/current/desired raw '+p+'/'+n)
        lp={p+'/'+n:v for n,v in l.items()};dp={p+'/'+n:v for n,v in d.items()}
        need(lp==prior['rawPins'][p]['current'],'exact whole archived old raw pinned and current literal')
        for k,(_,n) in PRIOR_NAMES.items():
            q=raw.read_named(cap/(k+'.stdout'),n,'R98_FRUSTUM_')
            need(q['markers']==r98['actualMarkers'][p][k]==prior['allLegacyActual'][p]['selectedRuntime'][k]['markers'],'actual targeted R98 marker literal old and corrected '+p+'/'+k)
            selected[k]=q
        rd=r/'retained';retained={p+'/'+q.name:P(q.read_bytes())for q in rd.iterdir()if q.is_file()and not q.is_symlink()}
        want={n:v for n,v in r98['actualPrimaryRaw'].items()if n.startswith(p+'/')}
        need(len(retained)==len(list(rd.iterdir()))==128 and retained==want==prior['rawPins'][p]['retained'],'all exact adjacent R98 raw per profile')
        for n in retained:need((rd/n.split('/',1)[1]).read_bytes()==prior_data['raw/'+p+'/retained/'+n.split('/',1)[1]],'all exact original adjacent raw bytes')
        need(sum(len(v['markers'])for v in selected.values())==266,'95 current legacy/private +101 desired +70 adjacent markers')
        rawpins[p]={'legacy':lp,'desired':dp,'retained':retained}
        join[p]={'actualApi':green,'selectedRuntime':selected,'currentLegacyRaw':136,'currentDesiredRaw':136,'adjacentRaw':128,'allOldLegacyDesiredRawLiteral':True}
    for phase in ('legacy','desired','retained'):
        need({k.split('/',1)[1]:v for k,v in rawpins['debug'][phase].items()}=={k.split('/',1)[1]:v for k,v in rawpins['release'][phase].items()},'actual debug/release complete pins '+phase)
        for n in rawpins['debug'][phase]:
            n=n.split('/',1)[1];need((root/'raw'/'debug'/phase/n).read_bytes()==(root/'raw'/'release'/phase/n).read_bytes(),'actual cross profile bytes '+phase+'/'+n)
    want=set(META)
    for c in commands:
        name=c.split('\t',1)[0]
        for ext in ('stdout','stderr','exit'):want.add(f'captures/{name}.{ext}')
    for p in PROFILES:
        for phase,m in rawpins[p].items():
            want.update('raw/'+p+'/'+phase+'/'+n.split('/',1)[1]for n in m)
    got={q.relative_to(root).as_posix()for q in root.rglob('*')if q.is_file()}
    need(len(META)==26 and got==want and len(want)==895 and all(not(root/n).is_symlink()for n in got),'exact complete 895 prefinal members')
    return {'status':'PASS','source':source,'actualApiGreenCompileOnlyProfiles':2,'actualCurrentLegacyRaw':272,'actualCurrentDesiredRaw':272,'actualPriorAdjacentRaw':256,'actualMarkerRowsPerProfile':266,'actualCounterChartsPerProfile':31,'actualOldOriginalMembers':609,'actualOldOuterZipCRC609':True,'actualOldOriginalManifest':608,'actualOldArchiveExactAndReplayed':True,'newDesiredWholeRawLiteralToLegacyAndOriginalOld':True,'allCurrentAndRetainedProfileRawLiteral':True,'allCurrent':join,'rawPins':rawpins,'priorOriginal':info,'priorR98IndependentReceipt':hist['independentReceipt'],'prefinalFiles':895}
def self_test():
    # Structured green-only target metadata and both observed executable roots.
    w='/home/runner/work/tria-rs/tria-rs';t='/home/runner/work/_temp/tria-r99-cpu-corrected-target';host={'GITHUB_WORKSPACE':w,'CARGO_TARGET_DIR':t};name='r99_local_light_list_api'
    end={'reason':'build-finished','success':True}
    def artifact(p,path):
        return {'reason':'compiler-artifact','target':{'name':name,'kind':['test'],'crate_types':['bin'],'src_path':w+'/crates/tria-render/tests/'+name+'.rs','edition':'2024','doc':False,'doctest':False,'test':True},'manifest_path':w+'/crates/tria-render/Cargo.toml','package_id':'path+file://'+w+'/crates/tria-render#1.0.0','features':[],'fresh':False,'profile':{'opt_level':'3'if p=='release'else '0','debuginfo':0 if p=='release'else 2,'debug_assertions':p=='debug','overflow_checks':p=='debug','test':True},'executable':path,'filenames':[path]}
    enc=lambda arr:('\n'.join(json.dumps(x)for x in arr)+'\n').encode()
    q='0123456789abcdef';d=artifact('debug',t+'/debug/deps/'+name+'-'+q);r=artifact('release',t+'/release/build/tria-render/'+q+'/out/'+name+'-'+q)
    compile_green(enc([d,end]),b'',host,'debug');compile_green(enc([r,end]),b'',host,'release')
    variants=[]
    def bad(key,value):
        m=copy.deepcopy(d);m[key]=value;variants.append(([m,end],b'','debug'))
    bad('manifest_path','wrong');bad('package_id','wrong');bad('features',['foo']);bad('fresh',1)
    bad('filenames',[]);bad('executable',None);bad('profile',r['profile'])
    for p in (t+'/release/deps/'+name+'-'+q,t+'/debug/build/tria-render/'+q+'/out/'+name+'-1111111111111111',t+'/debug/other/'+name+'-'+q,t+'/debug/deps/'+name+'-short'):
        m=artifact('debug',p);variants.append(([m,end],b'','debug'))
    variants.extend([([d,d,end],b'','debug'),([d,{'reason':'build-finished','success':False}],b'','debug'),([{'reason':'compiler-message','message':{'level':'error'}},d,end],b'','debug'),([d,end],b'Running r99_local_light_list_api\n','debug'),([d,end],b'test result: ok. 1 passed\n','debug')])
    neg=0
    for a,s,p in variants:
        try:compile_green(enc(a),s,host,p)
        except ValueError:neg+=1
        else:raise ValueError('green compiler tamper accepted')
    need(neg==16 and len(cmd_rows())==23,'exact green parser controls')
    old_pins()
    return {'greenCompilerTamperDenials':neg,'oldPureParser':old.self_test(),'noRuntime':True}
if __name__=='__main__':
    if sys.argv[1:]==['--self-test']:print(json.dumps(self_test(),sort_keys=True))
    elif len(sys.argv)==3 and sys.argv[1]=='--prior-only':print(json.dumps(prior_replay(Path(sys.argv[2])),sort_keys=True,indent=2))
    else:print(json.dumps(verify(Path(sys.argv[1]),Path(sys.argv[2])),sort_keys=True,indent=2))
