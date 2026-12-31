#!/usr/bin/env python3
"""Strict current browser, frozen actual old oracle and literal prior raw-frame join. No browser or build."""
import argparse,hashlib,importlib.util,json,os,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
B='e962137a1b61ae4a4b923966d8e082dcef0f54ac';BT='5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0'
T='4365a220c75166e19f65375b0b0345500288260a'
PINS={
 'browser.cjs':'59977c5a85708ca933745c9c8f89221ce6d1cbd33551980cb8a15ecdd258a438',
 'verify-browser.py':'213de9b851874ddd27e06328f631b119acb319b4e37bda33033d0331a1dba3ff',
 'current-browser.cjs':'9d76dee19c10f42cda5fd28d74f7994fc19fea0216d88d837bb927876532228d',
 'prepare-current.py':'92c1b7edf404bf7e3a31e7e80d5a14b6eccc8231795b52f431e1b768026839d2',
 'accepted-old.json':'b0f3fb42513ada4198027f0f919535e5fafe38c5d7912d71ff9f333bb6e67d5e',
 'accepted-origin.json':'eaddf95a583c752f354d3aad14263b1733a5b3632aff65287616e0e7c37c9862',
 'modifier-routing.test.cjs':'bc4d86aa1e5303f835d071765a5374423497168dc507dbc8a1054fec73858f47',
 'matrix.json':'53069626551f028961d16c0373b0b8512c0178b376a983c3e4ea166406e673f4',
 'verify-pure.py':'2e9cae50a740691d8bd6ab7d6fa03427fadb877a2cc0680eeff10be4b70a463e'
}
def need(v,m):
 if not v:raise ValueError(m)
def read(p):
 need(p.is_file()and not p.is_symlink()and p.resolve()==p,'literal regular '+str(p));return p.read_bytes()
