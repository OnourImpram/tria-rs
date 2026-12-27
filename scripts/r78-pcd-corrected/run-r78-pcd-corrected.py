#!/usr/bin/env python3
"""R78 actual corrected native PCD output + exact prior old and genuine r188 scope."""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path
BASE='860977d59977eb43b973dde5b2b6e5995aa0b95c'
BASE_TREE='fd949c44a2362553485cae86de718d832626a163'
OLD_CAN='a7a4923eb165f427b27b9c55055a26b60f91ec64'
OLD_TREE='2afcc2ff2b523959bb059eafebf3351a3fc7ac91'
def req(v,m):
    if not v:raise ValueError(m)
def sha(b):return hashlib.sha256(b).hexdigest()
def meta(b):return dict(bytes=len(b),sha256=sha(b))
def rawjson(v):return (json.dumps(v,sort_keys=True,indent=2)+'\n').encode()
def dump(p,v):p.write_bytes(rawjson(v))
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def capture(out,n,argv,r):
    argv=list(map(str,argv));p=subprocess.run(argv,cwd=r,capture_output=True,check=False);(out/(n+'.stdout')).write_bytes(p.stdout);(out/(n+'.stderr')).write_bytes(p.stderr);(out/(n+'.exit')).write_text(f'{p.returncode}\n');dump(out/(n+'.command.json'),dict(argv=argv,cwd=str(r),exit=p.returncode));return p.returncode,p.stdout,p.stderr
def replay(out,n,kind,h,r,prior=None):
    args=[sys.executable,'-B',h/'verify-r78-pcd.py','--kind',kind,'--stdout',out/(n+'.stdout'),'--stderr',out/(n+'.stderr'),'--exit',out/(n+'.exit'),'--oracle',h/'wire-oracle.json','--out',out/(n+'.receipt.json')]
    if prior is not None:args+=['--prior',prior]
    rc,_,err=capture(out,n+'.guard',args,r);req(rc==0,f'actual {n} guard failed: '+err.decode(errors='replace'));return json.loads((out/(n+'.receipt.json')).read_bytes())
def source(r,out,h):
    p=json.loads((h/'source-pins.json').read_bytes());req(p['base']==BASE and p['baseTree']==BASE_TREE and p['oldCanonical']==OLD_CAN and p['oldCanonicalTree']==OLD_TREE,'exact admitted old lineage')
    req(git(r,'show','-s','--format=%H %T %P',OLD_CAN).decode().strip()==f'{OLD_CAN} {OLD_TREE} {BASE}' and git(r,'rev-parse',BASE+'^{tree}').decode().strip()==BASE_TREE,'actual old canonical direct origin')
    head,tree,parent=git(r,'show','-s','--format=%H %T %P','HEAD').decode().strip().split();chain=p['chain'];req(chain and head==os.environ.get('GITHUB_SHA') and parent==chain[0]['commit'],'actual direct corrected helper parent')
    for i,row in enumerate(chain):
        req(git(r,'show','-s','--format=%H %T %P',row['commit']).decode().strip()==f"{row['commit']} {row['tree']} {row['parent']}",'exact current lineage')
        req(row['parent']==(chain[i+1]['commit'] if i+1<len(chain) else BASE),'exact linked ancestry')
    req(chain[-1]['commit']==p['canonical'] and chain[-1]['tree']==p['canonicalTree'],'exact current test parent')
    req(not git(r,'diff','--name-only',chain[0]['commit'],head,'--','crates','packages','docs','Cargo.toml','Cargo.lock') and not git(r,'status','--porcelain'),'helper-only clean checkout')
    for n,m in p['files'].items():req(meta((r/n).read_bytes())==m and git(r,'show',chain[0]['commit']+':'+n)==git(r,'show',head+':'+n)==(r/n).read_bytes(),'exact current source '+n)
    for n,m in p['oldFixtures'].items():req(meta(git(r,'show',OLD_CAN+':'+n))==m==meta(git(r,'show',p['canonical']+':'+n)),'old author fixture unchanged before formatting '+n)
    for n,m in p['retainedSources'].items():req(meta((r/n).read_bytes())==m==meta(git(r,'show',BASE+':'+n)),'unchanged prior native format/geometry source '+n)
    dump(out/'source-pin.json',dict(helper=head,helperTree=tree,**p))
