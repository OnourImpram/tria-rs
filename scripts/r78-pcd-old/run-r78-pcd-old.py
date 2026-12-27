#!/usr/bin/env python3
"""Exact test-first PCD old baseline; one pinned official tar, old compile not runtime."""
import argparse,hashlib,json,os,re,subprocess,sys,tarfile,tempfile
from pathlib import Path
BASE='860977d59977eb43b973dde5b2b6e5995aa0b95c';TREE='fd949c44a2362553485cae86de718d832626a163'
TAR_SHA='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'
MEMBERS={'package.json':'6595de72a88438f4ce1798ec9ac5b668eb9b0ba5a10d444b1b5af08e8f171196','LICENSE':'8b378ebe60e2fe500158cb0ac71cb5e8b7d92953c2abcc63a0eb90499653b5bc','build/three.module.js':'39285d39d35cc2200d6f702a4ecdd72289ee905fdc47efee823b3b254221e25d','build/three.core.js':'d1b39908842386771ba74ea324af1e0e9778f9c3667a95fb2e4bef07038519a7','examples/jsm/loaders/PCDLoader.js':'5931640bfcba801effbf6d6c5e73fdb318488d310dff14bf46aea016e867bf79'}
def req(ok,m):
    if not ok:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def meta(b):return dict(bytes=len(b),sha256=sha(b))
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def git(r,*args):return subprocess.check_output(['git','-C',str(r),*args])
def capture(out,n,argv,r):
    argv=list(map(str,argv));p=subprocess.run(argv,cwd=r,capture_output=True,check=False);(out/(n+'.stdout')).write_bytes(p.stdout);(out/(n+'.stderr')).write_bytes(p.stderr);(out/(n+'.exit')).write_text(f'{p.returncode}\n');dump(out/(n+'.command.json'),dict(argv=argv,cwd=str(r),exit=p.returncode));return p.returncode,p.stdout,p.stderr
def replay(out,n,kind,h,r):
    rc,_,err=capture(out,n+'.guard',[sys.executable,'-B',h/'verify-r78-pcd.py','--kind',kind,'--stdout',out/(n+'.stdout'),'--stderr',out/(n+'.stderr'),'--exit',out/(n+'.exit'),'--oracle',h/'wire-oracle.json','--out',out/(n+'.receipt.json')],r)
    req(rc==0,f'actual {n} guard failed: '+err.decode(errors='replace'));return json.loads((out/(n+'.receipt.json')).read_bytes())
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','out','three-tar'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();out=a.out.resolve();tar=a.three_tar.resolve();h=r/'scripts/r78-pcd-old';req(not out.exists(),'fresh evidence');out.mkdir(parents=True)
    rc=1
    try:
        pin=json.loads((h/'source-pins.json').read_bytes());req(pin['base']==BASE and pin['baseTree']==TREE,'exact accepted R77 main')
        head,tree,parent=git(r,'show','-s','--format=%H %T %P','HEAD').decode().strip().split();req(head==os.environ.get('GITHUB_SHA') and parent==pin['canonical'],'actual direct helper parent')
        req(git(r,'show','-s','--format=%H %T %P',parent).decode().strip()==f"{parent} {pin['canonicalTree']} {BASE}" and git(r,'rev-parse',BASE+'^{tree}').decode().strip()==TREE,'exact canonical sole accepted parent')
        req(not git(r,'diff','--name-only',parent,head,'--','crates','packages','docs','Cargo.toml','Cargo.lock') and not git(r,'status','--porcelain'),'helper-only and clean checkout')
        for name,m in pin['files'].items():req(meta((r/name).read_bytes())==m and git(r,'show',parent+':'+name)==git(r,'show',head+':'+name)==(r/name).read_bytes(),'owner exact test fixture '+name)
        for name,m in pin['unchanged'].items():req(meta((r/name).read_bytes())==m and git(r,'show',BASE+':'+name)==git(r,'show',parent+':'+name)==(r/name).read_bytes(),'retained old source '+name)
        dump(out/'source-pin.json',dict(helper=head,helperTree=tree,**pin))
        for n,args,prefix in [('rustc',['rustc','-Vv'],b'rustc 1.101.0 '),('cargo',['cargo','-V'],b'cargo 1.101.0 '),('node',['node','--version'],b'v24.22.3\n')]:
            e,b,err=capture(out,n,args,r);req(e==0 and not err and b.startswith(prefix),'exact actual '+n)
        req(meta(tar.read_bytes())==dict(bytes=4490394,sha256=TAR_SHA),'one exact official npm tar')
        with tempfile.TemporaryDirectory(prefix='r78-pcd-official-') as temp:
            root=Path(temp)/'package';root.mkdir()
            with tarfile.open(tar,'r:gz') as t:
                names=t.getnames();req(all(names.count('package/'+n)==1 for n in MEMBERS),'exact unique official members')
                for n,digest in MEMBERS.items():
                    m=t.getmember('package/'+n);req(m.isfile(),'official regular file');b=t.extractfile(m).read();req(len(b)==m.size and sha(b)==digest,'official member '+n);p=root/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(b)
            dump(out/'official-pin.json',dict(tar=meta(tar.read_bytes()),members=MEMBERS))
            capture(out,'official',['node',h/'official-r188-pcd.mjs',root,r/'crates/tria/fixtures/r78-pcd',h/'wire-oracle.json'],r)
        compare=replay(out,'official','official',h,r)
        profiles={}
        for profile in ('debug','release'):
            cargo=['cargo','test','--locked','-p','tria']+(['--release'] if profile=='release' else [])
            capture(out,'healthy-'+profile,cargo+['--test','r78_pcd_legacy','--','--show-output','--test-threads=1'],r)
            capture(out,'missing-'+profile,cargo+['--test','r78_pcd_desired','--no-run','--message-format=json'],r)
            profiles[profile]={'healthy':replay(out,'healthy-'+profile,'legacy',h,r),'missing':replay(out,'missing-'+profile,'missing',h,r)}
        req(profiles['debug']['healthy']['markers']==profiles['release']['healthy']['markers'],'debug/release full previous controls exact')
        req(not git(r,'status','--porcelain'),'unchanged source checkout')
        dump(out/'join.json',dict(allExact=True,official=compare,profiles=profiles,missingApiOnly=True,desiredRuntimeExecuted=False,healthyControlsExact=True))
        dump(out/'summary.json',dict(classification='confirmed_guarded_missing_api',healthy=2,missing=2,officialRows=6,desiredRuntimeExecuted=False));rc=0
    except Exception as e:dump(out/'summary.json',dict(classification='inconclusive',type=type(e).__name__,error=str(e)))
    finally:dump(out/'manifest.json',dict(scope='R78 actual exact PCD old proof complete or inconclusive',files={p.relative_to(out).as_posix():meta(p.read_bytes()) for p in sorted(out.rglob('*')) if p.is_file() and not p.is_symlink()}))
    print((out/'summary.json').read_text(),end='');sys.exit(rc)
if __name__=='__main__':main()
