#!/usr/bin/env python3
"""R98 Web-only continuation: exact unrelated GPU fixture and immutable V1 native proof."""
import argparse,hashlib,importlib.util,json,os,subprocess,sys
from pathlib import Path
P=Path(__file__).resolve().parent
O='scripts/r98-scene-selection-corrected'
V='scripts/r98-scene-selection-corrected-v2'
M=lambda b:dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest())
def need(v,m):
    if not v:raise ValueError(m)
def rd(p):
    def unique(xs):
        d={}
        for k,v in xs:need(k not in d,'duplicate '+k);d[k]=v
        return d
    return json.loads(p.read_bytes(),object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_OPTIONAL_LOCKS':'0'})
def direct(r,c,n):return git(r,'show',c+':'+n)
def ident(r,c,t,parents):
    b=git(r,'cat-file','commit',c);h=b.split(b'\n\n',1)[0].splitlines()
    need(hashlib.sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c and h[0]==('tree '+t).encode()and [l[7:].decode()for l in h if l.startswith(b'parent ')]==parents,'exact raw direct Git identity '+c)
def source(r,pre=False):
    need(not pre,'Web-only continuation; native actual V1 is retained, never rerun here')
    np=r/V/'source-pins.json';p=rd(np);need(P==np.parent and p['bound'],'bound effective source pins')
    o=rd(r/O/'source-pins.json');head,tree=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();ch=o['chain'];eff=p['effective'];orig=p['originalCorrectedHelper']
    need(len(o['current'])==862 and M((r/O/'source-pins.json').read_bytes())==p['originalOwnerFiles'][O+'/source-pins.json']and ch[0]==p['normalized']and o['bound'],'literal original normalized owner source')
    ident(r,head,tree,[eff[0]]);ident(r,*eff,[ch[0][0]]);ident(r,*orig,[ch[0][0]])
    for i,(c,t)in enumerate(ch):ident(r,c,t,[ch[i+1][0]]if i+1<len(ch)else o['acceptedMainParents'])
    oldc='072a357ee3d71b2f980ef3ae8e5e347e72c7f54d';v3='b1ad7322931e9406515616c0775e513cdc41e2f2';v4='a4a288b45451746aaafb639fa430a1732f58f0a2'
    ident(r,v3,'0baeed6780c149bbf3c62c69b78fe0dbd4545259',[oldc]);ident(r,v4,'c8ccb23542e4a17d3af6e36049de724075f04dea',[v3])
    for n,m in p['originalOwnerFiles'].items():need(M((r/n).read_bytes())==m==M(direct(r,head,n))==M(direct(r,orig[0],n)),'immutable original corrected owner '+n)
    for n,m in o['rootEvidence'].items():need(M((r/n).read_bytes())==m==M(direct(r,head,n))==M(direct(r,orig[0],n)),'immutable original corrected root evidence '+n)
    for n,m in p['v2RootEvidence'].items():need(M((r/n).read_bytes())==m==M(direct(r,head,n)),'exact root V2 carry '+n)
    f=rd(r/p['failurePath']);need(f['wholeJobFailed']and f['originalFailurePreserved']and f['commit']==orig[0]and f['normalized']==ch[0][0]and f['actualGpuClippyExit']==101 and f['teeExit']==0 and f['run']==52686842094 and f['job']==163053904539 and f['artifact']==18214248757 and not f['newBuildEmissionPackExecuted']and not f['newWebRuntimeExecuted']and len(f['members'])==13 and f['tenPriorTrackedGeneratedBytesLiteral'],'exact V1 actual Web failure, no source or installed runtime was produced')
    a=p['nativeAdmission'];need(a['run']==52686842094 and a['job']==163054155974 and a['artifact']==18215015483 and a['conclusion']=='success' and (a['selectors'],a['healthyTests'],a['desiredTests'],a['rawGroups'],a['wireRows'])==(8,8,12,46,138),'exact independently admitted original corrected native actual')
    carry=rd(r/p['carryPath']);ca=carry['scopes']['assets']
    need(carry['schema']=='tria-r98-original-corrected-successful-scopes-public-v1' and ca['admitted'] is True and ca['job']==a['job'] and ca['artifact']==a['artifact'] and ca['independentReceipt']==a['independentReceipt'],'root ledger joins original independent native actual receipt')
    # This pin records the original scoped actual receipt, not a replay of native tests.
    change=p['fixtureDelta'];n=change['path'];before=direct(r,ch[0][0],n);after=direct(r,eff[0],n);old_line=change['beforeAnchor'].encode();new_line=change['afterAnchor'].encode()
    need(set(git(r,'diff','--name-only','--no-renames',ch[0][0],eff[0]).decode().splitlines())=={n}and M(before)==change['before']==o['current'][n]and M(after)==change['after'] and before.count(old_line)==after.count(new_line)==1 and before.replace(old_line,new_line,1)==after and after.replace(new_line,old_line,1)==before and len(after)-len(before)==118,'only approved GPU fixture assertion, exact inverse')
    cur={**o['current'],n:change['after']}
    for k,m in cur.items():
        b=(r/k).read_bytes();need(M(b)==m and b==direct(r,eff[0],k)==direct(r,head,k) and (k==n or b==direct(r,ch[0][0],k)==direct(r,orig[0],k)),'all exact current effective source '+k)
    need(set(git(r,'diff','--name-only','HEAD').decode().splitlines())<=set(o['generated'])and not git(r,'ls-files','--others','--exclude-standard'),'only shared fresh Web generated outputs may differ')
    return dict(head=head,tree=tree,normalized=ch[0][0],normalizedTree=ch[0][1],effective=eff[0],effectiveTree=eff[1],sourcePins=M(np.read_bytes()),originalSourcePins=p['originalOwnerFiles'][O+'/source-pins.json'],rootEvidence=o['rootEvidence'],v2RootEvidence=p['v2RootEvidence'],current=cur,oldCorrectedNativeActualRetained=True,originalSharedWebFailureRetained=True,effectiveFixtureOnlyExact=True,originalCorrectedNative=a,originalSharedWebFailure=p['v2RootEvidence'][p['failurePath']])
def main():
    # Only the shared Web lane; capture/run and pure verify remain exactly the
    # original owner's implementation. No source runtime is started here.
    parser=argparse.ArgumentParser(add_help=False)
    parser.add_argument('action',choices=('run','verify'));parser.add_argument('--lane',choices=('web',),required=True);parser.add_argument('--repo',type=Path,required=True)
    args,_=parser.parse_known_args();r=args.repo.resolve();p=rd(P/'source-pins.json');orig=r/O/'proof.py'
    need(M(orig.read_bytes())==p['originalOwnerFiles'][O+'/proof.py'],'exact original immutable owner proof before loading')
    spec=importlib.util.spec_from_file_location('r98_scene_original_corrected_owner',orig);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.source=source
    module.main()
if __name__=='__main__':main()
