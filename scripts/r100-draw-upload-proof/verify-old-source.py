#!/usr/bin/env python3
"""Bind OLD-proof lane to exact accepted main, test-only instrumentation, tracked actual inputs."""
import argparse, hashlib, json, os, pathlib, re, subprocess, sys
assert not sys.flags.optimize
BASE='cbb08792f5fd235deb08765d616d39da9b6d7da5'
TREE='17cec5b0d434d328a4d15879d3483603a9ee7715'
SRC='crates/tria-wgpu/src/'
FIXTURE=SRC+'r100_draw_upload_tests.rs'
CRITICAL=[SRC+x for x in ['cache.rs','gpu.rs','draw_upload.rs','scene.rs','gpu_types_v5.rs']]+['scripts/artifact_inputs.py']
def h(b):return hashlib.sha256(b).hexdigest()
def item(b):return {'bytes':len(b),'sha256':h(b)}
def apply_expected(base,patch):
    """In-memory strict old-file/context matching; no product/source write."""
    files={k:v.decode('utf8').splitlines(keepends=True) for k,v in base.items()}
    out={};parts=re.split(r'(?m)^diff --git a/(.+) b/(.+)\n',patch)
    assert parts[0]==''
    for i in range(1,len(parts),3):
        a,b,body=parts[i:i+3];assert a==b and a in files and a not in out
        lines=body.splitlines(keepends=True)
        assert lines[:2]==['--- a/'+a+'\n','+++ b/'+a+'\n']
        old=files[a];result=[];pos=0;j=2
        while j<len(lines):
            m=re.match(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@',lines[j]);assert m,(a,j)
            start=int(m[1])-1;count=int(m[2] or 1);newstart=int(m[3])-1;newcount=int(m[4] or 1)
            assert start>=pos
            result+=old[pos:start];pos=start;assert len(result)==newstart
            j+=1;oc=nc=0
            while j<len(lines) and not lines[j].startswith('@@ '):
                line=lines[j];kind=line[0];value=line[1:]
                assert kind in ' +-'
                if kind in ' -':assert old[pos]==value,(a,pos);pos+=1;oc+=1
                if kind in ' +':result.append(value);nc+=1
                j+=1
            assert (oc,nc)==(count,newcount)
        result+=old[pos:]
        out[a]=''.join(result).encode()
    assert set(out)=={SRC+'cache.rs',SRC+'gpu.rs'}
    return dict(base,**out)
def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);args=p.parse_args()
    repo=args.repo.resolve();here=pathlib.Path(__file__).resolve().parent
    def git(*cmd):return subprocess.check_output(['git','-C',str(repo),*cmd])
    assert git('show','-s','--format=%T',BASE).decode().strip()==TREE
    actual,tree,*parents=git('show','-s','--format=%H %T %P','HEAD').decode().strip().split()
    assert parents==[BASE],'lane-local unpublished proof commit must have exactly accepted main as parent'
    assert actual!=BASE,'old proof must be test-only helper commit, not base itself'
    assert git('status','--porcelain','--untracked-files=no')==b'','tracked checkout dirty'
    pins=json.loads((here/'retarget.json').read_text())
    assert pins['acceptedMain']==BASE and pins['acceptedTree']==TREE
    base={n:git('show',BASE+':'+n) for n in CRITICAL}
    for n,data in base.items():
        assert item(data)==pins['acceptedSource'][n]
        assert git('rev-parse',BASE+':'+n).decode().strip()==pins['acceptedBlobs'][n]
    patch=(here/'old-proof-observer.patch').read_bytes()
    assert item(patch)==pins['proofFiles']['old-proof-observer.patch']
    expected=apply_expected(base,patch.decode('utf8'))
    actual_files={}
    for n,data in expected.items():
        b=git('show',actual+':'+n);assert b==data,(n,'old-product source differs from exact expected test-only instrumentation')
        assert (repo/n).read_bytes()==b,(n,'working input differs from immutable blob')
        assert item(b)==pins['expectedOldInstrumentedSource'][n]
        actual_files[n]=item(b)
    fixture=git('show',actual+':'+FIXTURE)
    assert fixture==(repo/FIXTURE).read_bytes()
    assert item(fixture)==pins['fixture']
    actual_files[FIXTURE]=item(fixture)
    # Pins refer to exact tracked support files copied into lane checkout.
    # GITHUB_SHA is the control workflow commit, NOT this unpublished local
    # commit. Keep them distinct and never relabel control tree as proof tree.
    for n,wanted in pins['proofFiles'].items():
        if n=='r100_draw_upload_tests.rs':continue
        file=here/n;relative=str(file.relative_to(repo))
        b=git('show',actual+':'+relative);assert b==file.read_bytes()
        assert item(b)==wanted,(relative,'support input differs')
        actual_files[relative]=item(b)
    relpin=str((here/'retarget.json').relative_to(repo))
    pinraw=(here/'retarget.json').read_bytes()
    assert git('show',actual+':'+relpin)==pinraw
    diff=set(git('diff','--name-only',BASE,actual).decode().splitlines())
    allowed={SRC+'cache.rs',SRC+'gpu.rs',FIXTURE,relpin}|{str((here/n).relative_to(repo)) for n in pins['proofFiles'] if n!='r100_draw_upload_tests.rs'}
    assert diff==allowed,('lane helper has unexpected or missing local changes',sorted(diff-allowed),sorted(allowed-diff))
    result={'schema':'tria-r100-old-gpu-source-receipt-v1','acceptedMain':BASE,'acceptedTree':TREE,
            'actualLaneProofCommit':actual,'actualLaneProofTree':tree,'actualParents':parents,
            'actualSourceFiles':actual_files,'laneLocalChangedPaths':sorted(diff),
            'controlWorkflowCommit':os.environ.get('GITHUB_SHA'),
            'run':os.environ.get('GITHUB_RUN_ID'),'attempt':os.environ.get('GITHUB_RUN_ATTEMPT'),
            'job':os.environ.get('GITHUB_JOB'),'retargetSha256':h(pinraw),
            'scope':'exact OLD native draw-record product; cfg(test)-only observer/fault path and fixture'}
    with args.out.open('x') as f:f.write(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print('R100_SOURCE_GO',actual,tree,len(actual_files))
if __name__=='__main__':main()
