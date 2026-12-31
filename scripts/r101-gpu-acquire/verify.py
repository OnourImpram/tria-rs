#!/usr/bin/env python3
"""Literal old/desired result guard. Never runs a browser or reconstructs marker rows."""
import argparse,hashlib,json,pathlib,re
P=pathlib.Path
HERE=P(__file__).resolve().parent
sha=lambda b:hashlib.sha256(b).hexdigest()
def strict_json(s):
    def unique(pairs):
        d={}
        for k,v in pairs:
            assert k not in d,'duplicate JSON key'
            d[k]=v
        return d
    return json.loads(s,object_pairs_hook=unique,parse_constant=lambda v:(_ for _ in ()).throw(ValueError(v)))
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--mode',choices=['red','green'],required=True)
    p.add_argument('--tap',type=P,required=True)
    p.add_argument('--stderr',type=P,required=True)
    p.add_argument('--exit',type=P,required=True)
    p.add_argument('--source',type=P,required=True)
    a=p.parse_args();pin=strict_json((HERE/'pins.json').read_text())
    fixture=(HERE/'ownership.test.cjs').read_bytes()
    assert sha(fixture)==pin['fixtureSha256']
    assert a.stderr.read_bytes()==b'','unexpected stderr'
    wanted=1 if a.mode=='red' else 0
    assert a.exit.read_text().strip()==str(wanted)
    raw=a.tap.read_bytes();text=raw.decode('utf-8','strict');lines=text.splitlines()
    assert lines[0]=='TAP version 13'
    prefix='# R101_ACQUIRE_SOURCE '
    sources=[strict_json(row.removeprefix(prefix))for row in lines if row.startswith(prefix)]
    source=a.source.read_bytes();s=source.decode('utf-8','strict')
    begin,end='function resetGpuCanvas() {','let lastTelemetry = null;'
    assert s.count(begin)==s.count(end)==1
    actual={'htmlSha256':sha(source),'blockSha256':sha(s[s.index(begin):s.index(end)].encode())}
    assert sources==[actual]
    if a.mode=='red':assert actual==pin['oldSource'],'old source literal identity changed'
    else:assert actual['blockSha256']!=pin['oldSource']['blockSha256'],'corrected acquire block unchanged'
    marker='# R101_ACQUIRE '
    rows=[strict_json(row.removeprefix(marker))for row in lines if row.startswith(marker)]
    assert rows==pin[a.mode],'missing, extra, reordered or changed ownership witness'
    ids=[r['id']for r in pin[a.mode]];assert len(ids)==len(set(ids))==11
    matches=[]
    pattern=re.compile(r'^(not ok|ok) (\d+) - R101_(REQUIRED|POSITIVE) ([-a-z0-9]+)$')
    for i,line in enumerate(lines):
        m=pattern.fullmatch(line)
        if m:matches.append((i,m.groups()))
    assert len(matches)==11
    # Other test results, malformed TAP rows or unexpectedly skipped tests are forbidden.
    assert sum(bool(re.match(r'^(?:not ok|ok)\b',l))for l in lines)==len(matches)
    assert lines.count('1..11')==1
    expected_failures=5 if a.mode=='red' else 0
    for i,(pos,(status,ordinal,kind,id))in enumerate(matches):
        assert int(ordinal)==i+1 and id==ids[i]
        assert kind==('REQUIRED' if i<5 else 'POSITIVE')
        expected='not ok' if i<expected_failures else 'ok'
        assert status==expected
        stop=matches[i+1][0] if i+1<len(matches) else len(lines)
        local=lines[pos:stop]
        if expected=='not ok':
            assert local.count("  failureType: 'testCodeFailure'")==1
            assert local.count("  code: 'ERR_ASSERTION'")==1
            assert local.count("  operator: 'deepStrictEqual'")==1
        else:assert not any(l.startswith('  failureType:')for l in local)
    for k,n in [('tests',11),('suites',0),('pass',11-expected_failures),('fail',expected_failures),('cancelled',0),('skipped',0),('todo',0)]:
        assert lines.count(f'# {k} {n}')==1
    for l in lines:
        assert '# SKIP'not in l and '# TODO'not in l
    marker_raw='\n'.join(line for line in lines if line.startswith(marker)).encode()
    result={'verified':True,'mode':a.mode,'source':actual,'oldCommit':pin['oldCommit'],'oldTree':pin['oldTree'],
      'fixtureSha256':sha(fixture),'pinsSha256':sha((HERE/'pins.json').read_bytes()),'tapSha256':sha(raw),
      'markerRawSha256':sha(marker_raw),'markerRows':rows,'exits':wanted,'pass':11-expected_failures,'failure':expected_failures,'positive':6,
      'scope':'actual literal template code; deterministic bounded fake scheduling/ownership, no GPU or historical loss-cause proof'}
    print(json.dumps(result,sort_keys=True,separators=(',',':')))
if __name__=='__main__':main()
