#!/usr/bin/env python3
"""Actual corrected four native draw-surface profiles, independently admitted old controls."""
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
        here=r/'scripts/r85-sdk-draw-surface-corrected';pins=load((here/'web-source-pins.json').read_bytes());chain=pins['chain'];need(len(chain)==4 and chain[-2:]==[['e00dd0023de51a1d83e3312cd6192a28834837be', '417aad37655f39eddec0a234da9860e6936208c7'],['457442ffcc8a72b912d4af3f8e7e06dae65bce15', '1655d5948d62fb8326de259f311009637efb0588']],'exact current chain')
        head,tree=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();need(git(r,'show','-s','--format=%P','HEAD').decode().strip()==chain[0][0] and not git(r,'status','--porcelain','--untracked-files=all'),'exact clean current helper')
        for i,(c,t) in enumerate(chain):
            need(git(r,'rev-parse',c+'^{tree}').decode().strip()==t,'exact source tree')
            if i+1<len(chain):need(git(r,'show','-s','--format=%P',c).decode().strip()==chain[i+1][0],'exact source ancestry')
        for n,v in pins['files'].items():b=(r/n).read_bytes();need(M(b)==v and b==direct(r,chain[0][0],n)==direct(r,head,n),'current direct source '+n)
        oldmap=load((here/'old-native-actual.json').read_bytes());old=files(a.old);origin=oldmap['origin'];need((origin['run'],origin['job'],origin['artifact'],origin['conclusion'])==(52268626660,161639759189,18039186470,'success') and origin['wholeRunConclusion']=='failure','actual admitted historical scoped native success; original V2 whole failure retained')
        need(load(old['source-pin.json'])==origin['source']==pins['oldNativeIdentity'],'exact retained V2 native actual source identity')
        need(all(M(direct(r,chain[-2][0],n))==q for n,q in origin['source']['fixtures'].items()),'all frozen old native and Web fixture bytes exact canonical')
        need({n:M(b) for n,b in old.items()}==oldmap['members'] and len(old)==57 and load(old['manifest.json'])['files']=={n:M(b) for n,b in old.items() if n!='manifest.json'},'all57 exact admitted old V2 native raw members (56 manifest rows)')
        need(load(old['summary.json'])==dict(classification='confirmed_guarded_red',lane='native',failedGuards=[]) and load(old['native-projection.json'])==oldmap['projection'] and load(old['native-projection-restored.json'])==oldmap['restored'],'historical old isolated projection/restoration')
        failure=load(old['native-v1-failure-retained.json']);raw_v1=base64.b64decode(oldmap['v1IndependentFailureRawBase64'],validate=True)
        need(failure==oldmap['v1Failure'] and failure['provider']==dict(run=52265352413,job=161628928402,artifact=18036977352,conclusion='failure') and failure['original']==dict(bytes=16274,sha256='78ef3444bfac4ed62e9c72725b76a099ca593fff1a5b64c47366f88be739684b') and failure['originalIndependentReceipt']==M(raw_v1)==dict(bytes=5802,sha256='eb4c2a6785869721da5e78202c175458c36177a48e03feb9830029fe787d6a71') and failure['v1NotAdmitted'] and failure['v1FixtureInverseExact'] and failure['onlyDesiredFixtureQualification'],'original failed V1 native preserved and not admitted')
        v1=load(raw_v1);need(v1==oldmap['v1IndependentFailure'] and v1['classification']=='inconclusive' and v1['conclusion']=='failure' and not v1['nativeHealthyObserved'] and v1['strictGuardCorrectlyRejected'] and v1['intendedMissingApiObservedButNotAdmitted'],'exact independently admitted V1 failure identity')
        dump(out/'old-native-v1-failure-retained.json',failure)
        g={'__name__':'r85_current_guard'};fn=r/'scripts/verify-r85-draw-surface.py';exec(compile(fn.read_bytes(),str(fn),'exec'),g)
        need(set(oldmap['actualGuards'])=={f'native-{feat}-{profile}-{kind}' for feat in ('base','assets') for profile in ('debug','release') for kind in ('compile','healthy')},'exact four old native missing and healthy controls')
        for n,v in oldmap['actualGuards'].items():
            b,e,c=old[n+'.stdout'],old[n+'.stderr'],int(old[n+'.exit']);row=g['native_compile'](b,e,c) if n.endswith('-compile') else g['native_host'](b,e,c,'red')
            if n.endswith('-compile'):
                ms=[x["message"] for x in map(load,b.splitlines()) if x.get("reason")=="compiler-message" and x["message"].get("code") and x["message"]["code"]["code"]=="E0599"]
                need(len(ms)==1,"sole exact native primary method");span=[s for s in ms[0]["spans"] if s["is_primary"]];need(len(span)==1 and (span[0]["line_start"],span[0]["column_start"],span[0]["column_end"])==(6,7,29),"exact native missing span");row["primaryColumns"]=[7,29]
            row.update(exitSha256=H(old[n+'.exit']),stderrBytes=len(e),stderrSha256=H(e));need(row==v==load(old[n+'.receipt.json']),'exact actual old native raw guard '+n)
        dump(out/'old-native-origin.json',origin);dump(out/'source-pin.json',dict(head=head,tree=tree,chain=chain,files=pins['files'],oldNativeIdentity=pins['oldNativeIdentity'],oldWebIdentity=pins['oldWebIdentity']))
        for n,args,v in (('rustc',['rustc','-vV'],b'rustc 1.101.0 '),('cargo',['cargo','--version'],b'cargo 1.101.0 ')):
            b,e,c=capture(out,n,args,r);need(c==0 and b.startswith(v) and not e,'pinned actual tools')
        receipts={}
        for feat in ('base','assets'):
            for profile in ('debug','release'):
                args=['cargo','test','--locked','--manifest-path','crates/tria-wasm/Cargo.toml','--lib','--no-default-features']
                if feat=='assets':args+=['--features','assets']
                if profile=='release':args+=['--release']
                n='native-'+feat+'-'+profile;b,e,c=capture(out,n,args+['r85_draw_surface_native_','--','--show-output','--test-threads=1'],r);row=g['native_host'](b,e,c,'green');need(g['CONTROL'] in row['markers'] and oldmap['actualGuards'][n+'-healthy']['markers']==[g['CONTROL']],'actual corrected old healthy controls retained');row.update(exitSha256=H((out/(n+'.exit')).read_bytes()));dump(out/(n+'.receipt.json'),row);receipts[n]=row
        need(len(receipts)==4 and all(x['passed']==4 for x in receipts.values()) and not git(r,'status','--porcelain','--untracked-files=all'),'actual 4x4 native tests and clean source')
        dump(out/'native-join.json',dict(allExact=True,source=chain[0][0],oldOrigin=origin,actualFourProfiles=receipts,oldActualAllFour=True,oldControlExact=True,originalV1NativeFailureRetained=True,noNativeAdmissionFromV1=True));dump(out/'summary.json',dict(classification='no_gap_observed',lane='native'));rc=0
    except Exception as exc:dump(out/'summary.json',dict(classification='inconclusive',lane='native',type=type(exc).__name__,error=str(exc)))
    finally:dump(out/'manifest.json',dict(scope='R85 actual corrected native complete or partial',files={n:M(b) for n,b in files(out).items()}))
    print((out/'summary.json').read_text(),end='');sys.exit(rc)
if __name__=='__main__':main()
