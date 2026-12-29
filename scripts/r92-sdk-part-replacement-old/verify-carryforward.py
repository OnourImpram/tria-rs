#!/usr/bin/env python3
"""Pure exact V1 scope carryforward verification: no SDK observation or compilation."""
import argparse,hashlib,json,os,pathlib,runpy,subprocess,sys
P=pathlib.Path;H=lambda b:hashlib.sha256(b).hexdigest();M=lambda b:dict(bytes=len(b),sha256=H(b));J=json.loads
def need(v,m):
    if not v:raise ValueError(m)
def git(r,*a):return subprocess.check_output(["git","-C",str(r),*a],env={**os.environ,"GIT_NO_LAZY_FETCH":"1"})
def main():
    a=argparse.ArgumentParser();a.add_argument("--repo",required=True,type=P);r=a.parse_args().repo.resolve();d=r/"scripts/r92-sdk-part-replacement-old"
    p=runpy.run_path(str(d/"common.py"))["source"](r)
    q=J((d/"sdk-v1-carryforward.json").read_bytes());actual=(d/"prior-sdk-v1-complete-independent.actual.json").read_bytes()
    need(M(actual)==q["actualV1CompleteIndependentReceipt"]==dict(bytes=97323,sha256="98c1dbf5cd89cc5dfc46314526a0ff6e04519e63768c164ffd5b21cc44ad604c"),"exact independently admitted V1 complete original scope receipt")
    v=J(actual);a1=q["actualV1Canonical"];a2=q["currentV2Canonical"];b=q["acceptedMain"]
    need(a1==dict(commit=v["canonical"],tree=v["canonicalTree"]) and a2==dict(commit=p["canonical"],tree=p["canonicalTree"])and b==dict(commit=p["acceptedMain"],tree=p["acceptedMainTree"])and a1!=a2 and all(git(r,"rev-parse",x["commit"]+"^{tree}").decode().strip()==x["tree"] and git(r,"show","-s","--format=%P",x["commit"]).decode().strip()==b["commit"]for x in (a1,a2)),"both direct exact sibling canonical and accepted main")
    changes=git(r,"diff","--name-status","--no-renames",a1["commit"],a2["commit"]).decode().splitlines()
    need(len(changes)==6 and set(changes)=={"M\t"+n for n in q["fixtureOnlyChanges"]},"exact six already peer-approved fixture-only changes, no SDK change")
    for n,x in q["fixtureOnlyChanges"].items():
        w,z=(git(r,"show",a["commit"]+":"+n)for a in (a1,a2))
        need(M(w)==x["v1"]and M(z)==x["v2"],"exact V1/V2 fixture-only delta "+n)
    for k,j in (("fixtures","ownFixtures"),("retained","retainedSources"),("nativeProjection","nativeProjection")):
        need(p[k]==q[j]==v["priorNodeOfficial"]["source"][k],"literal unchanged SDK owner source/projection pins "+k)
    need(len(p["fixtures"])==7 and len(p["retained"])==34 and len(p["nativeProjection"])==2 and set(q["fixtureOnlyChanges"]).isdisjoint(set(p["fixtures"])|set(p["retained"])|set(p["nativeProjection"])),"all owner source outside V2 delta")
    sys.path.insert(0,str(r/"scripts"));from artifact_inputs import input_snapshot
    names=git(r,"ls-files","-z").decode().rstrip("\0").split("\0");s=input_snapshot(r,names,"web")
    need(s==q["webInputs"]and len(s["files"])==375 and s["sha256"]=="8a5a700d212318e2ae5b89d23a6b5466126eb93201ad7856bc79ed22e8318a2f"and not set(q["fixtureOnlyChanges"])&set(s["files"]),"all375 exact conservative compiler source closure")
    for n,h in s["files"].items():
        need(H((r/n).read_bytes())==H(git(r,"show",a1["commit"]+":"+n))==H(git(r,"show",a2["commit"]+":"+n))==h,"literal source carried from V1 "+n)
    need(v["allExact"]and v["allFourNativeOldMissingAndHealthyExact"]and v["allFourNodeTypesMissingExact"]and v["allSourceInstalledTwoHealthySixAbsentExact"]and v["actualOfficialThreePositiveOnly"]and v["wholeSharedNodeFailureRetained"]and q["actualV1Helper"]==dict(commit=v["helper"],tree=v["helperTree"])and q["actualV1NodeOfficialReceipt"]==v["priorActualNodeOfficialIndependent"]and q["actualV1OriginalRun"]==v["run"]and q["nativeOrigin"]==v["nativeOrigin"] and q["nodeOfficialOrigins"]==v["priorNodeOfficial"]["origin"],"actual V1 scoped SDK proof, whole shared failure explicit, V2 no original claim")
    need(all(q[k] is False for k in ("newSDKNativeRun","newSDKNodeRun","newSDKOfficialRun","newSDKStrictRun","newSDKPack","newSDKWebBuild"))and q["currentSharedSetupForSTLOwnerRequired"]and q["priorAcceptedSDK"]==p["acceptedMainSdkIndependent"]and q["priorR91WebOriginal"]==p["priorV2"],"pure carryforward only and current one shared setup for STL")
    print(json.dumps(dict(allExact=True,carriedActualV1ScopedSDK=True,noNewSDKRuntime=True,wholeV1SharedNodeFailureRetained=True,currentCanonical=p["canonical"],oldCanonical=a1["commit"],actualReceipt=M(actual),webInputCount=375,webInputSha256=s["sha256"],ownerFixtures=7,retainedSource=34,reciprocalProjection=2),sort_keys=True))
if __name__=="__main__":main()
