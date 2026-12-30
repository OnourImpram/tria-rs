#!/usr/bin/env python3
"""R98 first fresh Web-only continuation after two fixture-only original failures."""
import argparse,hashlib,importlib.util,json,os,subprocess
from pathlib import Path
P=Path(__file__).resolve().parent
O='scripts/r98-scene-selection-corrected';V2='scripts/r98-scene-selection-corrected-v2';V3='scripts/r98-scene-selection-corrected-v3'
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
def exact_delta(r,before,after,change):
    n=change['path'];a=direct(r,before,n);b=direct(r,after,n);s=change['beforeAnchor'].encode();t=change['afterAnchor'].encode()
    need(set(git(r,'diff','--name-only','--no-renames',before,after).decode().splitlines())=={n}and M(a)==change['before']and M(b)==change['after']and a.count(s)==b.count(t)==1 and a.replace(s,t,1)==b and b.replace(t,s,1)==a and len(b)-len(a)==change['byteDelta'],'only exact approved fixture delta and literal inverse '+n)
    return n

def source(r,pre=False):
    need(not pre,'Web-only continuation; no native actual rerun')
    np=r/V3/'source-pins.json';p=rd(np);need(P==np.parent and p['bound'],'final bound effective source pins')
    o=rd(r/O/'source-pins.json');prior=rd(r/V2/'source-pins.json');head,tree=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();ch=o['chain'];prev=p['previousEffective'];eff=p['effective'];v1=p['originalCorrectedHelper'];v2=p['originalWebV2Helper']
    need(len(o['current'])==862 and o['bound']and prior['bound']and ch[0]==prior['normalized']==p['normalized']and prior['effective']==prev and prior['originalCorrectedHelper']==v1 and prior['originalOwnerFiles']==p['originalOwnerFiles'] and prior['v2RootEvidence']==p['v2RootEvidence'],'exact original source pins and V2 historical continuation')
    ident(r,head,tree,[eff[0]]);ident(r,*eff,[prev[0]]);ident(r,*prev,[ch[0][0]]);ident(r,*v1,[ch[0][0]]);ident(r,*v2,[prev[0]])
    for i,(c,t)in enumerate(ch):ident(r,c,t,[ch[i+1][0]]if i+1<len(ch)else o['acceptedMainParents'])
    oldc='072a357ee3d71b2f980ef3ae8e5e347e72c7f54d';a='b1ad7322931e9406515616c0775e513cdc41e2f2';b='a4a288b45451746aaafb639fa430a1732f58f0a2'
    ident(r,a,'0baeed6780c149bbf3c62c69b78fe0dbd4545259',[oldc]);ident(r,b,'c8ccb23542e4a17d3af6e36049de724075f04dea',[a])
    for n,m in p['originalOwnerFiles'].items():need(M((r/n).read_bytes())==m==M(direct(r,head,n))==M(direct(r,v1[0],n))==M(direct(r,v2[0],n)),'immutable original V1 owner '+n)
    for n,m in p['originalV2OwnerFiles'].items():need(M((r/n).read_bytes())==m==M(direct(r,head,n))==M(direct(r,v2[0],n)),'immutable historical V2 owner '+n)
    for n,m in o['rootEvidence'].items():need(M((r/n).read_bytes())==m==M(direct(r,head,n))==M(direct(r,v1[0],n))==M(direct(r,v2[0],n)),'literal original V1 root evidence '+n)
    for n,m in p['v2RootEvidence'].items():need(M((r/n).read_bytes())==m==M(direct(r,head,n))==M(direct(r,v2[0],n)),'literal V2 public root evidence '+n)
    for n,m in p['v3RootEvidence'].items():need(M((r/n).read_bytes())==m==M(direct(r,head,n)),'exact V3 root evidence '+n)
    f1=rd(r/prior['failurePath']);f2=rd(r/p['failureV2Path']);need(f1['wholeJobFailed']and f1['originalFailurePreserved']and f1['commit']==v1[0]and f1['normalized']==ch[0][0]and f1['actualGpuClippyExit']==101 and f1['teeExit']==0 and f1['artifact']==18214248757 and not f1['newBuildEmissionPackExecuted']and not f1['newWebRuntimeExecuted']and len(f1['members'])==13,'original V1 failed before any fresh Web')
    need(f2['schema']=='tria-r98-original-corrected-web-v2-failure-public-v1' and f2['wholeJobFailed']and f2['originalV2PartialMustRemainFailed']and f2['originalV1PartialSeparatelyPreserved']and f2['helper']==v2[0]and f2['helperTree']==v2[1]and f2['effective']==prev[0]and f2['effectiveTree']==prev[1]and f2['run']==52689803519 and f2['job']==163063600885 and f2['artifact']==18214434381 and f2['actualGpuClippyExit']==f2['gpuTeeExit']==f2['actualStandaloneFmtExit']==f2['standaloneFmtTeeExit']==f2['standaloneClippyTeeExit']==0 and f2['actualStandaloneClippyExit']==101 and not f2['newBuildEmissionPackExecuted']and not f2['newWebRuntimeExecuted']and len(f2['members'])==20 and f2['tenPriorTrackedGeneratedBytesLiteral']and f2['priorOriginalV1FailureCarry']['originalFailureProjection']==p['v2RootEvidence'][prior['failurePath']],'distinct original V2 partial failed and V1 carry')
    need(f2['v2GpuStrictActualCarryOnly']['rawGpuClippyLog']==p['v3RootEvidence'][p['gpuLogPath']] and f2['v2GpuStrictActualCarryOnly']['noNewGpuRunClaim'],'actual archived GPU Clippy V2 only, no false new run')
    na=prior['nativeAdmission'];ledger=rd(r/prior['carryPath']);ca=ledger['scopes']['assets'];need(na['run']==52686842094 and na['job']==163054155974 and na['artifact']==18215015483 and na['conclusion']=='success' and na['independentReceipt']==dict(bytes=68245,sha256='9dc5c61f6f628f41b8f24b5f4c67137590c615acd86d14cd36044ec417a14848')and (na['selectors'],na['healthyTests'],na['desiredTests'],na['rawGroups'],na['wireRows'])==(8,8,12,46,138)and ca['admitted'] is True and ca['job']==na['job'] and ca['artifact']==na['artifact']and ca['independentReceipt']==na['independentReceipt'],'original actual native independent admission, no current native rerun')
    g={**prior['fixtureDelta'],'byteDelta':118};a=p['aliasDelta'];gk=exact_delta(r,ch[0][0],prev[0],g);ak=exact_delta(r,prev[0],eff[0],a)
    need(gk!=ak and o['current'][gk]==g['before'] and o['current'][ak]==a['before'],'two exact disjoint fixture rows only')
    cur={**o['current'],gk:g['after'],ak:a['after']}
    for n,m in cur.items():
        old=direct(r,ch[0][0],n);mid=direct(r,prev[0],n);now=direct(r,eff[0],n);b=(r/n).read_bytes()
        need(M(old)==o['current'][n]and old==direct(r,v1[0],n)and mid==direct(r,v2[0],n)and (old!=mid)==(n==gk)and (mid!=now)==(n==ak)and M(b)==m and b==now==direct(r,head,n),'all exact effective source and two-only fixture changes '+n)
    need(set(git(r,'diff','--name-only','HEAD').decode().splitlines())<=set(o['generated'])and not git(r,'ls-files','--others','--exclude-standard'),'only shared fresh Web generated may differ')
    return dict(head=head,tree=tree,normalized=ch[0][0],normalizedTree=ch[0][1],previousEffective=prev[0],previousEffectiveTree=prev[1],effective=eff[0],effectiveTree=eff[1],sourcePins=M(np.read_bytes()),originalSourcePins=p['originalOwnerFiles'][O+'/source-pins.json'],previousSourcePins=p['originalV2OwnerFiles'][V2+'/source-pins.json'],rootEvidence=o['rootEvidence'],v2RootEvidence=p['v2RootEvidence'],v3RootEvidence=p['v3RootEvidence'],current=cur,oldCorrectedNativeActualRetained=True,originalSharedWebFailureRetained=True,originalSharedWebV2FailureRetained=True,effectiveFixtureOnlyExact=True,originalCorrectedNative=na,originalSharedWebFailure=p['v2RootEvidence'][prior['failurePath']],originalSharedWebV2Failure=p['v3RootEvidence'][p['failureV2Path']],originalNativeAliasSemanticCarryOnly=True,noGpuStrictRerunByAsset=True)

def main():
    parser=argparse.ArgumentParser(add_help=False);parser.add_argument('action',choices=('run','verify'));parser.add_argument('--lane',choices=('web',),required=True);parser.add_argument('--repo',type=Path,required=True)
    args,_=parser.parse_known_args();r=args.repo.resolve();p=rd(P/'source-pins.json');orig=r/O/'proof.py'
    need(M(orig.read_bytes())==p['originalOwnerFiles'][O+'/proof.py'],'exact unchanged V1 owner proof before loading')
    spec=importlib.util.spec_from_file_location('r98_scene_original_corrected_owner',orig);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    module.source=source;module.main()
if __name__=='__main__':main()
