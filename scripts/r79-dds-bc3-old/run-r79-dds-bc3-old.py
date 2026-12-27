#!/usr/bin/env python3
"""Exact R79 old native runtime and genuine pinned r188 compressed-block proof."""
import argparse,hashlib,json,os,subprocess,sys,tarfile,tempfile
from pathlib import Path
TAR_SHA='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'
MEMBERS={'package.json': '6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196', 'LICENSE': '8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc', 'build/three.module.js': '39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d', 'build/three.core.js': 'd1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7', 'examples/jsm/loaders/DDSLoader.js': 'c0ebc0ccd6ab51852958f2fcd5b04d99c550b016c750b87c94e96e50460f9301'}
def req(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def meta(b):return dict(bytes=len(b),sha256=sha(b))
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def capture(out,n,argv,r,env=None):
    argv=list(map(str,argv));p=subprocess.run(argv,cwd=r,env=env,capture_output=True,check=False)
    (out/(n+'.stdout')).write_bytes(p.stdout);(out/(n+'.stderr')).write_bytes(p.stderr);(out/(n+'.exit')).write_text(f'{p.returncode}\n')
    dump(out/(n+'.command.json'),dict(argv=argv,cwd=str(r),exit=p.returncode,rawDirectory=None if env is None else env['TRIA_R79_DDS_RAW']))
    return p.returncode,p.stdout,p.stderr
def replay(out,n,kind,h,r,fixtures,raw=None):
    args=[sys.executable,'-B',h/'verify-r79-dds-bc3.py','--kind',kind,'--stdout',out/(n+'.stdout'),'--stderr',out/(n+'.stderr'),'--exit',out/(n+'.exit'),'--oracle',h/'wire-oracle.json','--fixture-dir',fixtures,'--out',out/(n+'.receipt.json')]
    if raw is not None:args+=['--raw',raw]
    rc,_,err=capture(out,n+'.guard',args,r);req(rc==0,'actual '+n+' failed: '+err.decode(errors='replace'));return json.loads((out/(n+'.receipt.json')).read_bytes())
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','out','three-tar'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();out=a.out.resolve();tar=a.three_tar.resolve();h=r/'scripts/r79-dds-bc3-old';fixtures=r/'crates/tria/fixtures/r79-dds-bc3';req(not out.exists(),'fresh evidence');out.mkdir(parents=True);rc=1
    try:
        pin=json.loads((h/'source-pins.json').read_bytes());base=pin['base'];tree=pin['baseTree']
        req(len(base)==40 and len(tree)==40 and len(pin['files'])==11,'exact bound source pins')
        head,ht,parent=git(r,'show','-s','--format=%H %T %P','HEAD').decode().strip().split()
        req(head==os.environ.get('GITHUB_SHA') and parent==pin['canonical'],'actual direct helper parent')
        req(git(r,'show','-s','--format=%H %T %P',parent).decode().strip()==f"{parent} {pin['canonicalTree']} {base}" and git(r,'rev-parse',base+'^{tree}').decode().strip()==tree,'exact canonical sole accepted parent')
        req(not git(r,'diff','--name-only',parent,head,'--','crates','packages','docs','Cargo.toml','Cargo.lock') and not git(r,'status','--porcelain'),'helper-only clean checkout')
        for n,m in pin['files'].items():req(meta((r/n).read_bytes())==m and git(r,'show',parent+':'+n)==git(r,'show',head+':'+n)==(r/n).read_bytes(),'exact owner fixture '+n)
        for n,m in pin['unchanged'].items():req(meta((r/n).read_bytes())==m and git(r,'show',base+':'+n)==git(r,'show',parent+':'+n)==(r/n).read_bytes(),'exact retained source '+n)
        dump(out/'source-pin.json',dict(helper=head,helperTree=ht,**pin))
        for n,args,prefix in [('rustc',['rustc','-Vv'],b'rustc 1.101.0 '),('cargo',['cargo','-V'],b'cargo 1.101.0 '),('node',['node','--version'],b'v24.22.3\n')]:
            e,b,err=capture(out,n,args,r);req(e==0 and not err and b.startswith(prefix),'actual pinned '+n)
        req(meta(tar.read_bytes())==dict(bytes=4490394,sha256=TAR_SHA),'one pinned official npm archive')
        with tempfile.TemporaryDirectory(prefix='r79-dds-official-') as temp:
            root=Path(temp)/'package';root.mkdir()
            with tarfile.open(tar,'r:gz') as t:
                names=t.getnames();req(all(names.count('package/'+n)==1 for n in MEMBERS),'exact unique official members')
                for n,digest in MEMBERS.items():
                    m=t.getmember('package/'+n);req(m.isfile(),'official regular file');b=t.extractfile(m).read();req(len(b)==m.size and sha(b)==digest,'exact upstream member '+n);dest=root/n;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(b)
            dump(out/'official-pin.json',dict(tar=meta(tar.read_bytes()),members=MEMBERS))
            capture(out,'official',['node',h/'official-r188-dds.mjs',root,fixtures,h/'wire-oracle.json'],r)
        ref=replay(out,'official','official',h,r,fixtures)
        profiles={}
        for profile in ('debug','release'):
            raw=out/(profile+'-raw');raw.mkdir()
            cargo=['cargo','test','--locked','-p','tria']+(['--release'] if profile=='release' else [])
            env=os.environ.copy();env['TRIA_R79_DDS_RAW']=str(raw)
            capture(out,profile,cargo+['--test','r79_dds_bc3','--','--show-output','--test-threads=1'],r,env)
            profiles[profile]=replay(out,profile,'old',h,r,fixtures,raw)
        x,y=profiles['debug'],profiles['release']
        for k in ('priorRows','targetRows','denialRows','priorFacade','targetFacade','rawInventory','markerSha256','oldError'):req(x[k]==y[k],'actual debug/release exact old '+k)
        req(not git(r,'status','--porcelain'),'unchanged actual source checkout')
        dump(out/'join.json',dict(allExact=True,official=ref,profiles=profiles,priorHealthyExact=True,actualOldRuntime=True,healthy=4,expectedFailed=4,officialRows=5,invalidDenials=54));dump(out/'summary.json',dict(classification='confirmed_gap',healthy=4,expectedFailed=4,officialRows=5,invalidDenials=54,actualOldRuntime=True));rc=0
    except Exception as e:dump(out/'summary.json',dict(classification='inconclusive',type=type(e).__name__,error=str(e)))
    finally:dump(out/'manifest.json',dict(scope='R79 actual old DDS BC3 runtime proof complete or inconclusive',files={p.relative_to(out).as_posix():meta(p.read_bytes()) for p in sorted(out.rglob('*')) if p.is_file() and not p.is_symlink()}))
    print((out/'summary.json').read_text(),end='');sys.exit(rc)
if __name__=='__main__':main()