def git(r,*args):return subprocess.check_output(['git','-C',str(r),*args],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
def ct(r):
 c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();need(not git(r,'status','--porcelain','--untracked-files=no'),'clean exact source');return dict(commit=c,tree=t)
def main():
 p=argparse.ArgumentParser()
 for n in ('host','source','pages','binding','evidence'):p.add_argument(n,type=Path)
 a=p.parse_args();t,r,pages,bp,e=map(lambda x:x.resolve(),(a.host,a.source,a.pages,a.binding,a.evidence));s=Path(__file__).resolve().parent
 host,source=ct(t),ct(r);runner=dict(runId=int(os.environ['GITHUB_RUN_ID']),attempt=int(os.environ['GITHUB_RUN_ATTEMPT']),job=os.environ['GITHUB_JOB'])
 need(host!=source and host['commit']==os.environ['GITHUB_SHA']and source['tree']==T and all(git(x,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[B]for x in (t,r)),'exact isolated current helper and product')
 for n,h in PINS.items():
  q=s/n;need(H(read(q))==h and read(q)==git(t,'show','HEAD:'+q.relative_to(t).as_posix()),'literal exact frozen/current helper '+n)
 q=Path(__file__).resolve();need(read(q)==git(t,'show','HEAD:'+q.relative_to(t).as_posix()),'literal current independent verifier')
 oldscript=read(s/'browser.cjs');newscript=read(s/'current-browser.cjs')
 begin=b'function provenance(';end=b'\nasync function settle('
 need(all(x.count(begin)==x.count(end)==1 and x.index(begin)<x.index(end)for x in (oldscript,newscript))and oldscript[:oldscript.index(begin)]==newscript[:newscript.index(begin)]and oldscript[oldscript.index(end):]==newscript[newscript.index(end):],'exact browser scenarios and assertions; only source provenance carrier differs')
 sys.dont_write_bytecode=True
 spec=importlib.util.spec_from_file_location('r105_frozen_browser_oracle',s/'verify-browser.py')
 v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)
 oldbytes=read(s/'accepted-old.json');old=v.J(oldbytes)
 need(old['schema']=='tria-r105-modifier-accepted-old-v2-v1'and old['source']==dict(commit=B,tree=BT)and (old['runId'],old['jobId'],old['attempt'],old['artifactId'])==(53043830464,164249512802,1,18363025572),'literal admitted actual OLD original, not failed V1')
 need(old['artifact']==dict(bytes=4838856,sha256='26dc3b5d1097158ec2af6f4d8aa0834824d7152fd8a59608368c566cb2318ff3')and old['strictReceipt']==dict(bytes=19759,sha256='faff66adbd18e4d5dd2571bbf2b8f4c33403ddbc4a4bdd00b1f38245f3f3fc33')and old['counts']==dict(oldRed=5,healthy=4,rawFiles=30,rgba=21,principalEvents=12),'exact independently admitted original archive and receipt')
 need(old['transportBrowserSha256']==PINS['browser.cjs']and old['oldBrowserGuardSha256']==PINS['verify-browser.py'],'actual amended native-file transport and same frozen oracle')
 prep=read(e/'prepare.json');prepared=v.J(prep)
 q=subprocess.run([sys.executable,'-B',str(s/'prepare-current.py'),str(t),str(r),str(pages),str(bp)],capture_output=True)
 need(q.returncode==0 and not q.stderr and q.stdout==prep,'independent exact current same-job preparation replay')
 need(read(e/'prepare.exit')==read(e/'browser.exit')==b'0\n'and read(e/'prepare.stderr')==read(e/'browser.stderr')==b'','actual green browser and preparation exit, no setup error')
 expect=dict(host=host,source=source,base=dict(commit=B,tree=BT),runner=runner,prepared=M(prep),compileOrigin=runner,studio=prepared['studio'],acceptedOld=M(oldbytes),reusedAcceptedMain=False)
 b=read(e/'browser.json');report=v.J(b)
 need(report['schema']=='tria-r105-modifier-browser-v1'and report['source']==expect and report['browser']=='151.0.7922.34'and report['playwright']=='1.62.1'and report['viewport']==[1280,800]and report['fixture']==old['fixture']==dict(bytes=1328,sha256='396154f1a756e4696fa01c5cfd62785a9bc0502dca780458c9d9e4cd14561b17'),'actual current source-bound native browser/tooling')
 need((report['oldRed'],report['fixed'],report['healthy'])==(0,5,4),'exact actual five corrected target and four positive controls')
 signals=report['signals'];need(all(signals[k]==[]for k in ('pageErrors','external','requestFailed','http'))and all(x['type']=='warning'for x in signals['console']),'no script/network/console errors')
 need([x['id']for x in report['cases']]==[x['id']for x in old['cases']]==[x[0]for x in v.SPECS],'exact actual current and prior OLD browser cases')
 raw=e/'raw';seen=set();prior_seen=set();out=[];joins=[];trusted_transport=[]
 for q,oldcase,spec in zip(report['cases'],old['cases'],v.SPECS):
  n=q['id']+'.json';trace=read(raw/n);need(q['trace']=={'file':n,**M(trace)}and n not in seen,'literal actual trace bytes');seen.add(n)
  trace_data=v.J(trace);result=v.judge(raw,trace_data,spec,seen,False)
  need(q['status']==result['status']and q['frames']==result['frames'],'literal actual report and frozen current judge')
  out.append(result)
  oldtrace=oldcase['trace'];need(oldtrace['file']==n and n not in prior_seen and old['raw'][n]=={k:oldtrace[k]for k in ('bytes','sha256')},'literal admitted old trace metadata');prior_seen.add(n)
  prior_frames=oldcase['frames'];frames=result['frames'];required=spec[3]
  need(len(prior_frames)==len(frames)and oldcase['status']==('old_modifier_consumed'if required else'healthy'),'literal old phase and frame count')
  if spec[1]=='local':
   rec=trace_data['setupTrace']['records'];changes=[x for x in rec['actions']if x['type']=='change'and x['id']=='file']
   need(len(changes)==1 and changes[0]['trusted']is True,'native file transport trusted change retained')
   trusted_transport.append(dict(case=q['id'],change=changes[0],files=rec['files']))
  if not required:
   need(len(result['steps'])==len(oldcase['steps']),'literal healthy action count')
   for prev,now in zip(oldcase['steps'],result['steps']):
    # Independent browser contexts can begin at different render serials;
    # the frozen judge still requires a genuine new frame or exact no-op.
    need({k:x for k,x in now.items()if k not in ('beforeSerial','afterSerial')}=={k:x for k,x in prev.items()if k not in ('beforeSerial','afterSerial')}and (now['afterSerial']>now['beforeSerial'])==(prev['afterSerial']>prev['beforeSerial']),'all healthy native/DOM and actual frame-advance behavior matches OLD')
  else:
   need(len(oldcase['steps'])==len(result['steps'])==1 and oldcase['steps'][0]['event']['trusted']is True and oldcase['steps'][0]['event']['prevented']is True and oldcase['steps'][0]['pixelsChanged']is True,'actual admitted old target consumed and changed pixels')
   need({**oldcase['steps'][0]['event'],'prevented':False}==result['steps'][0]['event']and result['steps'][0]['pixelsChanged']is False,'same exact trusted key, corrected ownership')
  for i,(prev,now)in enumerate(zip(prior_frames,frames)):
   name=prev['file'];need(name==now['file']and name not in prior_seen and old['raw'][name]=={k:prev[k]for k in ('bytes','sha256')},'literal admitted old RGBA metadata')
   prior_seen.add(name)
   expected=prior_frames[0]if required and i>0 else prev
   need({**expected,'file':now['file']}==now,'exact current complete RGBA equals old baseline or healthy same-name frame '+name)
   if required and i>0:need(prev['sha256']!=expected['sha256'],'old target changed actual pixels before correction')
   joins.append(dict(case=q['id'],file=name,old={'bytes':prev['bytes'],'sha256':prev['sha256']},current=M(read(raw/name)),matchesOldFile=expected['file']))
 need(len(seen)==30 and {x.name for x in raw.iterdir()}==seen and sum(len(x['frames'])for x in out)==21 and len(prior_seen)==30 and prior_seen==set(old['raw']),'exact 9 trace and 21 complete actual current and prior raw inventories')
 need(len(joins)==21 and sum(x['file']!=x['matchesOldFile']for x in joins)==5 and len(trusted_transport)==2,'16 exact same-name old/current frames plus five corrected frames equal actual old before')
 print(json.dumps({'schema':'tria-r105-modifier-browser-independent-current-v1','source':expect,'oldRed':0,'fixed':5,'healthy':4,'rawFiles':30,'rgbaFrames':21,'observations':out,'report':M(b),'signals':signals,'trustedTransport':trusted_transport,'oldJoin':{'oldProof':M(oldbytes),'sameNameFrames':16,'correctedToOldBaseline':5,'frames':joins},'scope':'actual current page-delivered trusted DOM keydown and genuine CPU/WASM full canvas pixels, literal previous accepted frame parity; no OS/browser-global shortcut or physical GPU claim'},sort_keys=True,indent=2))
if __name__=='__main__':main()
