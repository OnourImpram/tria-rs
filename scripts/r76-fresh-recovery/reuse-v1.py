#!/usr/bin/env python3
"""Reuse immutable V1 compiled Web bytes for the exact comment-only R76 V2 SDK.
No compiler, pack, fixture execution, or claim of a successful V1 source SDK job.
"""
import argparse,hashlib,json,os,re,subprocess,sys,tarfile,io
from pathlib import Path
V1='a5deffb5e4ad1ce30b02f61d3c11fc280b8462b8'
V1_TREE='70779d7cb054744ccf9e22df76123a0d575a5d99'
V1_HELPER='94aec799cdba6c8443311d88a5e900873ea32835'
V1_HELPER_TREE='e096c0e2e74fdb0bce56e8d1f40eac6ff9182802'
V2='2ead4d226bcc9eb415795bbceb3924bd03ffd0e5'
V2_TREE='3b602f13b79bcbd39344283eb0e6a81f3b66b46d'
TYPE='packages/tria-web/src/types.ts'
V1_TYPE='8b3b4f2f596451a4dae1ac9a96ef1440e37f7e79b14cc6122085fe769b0e64d4'
V2_TYPE='f5580adfd6398e0f91f1aa02232b6eeaadb3d437faf06d099d7f8a2afe51ff95'
PUBLIC='scripts/r76-fresh-recovery/producer-v1.json'
PUBLIC_SHA='501c788a81a3ec9b0c5555cbf6f60555ed2f972f6405a3c556971cb3c7027d76'
INTERNAL='dist/r76-combined-fresh-web/'
COPY_LOGS=('build.log','verify.log','source-pin.txt','checkout.txt',
           'gpu-clippy.command.txt','gpu-clippy.exit','gpu-clippy-tee.exit','gpu-clippy.log')
CLOSURES={
 'web':(290,'de2d90e5326d695413e9a051f3058ea31a3f32be670458ac942c8fbc264a810a'),
 'studio':(231,'0d2bf5d4879875ff72a8f8acc2d486d6000a3530c5a3e5a58e72a860d1c9d225'),
 'crates':(772,'295da52ec842f0a1a577ffdd61b21e9f17d30f2a4ed67da112d225ca306651f6')}
def require(ok,msg):
    if not ok:raise ValueError(msg)
def h(b):return hashlib.sha256(b).hexdigest()
def m(b):return {'bytes':len(b),'sha256':h(b)}
def canon(x):return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=True).encode()
def dump(x):return (json.dumps(x,sort_keys=True,indent=2)+'\n').encode()
def unique(pairs):
    d={}
    for k,v in pairs:
        require(k not in d,'duplicate JSON key '+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=unique)
def inventory(root):
    out={}
    for p in sorted(root.rglob('*')):
        require(not p.is_symlink(),'unsafe reused prior file '+str(p.name))
        if p.is_dir():continue
        require(p.is_file(),'unsafe reused prior member')
        out[p.relative_to(root).as_posix()]=m(p.read_bytes())
    return out
def package(tar,report):
    data=tar.read_bytes();r=load(report.read_bytes())
    require(r['archiveBytes']==len(data) and r['archiveSha256']==h(data),'prior/current package exact archive')
    members={}
    with tarfile.open(fileobj=io.BytesIO(data),mode='r:gz') as t:
        for i in t:
            n=i.name.removeprefix('package/')
            require(i.isfile() and i.name.startswith('package/') and '..' not in Path(n).parts and not Path(n).is_absolute() and n not in members,'safe unique package member')
            members[n]=t.extractfile(i).read()
    require(len(members)==70 and r['unpackedBytes']==sum(map(len,members.values())) and {v['path']:(v['bytes'],v['sha256']) for v in r['files']}=={n:(len(b),h(b)) for n,b in members.items()},'exact all70 package bytes')
    return r,members
