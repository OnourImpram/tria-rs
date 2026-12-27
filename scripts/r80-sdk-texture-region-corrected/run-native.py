#!/usr/bin/env python3
"""Exact R80 old-native controls reused, new direct source four-profile actual proof."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path,PurePosixPath

def need(x,m):
    if not x:raise ValueError(m)
def H(b):return hashlib.sha256(b).hexdigest()
def pair(b):return {'bytes':len(b),'sha256':H(b)}
def uq(rows):
    d={}
    for n,v in rows:
        need(n not in d,'duplicate JSON key '+n);d[n]=v
    return d
def J(b):return json.loads(b,object_pairs_hook=uq,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def dump(p,x):p.write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def blob(r,rev,n):return git(r,'show',rev+':'+n)
def inventory(r):
    d={};need(r.is_dir() and not r.is_symlink(),'exact original artifact dir')
    for p in sorted(r.rglob('*')):
        need(not p.is_symlink(),'artifact symlink')
        if p.is_dir():continue
        n=p.relative_to(r).as_posix();q=PurePosixPath(n)
        need(p.is_file() and not q.is_absolute() and '..' not in q.parts and n not in d,'safe artifact member')
        d[n]=pair(p.read_bytes())
    return d
def source(a,o):
    r=a.repo;helper=r/'scripts/r80-sdk-texture-region-corrected'
    pins=J((helper/'source-pins.json').read_bytes());old=J((helper/'old-native-controls.json').read_bytes())
    need(pins['schema']=='tria-r80-sdk-native-corrected-source-v1','exact source binding')
    want=pins['chain']
    need(want==[
        [a.source,a.source_tree],[a.preformat,a.preformat_tree],
        ['945b3df848d97765d74be01420bf1ff7710e8a65','97136e91257989af5ece48be139bc3da79e54884'],
        ['aee7c37ea6ec578dee799097fe0ab5b569d3ded1','d8b9a8181076afda566c9b29bdca7289424b5d82']
    ],'exact canonical/preformat/normalized lineage')
    h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    need(h==os.environ['GITHUB_SHA'] and git(r,'rev-list','--parents','-n1','HEAD').decode().split()==[h,a.source],'exact current helper sole normalized parent')
    for i,(c,tr) in enumerate(want):
        need(git(r,'rev-parse',c+'^{tree}').decode().strip()==tr,'exact source tree')
        if i+1<len(want):need(git(r,'rev-list','--parents','-n1',c).decode().split()==[c,want[i+1][0]],'exact source sole parent')
    need(not git(r,'status','--porcelain','--untracked-files=all'),'clean helper checkout')
    for n,k in pins['normalized'].items():
        b=(r/n).read_bytes();need(pair(b)==k and b==blob(r,a.source,n)==blob(r,h,n),'exact normalized source '+n)
    need(set(old['source']['fixtures'])==set(pins['oldFixturePaths']),'exact old source inventory')
    for n,k in old['source']['fixtures'].items():
        need(pair(blob(r,want[2][0],n))==k,'exact old canonical fixture '+n)
    for n in pins['byteIdenticalFixtures']:
        need(blob(r,want[2][0],n)==blob(r,a.source,n),'retained immutable nonformatted fixture '+n)
    guard='scripts/verify-r80-texture-region.py'
    need(pair((r/guard).read_bytes())=={'bytes':15597,'sha256':'c534163b612a17eaf1c77405abc570552f80e6706e18239127943d2874bb7b86'},'exact frozen guard')
    for line in (helper/'helper-pins.sha256').read_text().splitlines():
        digest,n=line.split('  ',1);need(re.fullmatch('[a-f0-9]{64}',digest) and H((helper/n).read_bytes())==digest,'exact helper pin '+n)
    dump(o/'source-pin.json',{'helper':h,'tree':t,'chain':want,'normalized':pins['normalized'],'oldSource':old['source'],'guard':pair((r/guard).read_bytes())})
    g={'__name__':'guard'};exec(compile((r/guard).read_bytes(),guard,'exec'),g)
    return old,g
def captured(a,o,name,cmd):
    p=subprocess.run(cmd,cwd=a.repo,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
    (o/(name+'.stdout')).write_bytes(p.stdout)
    (o/(name+'.stderr')).write_bytes(p.stderr)
    (o/(name+'.exit')).write_text(str(p.returncode)+'\n')
    dump(o/(name+'.command.json'),{'argv':cmd,'cwd':str(a.repo),'exit':p.returncode})
    return p
def verify_old(a,o,old,g):
    need(old['schema']=='tria-r80-sdk-native-old-immutable-controls-v1' and old['oldProvider']['run']==52103142136 and old['oldProvider']['artifact']==17974040708 and old['oldProvider']['conclusion']=='success','actual admitted prior native provider')
    need(inventory(a.old)==old['members'] and len(old['members'])==56,'every exact old original extracted raw member')
    m=J((a.old/'manifest.json').read_bytes());need(m['files']=={k:v for k,v in old['members'].items() if k!='manifest.json'},'exact old raw manifest')
    need(J((a.old/'source-pin.json').read_bytes())==old['source'] and J((a.old/'summary.json').read_bytes())=={'classification':'confirmed_guarded_red','lane':'native','failedGuards':[]},'old actual source and summary')
    proofs={}
    for features in ('base','assets'):
        for profile in ('debug','release'):
            for kind in ('compile','healthy'):
                n='native-'+features+'-'+profile+'-'+kind
                raw=(a.old/(n+'.stdout')).read_bytes();err=(a.old/(n+'.stderr')).read_bytes();ex=(a.old/(n+'.exit')).read_bytes()
                v=g['native_compile'](raw,err,int(ex)) if kind=='compile' else g['native_host'](raw,err,int(ex),'red')
                v.update(exitSha256=H(ex),stderrBytes=len(err),stderrSha256=H(err))
                need(v==old['actualProofs'][n]==J((a.old/(n+'.receipt.json')).read_bytes()),'exact prior raw proof '+n)
                proofs[n]=v
    need(len(proofs)==8,'all four old profile controls and missing diagnostics')
    dump(o/'old-replayed.json',{'allExact':True,'origin':old['oldProvider'],'source':old['source'],'members':old['members'],'proofs':proofs,'priorIndependentOriginalReceipt':old['independentOriginalReceipt']})
    return proofs
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('repo','old','out'):p.add_argument('--'+n,required=True,type=Path)
    for n in ('source','source-tree','preformat','preformat-tree'):p.add_argument('--'+n,required=True)
    a=p.parse_args()
    for n in ('repo','old','out'):setattr(a,n,getattr(a,n).resolve())
    need(not a.out.exists() and not a.out.is_relative_to(a.repo) and not a.old.is_relative_to(a.repo),'fresh external evidence paths')
    o=a.out;o.mkdir(parents=True);success=False
    try:
        old,g=source(a,o);prev=verify_old(a,o,old,g)
        for n,cmd in (('rustc',['rustc','-vV']),('cargo',['cargo','--version'])):
            c=captured(a,o,n,cmd);need(c.returncode==0 and not c.stderr and c.stdout.startswith((n+' 1.101.0 ').encode()),'actual pinned Rust toolchain')
        proofs={}
        for features in ('base','assets'):
            for profile in ('debug','release'):
                cmd=['cargo','test','--locked','--manifest-path','crates/tria-wasm/Cargo.toml','--lib','--no-default-features']
                if features=='assets':cmd+=['--features','assets']
                if profile=='release':cmd+=['--release']
                n='native-'+features+'-'+profile
                c=captured(a,o,n,cmd+['r80_texture_region_native_','--','--show-output','--test-threads=1'])
                v=g['native_host'](c.stdout,c.stderr,c.returncode,'green')
                v.update(exitSha256=H((o/(n+'.exit')).read_bytes()),stderrBytes=len(c.stderr),stderrSha256=H(c.stderr))
                need(v['markers'].count(prev[n+'-healthy']['markers'][0])==1 and v['passed']==4,'literal retained actual old native control '+n)
                dump(o/(n+'.receipt.json'),v);proofs[n]=v
        need(len(proofs)==4,'actual four corrected profiles')
        status=git(a.repo,'status','--porcelain','--untracked-files=all');(o/'checkout-status-after.txt').write_bytes(status);need(not status,'exact source unchanged')
        dump(o/'native-join.json',{'allExact':True,'source':J((o/'source-pin.json').read_bytes()),'oldOriginal':old['oldProvider'],'allFourProfiles':True,'testsPerProfile':4,'retainedOldControls':True,'proofs':proofs})
        dump(o/'summary.json',{'classification':'no_gap_observed','scope':'native','allExact':True});success=True
    except Exception as e:
        dump(o/'summary.json',{'classification':'inconclusive','scope':'native','error':str(e),'type':type(e).__name__})
    finally:
        if not (o/'checkout-status-after.txt').exists():(o/'checkout-status-after.txt').write_bytes(git(a.repo,'status','--porcelain','--untracked-files=all'))
        dump(o/'manifest.json',{'scope':'R80 corrected native actual complete or partial','files':inventory(o)})
        print((o/'summary.json').read_text(),end='')
    raise SystemExit(0 if success else 1)
if __name__=='__main__':main()
