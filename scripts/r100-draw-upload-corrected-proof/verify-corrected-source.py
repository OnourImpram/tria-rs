#!/usr/bin/env python3
"""Bind corrected proof to exact accepted R99 + two immutable patches + fixture."""
import argparse, hashlib, json, os, pathlib, re, subprocess, sys
assert not sys.flags.optimize
BASE='cbb08792f5fd235deb08765d616d39da9b6d7da5'
TREE='17cec5b0d434d328a4d15879d3483603a9ee7715'
SRC='crates/tria-wgpu/src/'
FIXTURE=SRC+'r100_draw_upload_tests.rs'
CRITICAL=[SRC+x for x in ['cache.rs','gpu.rs','draw_upload.rs','scene.rs','gpu_types_v5.rs','r79_material_upload_tests.rs']]+['scripts/artifact_inputs.py','Cargo.lock','Cargo.toml','crates/tria-wgpu/Cargo.toml']
PRODUCT={SRC+'cache.rs',SRC+'gpu.rs',SRC+'draw_upload.rs','docs/NATIVE_DRAW_RECORD_SPARSE_UPLOAD.md'}
OBSERVER={SRC+'cache.rs',SRC+'gpu.rs'}
CONTROL='scripts/r100-draw-upload-corrected-proof/'
def h(b):return hashlib.sha256(b).hexdigest()
def item(b):return {'bytes':len(b),'sha256':h(b)}
def apply_expected(base,patch,required):
    """In-memory strict simultaneous old-file/context matching; no source write."""
    files={k:v.decode('utf8').splitlines(keepends=True) for k,v in base.items()}
    out={};parts=re.split(r'(?m)^diff --git a/(.+) b/(.+)\n',patch)
    assert parts[0]==''
    for i in range(1,len(parts),3):
        a,b,body=parts[i:i+3];assert a==b and a not in out
        lines=body.splitlines(keepends=True)
        new_file=a not in files
        if new_file:
            assert lines[:3]==['new file mode 100644\n','--- /dev/null\n','+++ b/'+a+'\n']
            old=[];j=3
        else:
            assert lines[:2]==['--- a/'+a+'\n','+++ b/'+a+'\n']
            old=files[a];j=2
        result=[];pos=0
        while j<len(lines):
            m=re.match(r'^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@',lines[j]);assert m,(a,j)
            count=int(m[2] or 1);newcount=int(m[4] or 1)
            start=int(m[1])-(count>0);newstart=int(m[3])-(newcount>0)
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
    assert set(out)==required,(set(out),required)
    return dict(base,**out)

def expected_inputs(base,pins,read):
    assert {n:item(b) for n,b in base.items()}==pins['acceptedSource']
    for n,wanted in pins['proofFiles'].items():
        assert item(read(n))==wanted,n
    product=apply_expected(base,read('product.patch').decode(),PRODUCT)
    assert {n:item(b) for n,b in product.items()}==pins['expectedCorrectedProductSource']
    corrected=apply_expected(product,read('corrected-proof-observer.patch').decode(),OBSERVER)
    assert {n:item(b) for n,b in corrected.items()}==pins['expectedCorrectedInstrumentedSource']
    fixture=read('r100_draw_upload_tests.rs')
    assert item(fixture)==pins['fixture']
    return corrected|{FIXTURE:fixture}|{CONTROL+n:read(n) for n in pins['proofFiles'] if n!='r100_draw_upload_tests.rs'}

def main():
    p=argparse.ArgumentParser();p.add_argument('--repo',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);args=p.parse_args()
    repo=args.repo.resolve();here=pathlib.Path(__file__).resolve().parent
    assert str(here.relative_to(repo))+'/'==CONTROL
    def git(*cmd):return subprocess.check_output(['git','-C',str(repo),*cmd])
    assert git('show','-s','--format=%T',BASE).decode().strip()==TREE
    actual,tree,*parents=git('show','-s','--format=%H %T %P','HEAD').decode().strip().split()
    assert parents==[BASE] and actual!=BASE,'isolated unpublished corrected proof must have exactly accepted main as parent'
    assert git('status','--porcelain','--untracked-files=no')==b'','tracked checkout dirty'
    pinraw=(here/'retarget.json').read_bytes();pins=json.loads(pinraw)
    assert pins['acceptedMain']==BASE and pins['acceptedTree']==TREE
    assert pins['oldProof']['status']=='STRICT_GO_OLD_NEGATIVE_CONTROLS_REPRODUCED'
    assert pins['oldProof']['artifactSha256']=='78dcbf5457aafe8395cd784f41893742aa7fd04b85fff9c8a2cc4344ce8e36cc'
    base={n:git('show',BASE+':'+n) for n in CRITICAL}
    assert {n:git('rev-parse',BASE+':'+n).decode().strip() for n in base}==pins['acceptedBlobs']
    def read(n):
        path=repo/FIXTURE if n=='r100_draw_upload_tests.rs' else here/n
        return path.read_bytes()
    expected=expected_inputs(base,pins,read)
    relpin=CONTROL+'retarget.json'
    actual_files={}
    for n,data in expected.items():
        b=git('show',actual+':'+n);assert b==data,(n,'immutable corrected source/proof blob differs')
        assert (repo/n).read_bytes()==b,(n,'working input differs from immutable blob')
        actual_files[n]=item(b)
    assert git('show',actual+':'+relpin)==pinraw
    changed={n for n,b in expected.items() if n not in base or b!=base[n]}|{relpin}
    assert changed==set(pins['expectedChangedPaths'])
    diff=set(git('diff','--name-only',BASE,actual).decode().splitlines())
    assert diff==changed,('unexpected or missing lane-local changed paths',sorted(diff-changed),sorted(changed-diff))
    for n in changed:
        mode=git('ls-tree',actual,'--',n).split()[0]
        assert mode==b'100644',(n,mode)
    result={'schema':'tria-r100-corrected-gpu-source-receipt-v1','acceptedMain':BASE,'acceptedTree':TREE,
            'actualLaneProofCommit':actual,'actualLaneProofTree':tree,'actualParents':parents,
            'actualSourceFiles':actual_files,'laneLocalChangedPaths':sorted(diff),
            'controlWorkflowCommit':os.environ.get('GITHUB_SHA'),
            'run':os.environ.get('GITHUB_RUN_ID'),'attempt':os.environ.get('GITHUB_RUN_ATTEMPT'),'job':os.environ.get('GITHUB_JOB'),
            'retargetSha256':h(pinraw),'oldProof':pins['oldProof'],
            'scope':'corrected native Full-only product patches + frozen test-only observer/fault + fixture; no physical claim'}
    with args.out.open('x') as f:f.write(json.dumps(result,indent=2,sort_keys=True)+'\n')
    print('R100_CORRECTED_SOURCE_GO',actual,tree,len(actual_files))
if __name__=='__main__':main()
