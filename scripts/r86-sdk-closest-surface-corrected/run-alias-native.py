#!/usr/bin/env python3
"""Reuse successful V1 native scope; actually rerun sole alias-edited test in four profiles."""
import argparse,hashlib,json,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
def need(v,m):
    if not v:raise ValueError(m)
def load(b):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,'duplicate '+k);d[k]=v
        return d
    return json.loads(b,object_pairs_hook=unique)
def dump(p,v):p.write_text(json.dumps(v,sort_keys=True,indent=2)+'\n')
def files(root):
    d={}
    for p in sorted(root.rglob('*')):
        need(not p.is_symlink(),'unsafe evidence')
        if p.is_file():d[p.relative_to(root).as_posix()]=p.read_bytes()
    need(len(d)==len({n.casefold() for n in d}),'distinct raw files')
    return d
def main():
    p=argparse.ArgumentParser()
    for n in ('repo','prior','out'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();r=a.repo.resolve();prior=a.prior.resolve();out=a.out.resolve();here=r/'scripts/r86-sdk-closest-surface-corrected'
    need(not prior.is_relative_to(r) and out==r/'dist/r86-combined-fresh-web/native-alias' and not out.exists(),'exact isolated output and prior')
    out.mkdir(parents=True);rc=1
    try:
        oldraw=(here/'native-v1-actual.json').read_bytes()
        need(M(oldraw)==dict(bytes=11513,sha256='555ed0ea59d1c9b59e73fa5f5dc538e192d0c60cbafb04b12744202d3f5c0ed4'),'exact reconstructed independent V1 native raw receipt')
        v=load(oldraw);need(v['historicalIndependentReceipt']==dict(bytes=21024,sha256='c237945e21011ab3281e39fa472d2bdf1071a1c75f830c34c0295c0680fc5fe4') and v['reconstructedFromExactOriginalNotClaimingHistoricalReceiptByteIdentity'] and v['allExact'] and v['oldControlExact'] and v['noPhysicsFallbackDependency'] and v['totalPassed']==12 and v['origin']==dict(artifact=18053751679,job=161757419120,run=52303935266,scopedTerminalSuccess=True,wholeOriginalRunSuccess=False) and v['actualOriginal']==dict(bytes=19778,sha256='10b43593de24f235589828a33c54717cec69430222c5f6f9aa1eca89c8d6ab3b'),'exact prior successful native scope on failed whole run')
        old=files(prior);need(len(old)==33 and {n:M(b) for n,b in old.items()}==v['allRawMembers'] and load(old['manifest.json'])['files']=={n:M(b) for n,b in old.items() if n!='manifest.json'},'all33 original actual native retained')
        G=lambda *x:subprocess.check_output(['git','-C',str(r),*x])
        chain=load((here/'web-source-pins.json').read_bytes())['chain'];n2,n1=chain[0][0],chain[1][0]
        need(len(chain)==5 and n2=='114ed26fba04ca16999b1865a6e39e922297e5a2' and n1==v['normalized']=='bc802e78a9ed8dee4db80cac616c31d847eb4355' and chain[1][1]==v['normalizedTree'] and G('rev-parse','HEAD^','HEAD~2').decode().splitlines()==[n2,n1] and not G('status','--porcelain','--untracked-files=all'),'exact clean V2 normalized child')
        for i,(c,t) in enumerate(chain):
            need(G('rev-parse',c+'^{tree}').decode().strip()==t,'exact chain tree')
            if i+1<len(chain):need(G('show','-s','--format=%P',c).decode().strip()==chain[i+1][0],'exact chain parent')
        path='crates/tria-wasm/src/geometry/r86_closest_surface_tests.rs'
        x=b'    let invalid: [(u32, &[f32], f32, u32, &[f32]); 15] = [\n'
        y=b"    type InvalidCase<'a> = (u32, &'a [f32], f32, u32, &'a [f32]);\n    let invalid: [InvalidCase<'_>; 15] = [\n"
        b1=G('show',n1+':'+path);b2=G('show',n2+':'+path)
        need(G('diff','--name-status',n1,n2).decode().splitlines()==['M\t'+path] and b1.count(x)==1 and b2.count(y)==1 and b2.replace(y,x,1)==b1 and (r/path).read_bytes()==G('show','HEAD:'+path)==b2 and M(b2)==dict(bytes=4822,sha256='57fba9aec2932dd0c68c79e50c07bead6b807405f63543ff6e1545b530ec569a'),'exact sole test alias inverse')
        g={'__name__':'r86_current_guard'};fn=r/'scripts/verify-r86-closest-surface.py';exec(compile(fn.read_bytes(),str(fn),'exec'),g)
        name='geometry::r86_closest_surface_tests::r86_closest_surface_native_atomic_denials';results={}
        for feat in ('base','assets'):
            for profile in ('debug','release'):
                n='native-'+feat+'-'+profile
                row=g['native_host'](old[n+'.stdout'],old[n+'.stderr'],int(old[n+'.exit']),'green')
                need(all(row[k]==v['profiles'][n][k] for k in row) and row['markers'].count(g['CONTROL'])==row['markers'].count(g['DESIRED'][1])==1,'complete prior actual profile '+n)
                argv=['cargo','test','--locked','--manifest-path','crates/tria-wasm/Cargo.toml','--lib','--no-default-features']
                if feat=='assets':argv+=['--features','assets']
                if profile=='release':argv+=['--release']
                argv += [name,'--','--exact','--show-output','--test-threads=1']
                run=subprocess.run(argv,cwd=r,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=False)
                b,e,c=run.stdout,run.stderr,run.returncode
                (out/(n+'.stdout')).write_bytes(b);(out/(n+'.stderr')).write_bytes(e);(out/(n+'.exit')).write_text(str(c)+'\n');dump(out/(n+'.command.json'),dict(argv=argv,cwd=str(r),exit=c))
                s=b.decode();marks=re.findall(r'^R86_CLOSEST_SURFACE_NATIVE[^\n]+$',s,re.M)
                need(c==0 and re.findall(r'^test result: ok\. (\d+) passed; 0 failed; 0 ignored; 0 measured; \d+ filtered out;',s,re.M)==['1'] and re.findall(r'^test ([^\n]+) \.\.\. ok$',s,re.M)==[name] and marks==[g['DESIRED'][1]] and not re.search(r'^error',e.decode(),re.M),'actual focused unchanged alias denials '+n)
                results[n]=dict(passed=1,marker=marks[0],stdout=M(b),stderr=M(e),exit=c,priorProfile=v['profiles'][n])
                dump(out/(n+'.receipt.json'),results[n])
        need(len(results)==4 and not G('status','--porcelain','--untracked-files=all'),'all four focused actual and clean source')
        dump(out/'native-alias-join.json',dict(allExact=True,sourceAliasOnlyExact=True,currentNormalized=n2,priorNativeAll33Exact=True,priorNativeScopeSuccess=True,priorWholeFailureRetained=True,priorNativeTotalPassed=12,priorOrigin=dict(run=52303935266,job=161757419120,artifact=18053751679),priorOriginal=v['actualOriginal'],priorIndependentReceipt=M(oldraw),priorHistoricalIndependentReceipt=v['historicalIndependentReceipt'],currentFourFocusedTestsPassed=4,profiles=results))
        dump(out/'summary.json',dict(classification='no_gap_observed',lane='native-alias'));rc=0
    except Exception as exc:dump(out/'summary.json',dict(classification='inconclusive',lane='native-alias',type=type(exc).__name__,error=str(exc)))
    finally:dump(out/'manifest.json',dict(scope='R86 V2 actual four focused native alias tests and exact prior native scope',files={n:M(b) for n,b in files(out).items()}))
    print((out/'summary.json').read_text(),end='');sys.exit(rc)
if __name__=='__main__':main()
