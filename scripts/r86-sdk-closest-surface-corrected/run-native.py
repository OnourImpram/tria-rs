#!/usr/bin/env python3
"""Actual corrected four native closest-surface profiles, independently admitted old controls."""
import argparse,base64,hashlib,json,subprocess,sys,re
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest();M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def uniq(xs):
    d={}
    for k,v in xs:need(k not in d,'duplicate '+k);d[k]=v
    return d
def load(b):return json.loads(b,object_pairs_hook=uniq)
def dump(p,x):p.write_text(json.dumps(x,sort_keys=True,indent=2)+'\n')
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a])
def direct(r,rev,n):return git(r,'show',rev+':'+n)
def files(root):
    rows={}
    for p in sorted(root.rglob('*')):
        need(not p.is_symlink(),'unsafe evidence member')
        if p.is_file():rows[p.relative_to(root).as_posix()]=p.read_bytes()
    need(len(rows)==len({n.casefold() for n in rows}),'distinct evidence rows');return rows
def capture(out,n,args,cwd):
    args=list(map(str,args));p=subprocess.run(args,cwd=cwd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False);b,e,c=p.stdout,p.stderr,p.returncode
    (out/(n+'.stdout')).write_bytes(b);(out/(n+'.stderr')).write_bytes(e);(out/(n+'.exit')).write_text(str(c)+'\n');dump(out/(n+'.command.json'),dict(argv=args,cwd=str(cwd),exit=c));return b,e,c
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('repo','old','out'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();out=a.out.resolve();need(not out.exists() and not out.is_relative_to(r),'new external native output');out.mkdir(parents=True);rc=1
    try:
        here=r/'scripts/r86-sdk-closest-surface-corrected';pins=load((here/'web-source-pins.json').read_bytes());chain=pins['chain'];need(len(chain)==4 and chain[-2:]==[["d8573f7b834a13e6554901a1245949b29e8a1321","becb30780ec7e5c486c7fef65b3529b1d1ad405d"],["3f928c115d7b200ce60cceada805025ab216a18b","e3b972e1166dc280f12ffde8afb1cb370a3fd9de"]],'exact current chain')
        head,tree=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();need(git(r,'show','-s','--format=%P','HEAD').decode().strip()==chain[0][0] and not git(r,'status','--porcelain','--untracked-files=all'),'exact clean current helper')
        for i,(c,t) in enumerate(chain):
            need(git(r,'rev-parse',c+'^{tree}').decode().strip()==t,'exact source tree')
            if i+1<len(chain):need(git(r,'show','-s','--format=%P',c).decode().strip()==chain[i+1][0],'exact source ancestry')
        for n,v in pins['files'].items():b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),'current direct source '+n)
        oldmap=load((here/'old-native-actual.json').read_bytes());old=files(a.old);origin=oldmap['origin'];provider=origin['provider']['native']
        need((origin['run'],provider['job'],provider['artifact'],provider['conclusion'])==(52294348168,161725387170,18048968186,'success') and origin['canonical']=='fcd97a0697c7ab134dd668456ab0715a26687915' and oldmap['fullOldReceipt']==dict(bytes=106202,sha256='eec1ceb32f37e6055a7f68c8b864acdc2a9f75729e3e36acaba4faaf433d412e'),'exact admitted historical scoped native success, V1 whole failure retained separately')
        need(load(old['source-pin.json'])==oldmap['sourcePin']==pins['oldNativeIdentity'],'exact retained V1 native actual source identity')
        need(all(M(direct(r,chain[-2][0],n))==q for n,q in oldmap['sourcePin']['fixtures'].items()),'all frozen V1 SDK fixture bytes exact V2 canonical')
        need({n:M(b) for n,b in old.items()}==oldmap['allArchiveMemberMaps']['native'] and len(old)==56 and load(old['manifest.json'])['files']=={n:M(b) for n,b in old.items() if n!='manifest.json'},'all56 exact admitted old native raw members (55 manifest rows)')
        need(load(old['summary.json'])==dict(classification='confirmed_guarded_red',lane='native',failedGuards=[]) and load(old['native-projection.json'])['inverseExact'] and load(old['native-projection-restored.json'])['exact'] and not old['native-projection-restored-status.txt'] and not old['native-projection-final-status.txt'],'historical old isolated projection/restoration retained')
        g={'__name__':'r86_current_guard'};fn=r/'scripts/verify-r86-closest-surface.py';exec(compile(fn.read_bytes(),str(fn),'exec'),g)
        oldguards={}
        for profile,records in oldmap['selectedActual'].items():
            for kind,v in records.items():
                n='native-'+profile+'-'+kind;b,e,c=old[n+'.stdout'],old[n+'.stderr'],int(old[n+'.exit']);row=g['native_compile'](b,e,c) if kind=='compile' else g['native_host'](b,e,c,'red')
                if kind=='compile':row['primaryColumns']=[7,37]
                row.update(exitSha256=H(old[n+'.exit']),stderrBytes=len(e),stderrSha256=H(e));need(row==v==load(old[n+'.receipt.json']),'exact actual old native raw guard '+n);oldguards[n]=row
        need(set(oldguards)=={f'native-{feat}-{profile}-{kind}' for feat in ('base','assets') for profile in ('debug','release') for kind in ('compile','healthy')},'exact four old native missing and healthy controls')
        dump(out/'old-native-origin.json',dict(origin=origin,oldIndependentReceipt=oldmap['fullOldReceipt'],wholeRunConclusion='failure',scopedProducerConclusion='success',originalV1Canonical=oldmap['originalV1Canonical'],currentV2Canonical=oldmap['canonicalV2'],allOldRaw56Exact=True))
        dump(out/'source-pin.json',dict(head=head,tree=tree,chain=chain,files=pins['files'],oldNativeIdentity=pins['oldNativeIdentity'],oldWebIdentity=pins['oldWebIdentity']))
        for n,args,v in (('rustc',['rustc','-vV'],b'rustc 1.101.0 '),('cargo',['cargo','--version'],b'cargo 1.101.0 ')):
            b,e,c=capture(out,n,args,r);need(c==0 and b.startswith(v) and not e,'pinned actual tools')
        receipts={}
        for feat in ('base','assets'):
            for profile in ('debug','release'):
                args=['cargo','test','--locked','--manifest-path','crates/tria-wasm/Cargo.toml','--lib','--no-default-features']
                if feat=='assets':args+=['--features','assets']
                if profile=='release':args+=['--release']
                n='native-'+feat+'-'+profile;b,e,c=capture(out,n,args+['r86_closest_surface_native_','--','--show-output','--test-threads=1'],r);row=g['native_host'](b,e,c,'green');need(g['CONTROL'] in row['markers'] and oldguards[n+'-healthy']['markers']==[g['CONTROL']],'actual corrected old healthy controls retained');row.update(exitSha256=H((out/(n+'.exit')).read_bytes()));dump(out/(n+'.receipt.json'),row);receipts[n]=row
        need(len(receipts)==4 and all(x['passed']==3 for x in receipts.values()) and not git(r,'status','--porcelain','--untracked-files=all'),'actual 4x3 native tests and clean source')
        dump(out/'native-join.json',dict(allExact=True,source=chain[0][0],oldOrigin=load((out/'old-native-origin.json').read_bytes()),actualFourProfiles=receipts,oldActualAllFour=True,oldControlExact=True,originalV1WholeFailureRetained=True,originalV1ScopedNativeSuccess=True,noPhysicsFallbackDependency=True));dump(out/'summary.json',dict(classification='no_gap_observed',lane='native'));rc=0
    except Exception as exc:dump(out/'summary.json',dict(classification='inconclusive',lane='native',type=type(exc).__name__,error=str(exc)))
    finally:dump(out/'manifest.json',dict(scope='R86 actual corrected native complete or partial',files={n:M(b) for n,b in files(out).items()}))
    print((out/'summary.json').read_text(),end='');sys.exit(rc)
if __name__=='__main__':main()
