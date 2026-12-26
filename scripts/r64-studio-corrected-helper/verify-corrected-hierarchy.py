"""Corrected helper provenance join; frozen original inspect_view is the
independent native/keyboard oracle. No modification to its source."""
import argparse,hashlib,importlib.util,json,re
from copy import deepcopy
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
SHA=lambda s:isinstance(s,str) and bool(re.fullmatch('[a-f0-9]{64}',s))
GIT=lambda s:isinstance(s,str) and bool(re.fullmatch('[a-f0-9]{40}',s))
A='0ee78676809bbe507e9ff48d6924e01a017a0df1';AT='f948f958f91e5d276e5efb52dd2dd5108f98a4da'
TEMPLATE='9c0de6bf75005602086768fc8b7fd4347271686d263a77344dd22b72e7e8de1a'
def module(path):
 assert H(path.read_bytes())=='e06b82226bdff0841808c0774f09e4314804531895d07a86f025d7fa2141069b'
 spec=importlib.util.spec_from_file_location('frozen_r64_old_guard',path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def inspect(mod,raw,cfg,approved,approved_sha,runner_exit):
 assert set(cfg)=={'mode','sourceCommit','sourceTree','productCommit','productTree','acceptedMain','acceptedTree','approvedSha256','studioDeltaSha256','templateSha256','studioSha256','studioBytes','studioInputCount','studioInputSha256','studioBindingSha256','embeddedWasmSha256','buildRunId','buildRunAttempt','buildJobName'}
 assert cfg['mode']=='hosted-corrected-build' and cfg['acceptedMain']==A and cfg['acceptedTree']==AT
 assert all(GIT(cfg[k]) for k in ('sourceCommit','sourceTree','productCommit','productTree'))
 assert all(SHA(cfg[k]) for k in ('approvedSha256','studioDeltaSha256','templateSha256','studioSha256','studioInputSha256','studioBindingSha256','embeddedWasmSha256'))
 assert cfg['approvedSha256']==approved_sha and cfg['templateSha256']==TEMPLATE
 assert cfg['productCommit']==approved['productCommit'] and cfg['productTree']==approved['productTree']
 assert cfg['studioDeltaSha256']==approved['deltaSha256'] and cfg['studioInputCount']==approved['studioInputCount'] and cfg['studioInputSha256']==approved['studioInputSha256']
 assert type(cfg['studioBytes']) is int and 0<cfg['studioBytes']<=8*1024*1024
 assert type(cfg['studioInputCount']) is int and cfg['studioInputCount']>0
 assert all(type(cfg[k]) is int and cfg[k]>0 for k in ('buildRunId','buildRunAttempt')) and re.fullmatch('[A-Za-z0-9_-]+',cfg['buildJobName'])
 r=json.loads(raw);mod.keys(r,('schema','scope','source','playwright','browser','views','signals','targetPassed'))
 assert r['schema']=='tria-r64-studio-hierarchy-keyboard-v1' and r['scope']==mod.SCOPE and r['source']==cfg
 assert r['playwright']=='1.62.1' and re.fullmatch(r'\d+\.\d+\.\d+\.\d+',r['browser'])
 assert r['signals']=={'errors':[],'external':[],'http':[]} and r['targetPassed'] is True and runner_exit==0
 assert isinstance(r['views'],list) and len(r['views'])==len(mod.VIEWS)
 views=[mod.inspect_view(v,*spec) for v,spec in zip(r['views'],mod.VIEWS,strict=True)]
 assert all(v['classification']=='desired' for v in views)
 return {'scope':'Strict R64 corrected hierarchy keyboard native CPU WASM only, frozen original view oracle; no hardware or screen-reader claim',
 'classification':'observed_no_gap','runnerExit':runner_exit,'rawBytes':len(raw),'rawSha256':H(raw),'source':cfg,
 'browser':r['browser'],'playwright':r['playwright'],'views':views,'nativeHealthyControls':8,'keyboardDirections':12,'allExact':True}
def selftest(m):
 raw,_=m.synthetic(True);approved={'productCommit':'1'*40,'productTree':'2'*40,'deltaSha256':'3'*64,'studioInputCount':213,'studioInputSha256':'4'*64}
 cfg={'mode':'hosted-corrected-build','sourceCommit':'5'*40,'sourceTree':'6'*40,'productCommit':'1'*40,'productTree':'2'*40,
 'acceptedMain':A,'acceptedTree':AT,'approvedSha256':'7'*64,'studioDeltaSha256':'3'*64,'templateSha256':TEMPLATE,'studioSha256':'8'*64,
 'studioBytes':123,'studioInputCount':213,'studioInputSha256':'4'*64,'studioBindingSha256':'9'*64,'embeddedWasmSha256':'a'*64,
 'buildRunId':1,'buildRunAttempt':1,'buildJobName':'test'}
 raw['source']=cfg;enc=lambda x:json.dumps(x).encode()
 assert inspect(m,enc(raw),cfg,approved,'7'*64,0)['classification']=='observed_no_gap'
 for key,val in [('mode','hosted-build'),('productTree','b'*40),('approvedSha256','b'*64),('studioDeltaSha256','b'*64),('providerArtifact',1)]:
  bad={**cfg,key:val};x=deepcopy(raw);x['source']=bad
  try:inspect(m,enc(x),bad,approved,'7'*64,0)
  except AssertionError:pass
  else:raise AssertionError('Malformed corrected provenance accepted')
 old,_=m.synthetic(False);old['source']=cfg
 try:inspect(m,enc(old),cfg,approved,'7'*64,1)
 except AssertionError:pass
 else:raise AssertionError('Old baseline admitted as corrected')
 print('Parser-only corrected wrapper: 1 valid synthetic desired, 6 malformed/old rejects; no browser/native claim.')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--guard',required=True,type=Path);p.add_argument('--self-test',action='store_true')
 p.add_argument('--raw',type=Path);p.add_argument('--config',type=Path);p.add_argument('--approved',type=Path);p.add_argument('--approved-sha256');p.add_argument('--runner-exit',type=Path)
 a=p.parse_args();m=module(a.guard)
 if a.self_test:selftest(m);return
 assert a.raw and a.config and a.approved and a.runner_exit and SHA(a.approved_sha256)
 b=a.approved.read_bytes();assert H(b)==a.approved_sha256
 assert a.runner_exit.read_text().strip()=='0'
 print(json.dumps(inspect(m,a.raw.read_bytes(),json.loads(a.config.read_bytes()),json.loads(b),a.approved_sha256,0),indent=2))
if __name__=='__main__':main()
