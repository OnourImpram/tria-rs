#!/usr/bin/env python3
"""One exact source and one exact installed run of each selected Node transport fixture."""
import argparse,hashlib,json,pathlib,re,subprocess
P=argparse.ArgumentParser()
for k in ('lane','consumer','out','expected'):P.add_argument('--'+k,type=pathlib.Path,required=True)
P.add_argument('--supplement',action='store_true')
a=P.parse_args();L,Q,O=map(pathlib.Path.resolve,(a.lane,a.consumer,a.out));assert not O.exists();O.mkdir();H=lambda b:hashlib.sha256(b).hexdigest();spec=json.loads(a.expected.read_bytes());scopes=['manual','auto']+(['supplement'] if a.supplement else []);assert len(spec)==3
result={};fail=[]
for scope in scopes:
    x=spec[scope];d=O/scope;d.mkdir();f=L/'packages/tria-web/test'/x['file'];source=f.read_bytes();assert H(source)==x['sourceSHA256'];inst=source
    for old,new in x['replacements']:
        old,new=old.encode(),new.encode();assert inst.count(old)==1 and inst.count(new)==0;inst=inst.replace(old,new)
    assert H(inst)==x['installedSHA256'];restored=inst
    for old,new in reversed(x['replacements']):assert restored.count(new.encode())==1;restored=restored.replace(new.encode(),old.encode())
    assert restored==source;target=Q/x['file'];assert not target.exists();target.write_bytes(inst);(d/'source.mjs').write_bytes(source);(d/'installed.mjs').write_bytes(inst)
    outcomes=[]
    for mode,path,cwd in [('source',f,L),('installed',target,Q)]:
        r=subprocess.run(['node','--test','--test-reporter=tap',str(path)],cwd=cwd,capture_output=True);(d/(mode+'.stdout')).write_bytes(r.stdout);(d/(mode+'.stderr')).write_bytes(r.stderr);(d/(mode+'.exit')).write_text(str(r.returncode)+'\n')
        try:
            assert r.returncode==0 and not r.stderr
            log=r.stdout.decode();names=re.findall(r'^ok \d+ - (.+)$',log,re.M);assert names==x['testNames'];assert not re.search(r'^not ok ',log,re.M)
            for k,v in {'tests':x['count'],'pass':x['count'],'fail':0,'cancelled':0,'skipped':0,'todo':0}.items():assert re.findall(r'^# '+k+r' (\d+)$',log,re.M)==[str(v)]
            marker=x['marker'];rows=[] if marker is None else [line.removeprefix('# '+marker+' ') for line in log.splitlines() if line.startswith('# '+marker+' ')];assert rows==x['literalMarkerRows'];outcomes.append(rows)
        except Exception as e:fail.append({'scope':scope,'mode':mode,'error':repr(e)})
    if len(outcomes)==2:assert outcomes[0]==outcomes[1];result[scope]={'actualTestsPerMode':x['count'],'literalMarkerRowsPerMode':len(outcomes[0]),'fixtureSourceSHA256':H(source),'fixtureInstalledSHA256':H(inst),'inverseExact':True}
(O/'receipt.json').write_text(json.dumps({'status':'FAIL' if fail else 'PASS','scope':'synthetic EventTarget/native handle transport, not browser GPU','actualScopes':result,'failures':fail},indent=2,sort_keys=True)+'\n');assert not fail,fail