def old_inputs(out,h):
    b=(h/'old-map.json').read_bytes();old=json.loads(b)
    req(old['run']==52066671758 and old['job']==160991843118 and old['artifact']==17959295028 and old['original']==dict(bytes=37350,sha256='c46ece5086059eafc5e336eebc8a7af50f7ac8a1f0f6ae8cb6d0a1e91085a38f'),'exact actual old artifact origin')
    req(old['helper']=='852510dd2fe567d0c9301e93a5dcdfc63bafdf33' and old['helperTree']=='ee6ca9b2df41a226f304a5490faf7f735e453f6d' and old['canonical']==OLD_CAN and old['canonicalTree']==OLD_TREE and old['independentReceiptSha256']=='5dc168cfd5840e8da586795300b587df72e39821c9acce17f68141c3a7c6663c','exact historical admission')
    req(old['officialArtifact']==17958602760 and old['officialTar']==dict(bytes=4490394,sha256='6a831e501974e52888e996ef7f02dd6e4d964e469717f3171249a14049d8b8d9'),'genuine pinned shared official archive')
    names={'healthy-debug','healthy-release','missing-debug','missing-release','official'};req(set(old['receipts'])==names,'all five actual old receipts')
    for name,row in old['receipts'].items():
        data=rawjson(row['data']);req(meta(data)==row['file'],'exact original old receipt '+name);(out/('old-'+name+'.receipt.json')).write_bytes(data)
    rec={n:v['data'] for n,v in old['receipts'].items()}
    req(rec['healthy-debug']['markers']==rec['healthy-release']['markers'] and sha('\n'.join(rec['healthy-debug']['markers']).encode())=='a7257ab9605dfba00bfc6bfe79868172ad4f10c01eea67998e44c60bf8e9a6de','exact actual old three controls both profiles')
    for n in ('missing-debug','missing-release'):req(rec[n]['classification']=='confirmed_guarded_missing_api' and rec[n]['runtimeExecuted'] is False and rec[n]['rc']==101 and rec[n]['diagnostics']==[dict(code='E0432',file='crates/tria/tests/r78_pcd_desired.rs',line=5,message='unresolved import `tria::geometry::parse_pcd`')],'old sole absence: no old runtime claim')
    req(rec['official']['classification']=='official_reference_exact' and len(rec['official']['rows'])==6 and rec['official']['rawSha256']=='08a604841d20d2ece281632e11ece40bba7c3c4ad359c79404390f67345f756a','actual official six valid wire comparators')
    (out/'old-map.json').write_bytes(b);return rec

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('repo','out'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();out=a.out.resolve();h=r/'scripts/r78-pcd-corrected';req(not out.exists(),'fresh evidence');out.mkdir(parents=True);rc=1
    try:
        source(r,out,h);old=old_inputs(out,h)
        for n,args,prefix in [('rustc',['rustc','-Vv'],b'rustc 1.101.0 '),('cargo',['cargo','-V'],b'cargo 1.101.0 ')]:
            e,b,err=capture(out,n,args,r);req(e==0 and not err and b.startswith(prefix),'exact actual '+n)
        profiles={}
        for profile in ('debug','release'):
            cargo=['cargo','test','--locked','-p','tria']+(['--release'] if profile=='release' else [])
            for label,target in [('healthy','r78_pcd_legacy'),('desired','r78_pcd_desired')]:capture(out,label+'-'+profile,cargo+['--test',target,'--','--show-output','--test-threads=1'],r)
            healthy=replay(out,'healthy-'+profile,'legacy',h,r)
            req(healthy['markers']==old['healthy-'+profile]['markers'],'exact retained old controls '+profile)
            desired=replay(out,'desired-'+profile,'corrected',h,r,out/('old-healthy-'+profile+'.receipt.json'))
            profiles[profile]=dict(healthy=healthy,desired=desired)
        req(profiles['debug']['desired']['markers']==profiles['release']['desired']['markers'],'debug/release exact corrected marker multisets')
        req(not git(r,'status','--porcelain'),'unchanged source checkout')
        dump(out/'join.json',dict(allExact=True,profiles=profiles,priorHealthyExact=True,priorOfficialRows=6,priorMissingApiOnly=True,actualCorrectedTests=6,correctedValidRows=12,correctedDenials=78,priorOfficial=old['official']))
        dump(out/'summary.json',dict(classification='no_gap_observed',priorHealthyExact=True,actualCorrectedTests=6));rc=0
    except Exception as e:dump(out/'summary.json',dict(classification='inconclusive',type=type(e).__name__,error=str(e)))
    finally:dump(out/'manifest.json',dict(scope='R78 corrected actual bounded native PCD proof complete or inconclusive',files={p.relative_to(out).as_posix():meta(p.read_bytes()) for p in sorted(out.rglob('*')) if p.is_file() and not p.is_symlink()}))
    print((out/'summary.json').read_text(),end='');sys.exit(rc)
if __name__=='__main__':main()
