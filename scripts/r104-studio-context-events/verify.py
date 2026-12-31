#!/usr/bin/env python3
"""Independent strict R104 source/context event fixture audit, not hardware proof."""
import argparse
import hashlib
import json
import os
import re
import subprocess
from pathlib import Path

OLD_HTML = 'ac7b127a0f0e13a1d25bb6b79332eaf9d8438fca43eb42350418a654cb49ea1c'
OLD_BLOCK = 'f65cabd4ab3795a71a328d41fed3a08d2ed7422951e23477c65a81b0b76e8b97'
FIXTURE = 'e2bcdb1ac2e8a4a9fc418bc88b380b68487bf1c05503daa04e2326066a60828a'
OLD_DATA = '1d6e11b5b032bfcf5a9cf5bc8f7073449091b0d491b0553ccff45b23341f9719'
IDS = ('detached-loss-ready','detached-restore-ready','detached-loss-pending',
       'current-loss-restore','current-loss-pending','forced-cpu-restore')
TITLES = ('R104_REQUIRED detached loss cannot retire current owner',
          'R104_REQUIRED detached restore cannot replace current owner',
          'R104_REQUIRED detached loss cannot supersede pending current acquisition',
          'R104_POSITIVE current loss and restore retain recovery',
          'R104_POSITIVE current loss during acquisition retires only its eventual wrapper',
          'R104_POSITIVE forced CPU current restore remains ignored')

def sha(value):
    return hashlib.sha256(value).hexdigest()

def load_regular(p):
    assert p.is_file() and not p.is_symlink() and p.resolve()==p,p
    return p.read_bytes()

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode',required=True,choices=['old','green'])
    parser.add_argument('--source-root',required=True)
    parser.add_argument('--expected-commit',required=True)
    parser.add_argument('--expected-tree',required=True)
    parser.add_argument('--tap',required=True)
    parser.add_argument('--stderr',required=True)
    parser.add_argument('--exit',required=True)
    a=parser.parse_args()
    root=Path(a.source_root).resolve()
    support=Path(__file__).resolve().parent
    def git(*xs):
        return subprocess.check_output(['git','-C',str(root),*xs],
            env={**os.environ,'GIT_NO_LAZY_FETCH':'1'})
    commit,tree=git('rev-parse','HEAD','HEAD^{tree}').decode().splitlines()
    assert (commit,tree)==(a.expected_commit,a.expected_tree)
    assert not git('status','--porcelain','--untracked-files=no')
    source=load_regular(root/'apps/studio/index.html')
    assert git('show','HEAD:apps/studio/index.html')==source
    begin=b'function resetGpuCanvas() {'
    end=b'let lastTelemetry = null;'
    assert source.count(begin)==source.count(end)==1 and source.index(begin)<source.index(end)
    block=source[source.index(begin):source.index(end)]
    assert sha(load_regular(support/'context-events.test.cjs'))==FIXTURE
    old_wire=load_regular(support/'old-observations.json')
    assert sha(old_wire)==OLD_DATA
    old=json.loads(old_wire)
    tap=load_regular(Path(a.tap).resolve())
    stderr=load_regular(Path(a.stderr).resolve())
    status=load_regular(Path(a.exit).resolve())
    is_old=a.mode=='old'
    assert stderr==b'' and status==(b'1\n' if is_old else b'0\n')
    lines=tap.decode('utf-8').splitlines()
    source_rows=[json.loads(x.removeprefix('# R104_CONTEXT_SOURCE '))for x in lines if x.startswith('# R104_CONTEXT_SOURCE ')]
    assert source_rows==[dict(htmlSha256=sha(source),blockSha256=sha(block))]
    if is_old:
        assert sha(source)==OLD_HTML and sha(block)==OLD_BLOCK
    else:
        assert sha(block)!=OLD_BLOCK
    rows=[json.loads(x.removeprefix('# R104_CONTEXT '))for x in lines if x.startswith('# R104_CONTEXT ')]
    assert [r['id']for r in rows]==list(IDS)
    assert all(r['pendingTimers']==0 for r in rows)
    # Exactly the three expected OLD failures at the first state-stability
    # assertion, not arbitrary early crashes, false-positive test selectors or
    # different failing controls. Full raw equality is stronger than TAP alone.
    expected=[('not ok' if is_old and i<3 else 'ok')+f' {i+1} - {title}'for i,title in enumerate(TITLES)]
    outcomes=[x for x in lines if re.fullmatch(r'(?:not )?ok \d+ - .*',x)]
    assert outcomes==expected
    assert all(x in lines for x in ('1..6','# tests 6','# suites 0',
        '# pass '+('3'if is_old else'6'),'# fail '+('3'if is_old else'0'),
        '# cancelled 0','# skipped 0','# todo 0'))
    if is_old:
        assert rows==old
        assert lines.count("  code: 'ERR_ASSERTION'")==3
        assert lines.count('    false !== true')==3
    else:
        assert rows[3:]==old[3:],'healthy original raw markers changed'
        expected_new=[json.loads(json.dumps(row))for row in old[:3]]
        lost,restored,pending=expected_new
        # Event targeting and the starting state were already authenticated in
        # old. Corrected events must not alter active owner, current canvas,
        # counters, backend, label, dirtiness or notice. Only event cancel flag
        # and state stability change for ignored detached loss; restore creates no owner.
        for r in (lost,restored,pending):
            if r['event']['type']=='webglcontextlost':
                r['event']['prevented']=False
                r['event']['dispatch']=True
        lost['stateStable']=True
        lost['after']=lost['before']
        restored['stateStable']=restored['immediateStable']=True
        restored['immediate']=restored['after']=restored['before']
        pending['immediateStable']=True
        pending['immediate']=pending['before']
        pending['resolved']=True
        pending['after']={**pending['before'],'state':'Ready','active':2,
          'activeCanvas':pending['before']['currentCanvas'],'activeConnected':True,
          'label':'WebGPU · 4× MSAA','engine':'auto','autoDisabled':False,'dirty':True,
          'frees':[1,0]}
        assert rows[:3]==expected_new,'desired raw markers differ from exact ownership oracle'
    result={
      'schema':'tria-r104-studio-context-event-independent-v1','mode':a.mode,
      'source':{'commit':commit,'tree':tree,**source_rows[0]},
      'testSha256':FIXTURE,'oldObservationsSha256':OLD_DATA,
      'actualExit':int(status),'tapSha256':sha(tap),'tapBytes':len(tap),
      'rawRowsSha256':sha(json.dumps(rows,sort_keys=True,separators=(',',':')).encode()),
      'observations':rows,'healthy':3,'requiredRed':3 if is_old else 0,
      'requiredPassed':0 if is_old else 3,
      'scope':'exact inline Studio handler, Node EventTarget, controlled canvas/constructor/timers; no browser, trusted native event, physical GPU, or historical WebKit root cause claim'}
    print(json.dumps(result,indent=2,sort_keys=True))

if __name__=='__main__':
    main()
