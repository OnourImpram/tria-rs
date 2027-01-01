import json,pathlib,re,sys
p=pathlib.Path(sys.argv[1]);kind=sys.argv[2];d=pathlib.Path(sys.argv[3]);log=(d/'stdout.log').read_text();assert (d/'exit').read_text().strip()=='1';assert not (d/'stderr.log').stat().st_size
spec={
'manual':('R109_GL2_RESTORE_GENERATION',3,3,'stale replacement must reject rather than resolve'),
'auto':('R109_GL2_AUTO_GENERATION',2,3,'original stale promise rejects despite automatic successor'),
 'text':('R109_WEB_TEXT',4,4,None), 'text-safety':('R109_TEXT_SAFETY',4,4,None)}
mark,red,green,err=spec[kind];rows=[json.loads(line.split(mark+' ',1)[1]) for line in log.splitlines() if line.startswith('# '+mark+' ') or line.startswith(mark+' ')];assert rows==json.loads((p/(kind+'-markers.json')).read_text()),kind
matches=list(re.finditer(r'^(not ok|ok) \d+ - (.+)$',log,re.M));outcomes=[list(m.groups()) for m in matches];assert outcomes==json.loads((p/(kind+'-outcomes.json')).read_text());assert len(outcomes)==red+green;assert sum(x[0]=='not ok' for x in outcomes)==red;assert sum(x[0]=='ok' for x in outcomes)==green
for n,x in enumerate(outcomes):
 status,name=x
 if kind in {'manual','auto'}: assert ('targeted:' in name)==(status=='not ok') and ('control:' in name)==(status=='ok')
 elif kind=='text': assert ('missing ' in name)==(status=='not ok') and ('healthy existing' in name)==(status=='ok')
 else: assert ('boundary and atomic ID rejection' in name)==(status=='not ok') and ('healthy' in name)==(status=='ok')
assert log.count("code: 'ERR_ASSERTION'")==red
for i,m in enumerate(matches):
 if m[1]!='not ok':continue
 block=log[m.end():matches[i+1].start() if i+1<len(matches) else len(log)]
 assert block.count("code: 'ERR_ASSERTION'")==1 and "failureType: 'testCodeFailure'" in block
 if kind=='manual': assert "expected: false" in block and "actual: true" in block and "operator: 'strictEqual'" in block and err in block
 elif kind=='auto': assert "expected:\n    ok: false\n    code: 'device_lost'" in block and "actual:\n    ok: true\n    code: ~" in block and "operator: 'deepStrictEqual'" in block and err in block
 else:
  msg='R109 raw create_text_geometry must exist' if ' raw ' in m[2] else 'R109 SDK fromText must exist'
  if kind=='text-safety':msg+=' before safety controls execute'
  assert msg in block and "expected: 'function'" in block and "actual: 'undefined'" in block and "operator: 'strictEqual'" in block

if err:assert log.count(err)==red
else:
 suffix=' before safety controls execute' if kind=='text-safety' else ''
 assert log.count('R109 SDK fromText must exist'+suffix)==2
 assert log.count('R109 raw create_text_geometry must exist'+suffix)==2
for k,v in [('tests',red+green),('pass',green),('fail',red),('suites',0),('cancelled',0),('skipped',0),('todo',0)]:
 assert re.findall(r'^# '+k+r' (\d+)$',log,re.M)==[str(v)],k
print(json.dumps({'status':'GO','scope':kind,'oldTargetFailures':red,'oldHealthyPasses':green,'exactMarkerRows':len(rows),'outcomes':outcomes},sort_keys=True))