def validate(repo,prior,out,mode):
    repo,prior,out=repo.resolve(),prior.resolve(),out.resolve()
    g=lambda *a:subprocess.check_output(['git','-C',str(repo),*a])
    show=lambda c,n:g('show',c+':'+n)
    head,headtree,parent,tree=g('rev-parse','HEAD','HEAD^{tree}','HEAD^','HEAD^^{tree}').decode().splitlines()
    require(head==os.environ['GITHUB_SHA'] and (parent,tree)==(V2,V2_TREE),'exact V2 helper checkout/parent')
    require(g('show','-s','--format=%H %T %P',V2).decode().strip()==' '.join((V2,V2_TREE,V1)) and
            g('rev-parse',V1+'^{tree}').decode().strip()==V1_TREE,'exact V1 product and direct V2 lineage')
    require(g('diff','--name-status','--no-renames',V1,V2).decode()=='M\t'+TYPE+'\n','only comment file changed')
    old,new=show(V1,TYPE),show(V2,TYPE)
    lines=(b'  /** Number of Gaussian splats in the successfully decoded cloud. */\n',
           b'  /** Version of the admitted standalone SPZ file, always 3. */\n')
    require(h(old)==V1_TYPE and h(new)==V2_TYPE and (repo/TYPE).read_bytes()==new and all(new.count(x)==1 for x in lines)
            and new.replace(lines[0],b'').replace(lines[1],b'')==old,'literal two JSDoc insertion inverse exact')
    public=(repo/PUBLIC).read_bytes()
    require(h(public)==PUBLIC_SHA and public==show(head,PUBLIC),'exact publicly sanitized prior producer receipt')
    rec=load(public)
    require(rec['schema']=='tria-r76-web-producer-v1' and rec['provider']['jobConclusion']=='failure' and rec['provider']['sdkStepExit']==1 and rec['source']=={'commit':V1,'tree':V1_TREE} and rec['helper']=={'commit':V1_HELPER,'tree':V1_HELPER_TREE},'honest prior failure and source identity')
    require(len(rec['archiveMembers'])==29 and inventory(prior)==rec['archiveMembers'],'exact all29 prior original extracted bytes')
    E=prior/INTERNAL
    require((E/'checkout.txt').read_bytes()==(V1_HELPER+'\n').encode() and (E/'sdk.exit').read_bytes()==b'1\n' and
            all((E/n).read_bytes()==b'0\n' for n in ('sdk-tee.exit','npm-consumer.exit','npm-consumer-tee.exit','gpu-clippy.exit','gpu-clippy-tee.exit')),'actual V1 source/package/Clippy exits')
    # The sibling V1 producer commit was already independently direct-verified;
    # its actual immutable checkout source-pin is retained and verified here.
    require((E/'source-pin.txt').read_text().splitlines().count(' '.join((V1_HELPER,V1_HELPER_TREE,V1)))==1 and
            (E/'source-pin.txt').read_text().splitlines().count(V1+' '+V1_TREE+' aa06725f88df3a55b2170b080cda7d7ff3af7955')==1,
            'literal original actual producer helper and product source rows')
    sdk=(E/'sdk.log').read_text()
    for k,v in {'tests':673,'suites':0,'pass':672,'fail':1,'cancelled':0,'skipped':0,'todo':0}.items():
        require(re.findall(r'^ℹ '+k+r' (\d+)$',sdk,re.M)==[str(v)],'exact V1 failure source totals')
    require(len(re.findall(r'^[ \t]*✔ ',sdk,re.M))==672 and re.findall(r'^✖ ([^\n]+) \([\d.]+ms\)$',sdk,re.M)==[rec['actualSdk']['soleFailed']]*2 and
            re.findall(r"^  \+   'types.d.ts: ([^']+)'[,]?$",sdk,re.M)==['    readonly count: number;','    readonly version: 3;'],'prior exact 2 missing comments only')
    sys.path.insert(0,str(repo/'scripts'))
    from package import project
    from artifact_inputs import input_snapshot,verify_binding
    names={n for n,_ in project(repo,rebuilding_web=True)}
    snapshots={}
    for kind,(count,digest) in CLOSURES.items():
        snap=input_snapshot(repo,names,kind);fs=snap['files']
        require(len(fs)==count and snap['sha256']==h(canon(fs))==digest and all(h(show(V1,n))==h(show(V2,n))==h(show(head,n))==h((repo/n).read_bytes())==d for n,d in fs.items()),'exact unchanged '+kind+' source closure V1→V2')
        snapshots[kind]={'count':count,'sha256':digest,'namesSha256':h(canon(sorted(fs)))}
    wasm=repo/'packages/tria-web/wasm'
    binding=(prior/'packages/tria-web/wasm/BUILD_BINDING.json').read_bytes();b=load(binding)
    require(m(binding)==rec['binding'] and b['mode']=='fresh_build' and b['kind']=='web' and b['inputs']==input_snapshot(repo,names,'web') and b['outputs']==rec['outputs'] and len(b['outputs'])==11,'exact prior actual source-bound binding (no reseal)')
    for n,d in b['outputs'].items():
        data=(prior/n).read_bytes() if n in rec['generated'] else show(V2,n)
        require(h(data)==d,'prior exact compiled output '+n)
        if n not in rec['generated']:require((repo/n).read_bytes()==data==show(V1,n),'unchanged notice output')
    require(len(rec['generated'])==10 and {n for n in rec['archiveMembers'] if n.startswith('packages/tria-web/wasm/')}==set(rec['generated']),'complete 10 generated prior outputs')
    stamp=(prior/'packages/tria-web/wasm/SOURCES.sha256').read_bytes()
    require(stamp==''.join(f'{d}  {n}\n' for n,d in sorted({**b['inputs']['files'],**b['outputs']}.items())).encode(),'exact prior 301-row source/output stamp')
    prepackage,old_members=package(E/'npm/tria-rs-web-1.0.0.tgz',E/'npm/web-package-report.json')
    require(h(canon({n:v for n,v in prepackage.items() if n.endswith('Witness') and n not in ('positionRangeWitness','spzV3Witness')}))==rec['actualCanonical']['retainedWitnessSha256'],'prior 41 witness digest')
    origin={'schema':'tria-r76-web-reuse-origin-v2','scope':'actual V1 compiled Web reused after literal TypeScript comment-only V2; V1 whole SDK remained failed',
            'current':{'source':V2,'tree':V2_TREE,'helper':head,'helperTree':headtree,
                       'runId':int(os.environ['GITHUB_RUN_ID']),'attempt':int(os.environ['GITHUB_RUN_ATTEMPT']),'job':os.environ['GITHUB_JOB']},
            'producer':{'source':rec['source'],'helper':rec['helper'],'provider':rec['provider'],'receipt':m(public)},
            'closures':snapshots,'generated':rec['generated'],'binding':rec['binding'],'freshRustRebuild':False,'sourceCommentOnly':True,
            'priorSdk':rec['actualSdk'],'priorCanonical':{k:v for k,v in rec['actualCanonical'].items() if k!='rawGroups'}}
    require(origin['current']['runId']>0 and origin['current']['attempt']>0 and origin['current']['job']=='fresh-web' and origin['current']['runId']!=rec['provider']['run'],'distinct recovery host; previous producer remains prior')
    if mode=='adopt':
        require(not g('status','--porcelain','--untracked-files=all'),'clean current source before reused compiled outputs')
        # Copy only the exact 10 immutable compiled-output members; no manual build stamp.
        for n,pin in rec['generated'].items():
            dest=repo/n;data=(prior/n).read_bytes()
            require(dest.is_file() and not dest.is_symlink() and m(data)==pin,'safe exact prior generated bytes')
            dest.write_bytes(data)
        d=out/'producer-v1';d.mkdir(parents=True,exist_ok=False)
        for n in COPY_LOGS:(d/n).write_bytes((E/n).read_bytes())
        (out/'build-origin.json').write_bytes(dump(origin))
    else:
        require((out/'build-origin.json').read_bytes()==dump(origin) and inventory(out/'producer-v1')=={n:rec['archiveMembers'][INTERNAL+n] for n in COPY_LOGS},'exact immutable retained previous producer logs/origin')
        current_report,current_members=package(out/'npm/tria-rs-web-1.0.0.tgz',out/'npm/web-package-report.json')
        require(set(current_members)==set(old_members),'same full current package inventory')
        delta=sorted(n for n in current_members if current_members[n]!=old_members[n])
        require(delta==['dist/types.d.ts','src/types.ts'],'only the two TypeScript comment-bearing package members change')
        a,b2=old_members['dist/types.d.ts'],current_members['dist/types.d.ts']
        emitted=tuple(b'  '+x for x in lines)
        require(current_members['src/types.ts']==new and old_members['src/types.ts']==old and all(b2.count(x)==1 for x in emitted) and b2.replace(emitted[0],b'').replace(emitted[1],b'')==a,'literal compiler declaration doc comment inverse')
        require({n:v for n,v in current_report.items() if n.endswith('Witness')}=={n:v for n,v in prepackage.items() if n.endswith('Witness')},'all43 actual canonical previous/current semantic witnesses identical')
        (out/'reuse-verified.json').write_bytes(dump({'allExact':True,'origin':m((out/'build-origin.json').read_bytes()),'currentArchive':m((out/'npm/tria-rs-web-1.0.0.tgz').read_bytes()),'priorArchive':rec['actualCanonical']['archive'],'packageDelta':delta,'currentWitnesses':43,'retainedWitnesses':41,'sameCompiledWebBytes':True,'noNewRustCompile':True}))
    require({p.relative_to(repo).as_posix():m(p.read_bytes()) for p in wasm.iterdir()}==rec['generated'],'complete identical current generated output directory')
    verify_binding(repo,{n for n,_ in project(repo)},'web',b,{n:repo/n for n in b['outputs']})
    print('R76 V2 exact prior V1 Web compiled output '+mode+' PASS (no new Rust compilation)')
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--repo',required=True,type=Path);p.add_argument('--prior',required=True,type=Path);p.add_argument('--out',required=True,type=Path);p.add_argument('--mode',required=True,choices=('adopt','verify'))
    a=p.parse_args();validate(a.repo,a.prior,a.out,a.mode)
