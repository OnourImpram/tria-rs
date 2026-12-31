#!/usr/bin/env python3
"""Independent exact supplemental ownership observations; controlled Node only."""
import argparse,hashlib,json,os,re,subprocess
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
FIXTURE='85e6de53664fc734bb52f5c59d52d7bbd7cc8e33ddd4e7a004648f44745f5aae'
OLD='02701d53fb8414f3107588fbaaee7805ece659b7a15ec1dac1556a4876bca93a'
HTML='ac7b127a0f0e13a1d25bb6b79332eaf9d8438fca43eb42350418a654cb49ea1c'
BLOCK='f65cabd4ab3795a71a328d41fed3a08d2ed7422951e23477c65a81b0b76e8b97'
TITLES=('R104_SUPPLEMENT_REQUIRED detached restore cannot supersede pending owner',
 'R104_SUPPLEMENT_REQUIRED old lost cannot disturb same-backend replacement',
 'R104_SUPPLEMENT_REQUIRED old restored cannot disturb same-backend replacement',
 'R104_SUPPLEMENT_POSITIVE deliberate same-backend replacement and own recovery keep label and exact owner')
IDS=('detached-restore-pending','same-backend-detached-lost','same-backend-detached-restored','same-backend-current-recovery')
def read(p):
    assert p.resolve()==p and p.is_file() and not p.is_symlink(),p
    return p.read_bytes()
def main():
    p=argparse.ArgumentParser()
    for k in ('source-root','expected-commit','expected-tree','tap','stderr','exit'):p.add_argument('--'+k,required=True)
    p.add_argument('--mode',choices=('old','green'),required=True);a=p.parse_args();old=a.mode=='old'
    r=Path(a.source_root).resolve();s=Path(__file__).resolve().parent
    def git(*args):
        return subprocess.check_output(['git','-C',str(r),*args],env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
    commit,tree=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    assert (commit,tree)==(a.expected_commit,a.expected_tree)and not git('status','--porcelain','--untracked-files=no')
    source=read(r/'apps/studio/index.html');assert source==git('show','HEAD:apps/studio/index.html')
    start=b'function resetGpuCanvas() {';end=b'let lastTelemetry = null;'
    assert source.count(start)==source.count(end)==1
    block=source[source.index(start):source.index(end)]
    assert H(read(s/'context-events-supplemental.test.cjs'))==FIXTURE
    ob=read(s/'supplement-old-observations.json');assert H(ob)==OLD
    previous=json.loads(ob)
    tap=read(Path(a.tap).resolve());assert read(Path(a.stderr).resolve())==b'' and read(Path(a.exit).resolve())==(b'1\n'if old else b'0\n')
    lines=tap.decode().splitlines();pins=[json.loads(l.removeprefix('# R104_CONTEXT_SUPPLEMENT_SOURCE '))for l in lines if l.startswith('# R104_CONTEXT_SUPPLEMENT_SOURCE ')]
    assert pins==[{'htmlSha256':H(source),'blockSha256':H(block)}]
    assert (H(source),H(block))==(HTML,BLOCK) if old else H(block)!=BLOCK
    rows=[json.loads(l.removeprefix('# R104_CONTEXT_SUPPLEMENT '))for l in lines if l.startswith('# R104_CONTEXT_SUPPLEMENT ')]
    assert [q['id']for q in rows]==list(IDS) and all(q['pendingTimers']==0 for q in rows)
    assert [l for l in lines if re.fullmatch(r'(?:not )?ok \d+ - .*',l)]==[f'{"not ok" if old and i<3 else "ok"} {i+1} - {t}'for i,t in enumerate(TITLES)]
    for x in ('1..4','# tests 4','# suites 0','# pass '+('1'if old else'4'),'# fail '+('3'if old else'0'),'# cancelled 0','# skipped 0','# todo 0'):assert x in lines
    if old:
        assert rows==previous and lines.count("  code: 'ERR_ASSERTION'")==3 and lines.count('    false !== true')==3
    else:
        assert rows[3:]==previous[3:]
        expected=json.loads(ob)
        pending,lost,restored=expected[:3]
        pending['immediate']=pending['before'];pending['immediateStable']=True;pending['resolved']=True
        pending['after']={**pending['before'],'state':'Ready','active':2,'activeCanvas':pending['before']['currentCanvas'],
            'activeConnected':True,'engine':'auto','autoDisabled':False,'label':'WebGPU · 4× MSAA',
            'autoLabel':'WebGPU · 4× MSAA','dirty':True,'frees':[1,0]}
        lost['event']['prevented']=False;lost['event']['dispatch']=True
        for q in (lost,restored):
            q['stateStable']=q['immediateStable']=True;q['after']=q['immediate']=q['before']
        assert rows==expected,'exact supplemental ownership oracle'
    print(json.dumps({'schema':'tria-r104-studio-context-supplement-independent-v1','mode':a.mode,
      'source':{'commit':commit,'tree':tree,**pins[0]},'fixtureSha256':FIXTURE,'oldObservationsSha256':OLD,
      'healthy':1,'requiredRed':3 if old else 0,'requiredPassed':0 if old else 3,'tapSha256':H(tap),
      'observations':rows,'scope':'literal source in Node EventTarget controlled environment; no browser/native device/physical claim'},indent=2,sort_keys=True))
if __name__=='__main__':main()
