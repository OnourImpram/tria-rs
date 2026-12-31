#!/usr/bin/env python3
"""Strict actual OLD modifier-key browser oracle. No browser or compiler run."""
import argparse,hashlib,json,math,os,re,subprocess,sys
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
M=lambda b:dict(bytes=len(b),sha256=H(b))
B='e962137a1b61ae4a4b923966d8e082dcef0f54ac';BT='5ba9b6ba984a6fcd75e8121b92aad6f5f6520af0'
CPU='CPU · Rust/WASM';OLD_NAME='R100Peer';NEW_NAME='R105 Unsaved Peer'
SPECS=[
 ('ctrl-digit-local','local',[('Control+2','2',True,False,False,False)],True),
 ('ctrl-orbit','viewport',[('Control+ArrowRight','ArrowRight',True,False,False,False)],True),
 ('alt-orbit','viewport',[('Alt+ArrowUp','ArrowUp',False,False,True,False)],True),
 ('meta-orbit','viewport',[('Meta+ArrowLeft','ArrowLeft',False,True,False,False)],True),
 ('ctrl-alt-orbit','viewport',[('Control+Alt+ArrowDown','ArrowDown',True,False,True,False)],True),
 ('plain-digit','viewport',[('2','2',False,False,False,False)],False),
 ('plain-orbit','viewport',[('ArrowRight','ArrowRight',False,False,False,False)],False),
 ('edit-chords','local',[('Control+z','z',True,False,False,False),('Control+y','y',True,False,False,False),('Meta+z','z',False,True,False,False),('Meta+Shift+z','z',False,True,False,True)],False),
 ('input-focus','input',[('Control+a','a',True,False,False,False)],False),
]
def need(v,m):
 if not v:raise ValueError(m)
def read(p):
 need(p.is_file()and not p.is_symlink()and p.resolve()==p,'literal regular '+str(p));return p.read_bytes()
def unique(items):
 d={}
 for k,v in items:need(k not in d,'duplicate JSON key '+k);d[k]=v
 return d
J=lambda b:json.loads(b,object_pairs_hook=unique,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def git(r,*xs):return subprocess.check_output(['git','-C',str(r),*xs],env={**os.environ,'GIT_NO_LAZY_FETCH':'1','GIT_TERMINAL_PROMPT':'0'})
def ct(r):
 c,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();need(not git(r,'status','--porcelain','--untracked-files=no'),'clean exact source');return dict(commit=c,tree=t)
def integer(x):return type(x)is int and x>=0
def finite(x):return type(x)in(int,float)and math.isfinite(x)
def preview(u,r,nu,nr):return dict(undoCount=u,redoCount=r,nextUndo=nu,nextRedo=nr)
def state(s):
 need(set(s)=={'studio','scene','name','sceneButton','camera','tree','selected','selectedId','picked','history','undo','redo','engine','backend','forcedCpu','dirty','busy','serial','frame','address','focus'},'exact state fields')
 need(all(integer(s[k])for k in ('studio','scene','selectedId','serial'))and s['studio']>0 and s['serial']>0 and s['scene']<=10,'actual stable document/scene/serial identities')
 need(type(s['name'])is str and type(s['selected'])is str and type(s['picked'])is str,'actual DOM/native names')
 need(s['sceneButton']==['true'if i==s['scene']else'false'for i in range(10)],'actual authored scene button selection')
 need(s['engine']=='cpu'and s['backend']==CPU and s['forcedCpu']is True and s['dirty']is s['busy']is False,'actual settled CPU/WASM route')
 c=s['camera'];need(set(c)=={'yaw','pitch','zoom','time','playing'}and all(finite(c[k])for k in ('yaw','pitch','zoom','time'))and c['playing']is False and .22<=c['zoom']<=3.6,'actual paused finite camera')
 tree=s['tree'];need(isinstance(tree,list)and tree and all(set(n)=={'id','name','depth','visible','selected'}and integer(n['id'])and integer(n['depth'])and isinstance(n['name'],str)and type(n['visible'])is type(n['selected'])is bool for n in tree)and len({n['id']for n in tree})==len(tree),'actual literal native tree')
 hist=s['history'];need(set(hist)=={'undoCount','redoCount','nextUndo','nextRedo'}and integer(hist['undoCount'])and integer(hist['redoCount'])and type(s['undo'])is type(s['redo'])is bool and s['undo']==(hist['undoCount']>0)and s['redo']==(hist['redoCount']>0),'literal native history')
 f=s['frame'];need(set(f)=={'scene','hidden','gpuHidden','physical','rect','documentHidden'}and f['scene']==str(s['scene'])and f['hidden']is f['documentHidden']is False and f['gpuHidden']is True and all(integer(q)and 0<q<=720 for q in f['physical'])and len(f['physical'])==2 and len(f['rect'])==2 and all(finite(q)and q>0 for q in f['rect']),'actual visible successfully rendered CPU canvas')
 a=s['address'];need(set(a)=={'path','query','hash','length','timeOrigin','navigationEntries'}and a['path']=='/tria-rs/studio/'and a['query']=='?scene=gltf-pbr-gallery&keep=r105-modifier-proof'and a['hash']=='#cpu'and integer(a['length'])and a['length']>0 and a['navigationEntries']==1 and finite(a['timeOrigin'])and a['timeOrigin']>0,'actual route retained, no external/native navigation claim')
 q=s['focus'];need(set(q)=={'id','tag','documentHasFocus','input'}and isinstance(q['id'],str)and isinstance(q['tag'],str)and q['documentHasFocus']is True,'actual focus')
 if q['input']is not None:
  x=q['input'];need(set(x)=={'value','start','end'}and isinstance(x['value'],str)and integer(x['start'])and integer(x['end'])and 0<=x['start']<=x['end']<=len(x['value']),'actual input selection')
 return s
def same(a,b,except_keys=()):
 need({k:v for k,v in a.items()if k not in except_keys}=={k:v for k,v in b.items()if k not in except_keys},'stable actual state except '+str(except_keys))
def frame(raw,c,name,seen):
 s=state(c['state']);p=c['pixels'];need(set(c)=={'state','pixels'}and set(p)=={'file','bytes','sha256','width','height','colors'}and p['file']==name+'.rgba' and p['file']not in seen,'unique actual raw CPU capture')
 b=read(raw/p['file']);seen.add(p['file']);w,h=s['frame']['physical'];need(M(b)=={k:p[k]for k in ('bytes','sha256')}and [p['width'],p['height']]==[w,h]and len(b)==w*h*4,'literal full raw CPU bytes')
 colors=len(set(memoryview(b)[i:i+4].tobytes()for i in range(0,len(b),4)))
 need(colors==p['colors']and colors>32 and all(b[i]==255 for i in range(3,len(b),4)),'independent actual opaque nonblank pixel count')
 return s,b
def event(step,spec,focus,prevented):
 chord,key,ctrl,meta,alt,shift=spec;need(step['chord']==chord,'actual exact input chord')
 es=step['events'];need(es and all(set(e)=={'key','id','tag','trusted','repeat','prevented','ctrl','meta','alt','shift','altGraph'}and e['trusted']is True and e['repeat']is False and all(type(e[k])is bool for k in ('prevented','ctrl','meta','alt','shift','altGraph'))for e in es),'actual trusted browser DOM keydown observations')
 matches=[e for e in es if e['key'].lower()==key.lower()];need(len(matches)==1 and matches[0]==step['principal'],'exact one page-delivered principal keydown')
 e=matches[0];need((e['id'],e['tag'])==(focus['id'],focus['tag']) and [e['ctrl'],e['meta'],e['alt'],e['shift']]==[ctrl,meta,alt,shift]and e['prevented']is prevented,'actual modifier flags and app prevention')
 for x in es:
  if x is not e:need(x['key']in ('Control','Meta','Alt','Shift','AltGraph')and x['prevented']is False,'only genuine accompanying modifier keys unconsumed')
 return e
def local_setup(q,b):
 need(set(q)=={'imported','selected','renamed','records','fixture'}and q['fixture']=={'bytes':1328,'sha256':'396154f1a756e4696fa01c5cfd62785a9bc0502dca780458c9d9e4cd14561b17'},'exact prior actual local fixture')
 i,s,r=map(state,(q['imported'],q['selected'],q['renamed']))
 need(i['studio']==s['studio']==r['studio']==b['studio']and i['scene']==s['scene']==r['scene']==b['scene']==10,'same actual imported document throughout setup')
 need([n['name']for n in i['tree']]==['R100Branch','R100Child',OLD_NAME]and [n['name']for n in s['tree']]==['R100Branch','R100Child',OLD_NAME] and s['selected']==OLD_NAME,'actual imported native hierarchy selection')
 need([n['name']for n in r['tree']]==[n['name']for n in b['tree']]==['R100Branch','R100Child',NEW_NAME]and r['selected']==b['selected']==NEW_NAME and s['selectedId']==r['selectedId']==b['selectedId'] and r['history']==b['history']==preview(1,0,'rename',None),'actual unsaved local rename history')
 need(i['history']==s['history']==preview(0,0,None,None) and r['serial']==s['serial'],'metadata rename retains existing frame')
 rec=q['records'];need(rec['files']==[[{'name':'r105-modifier-proof.glb','bytes':1328}]],'actual browser filechooser selected exact fixture')
 actions=rec['actions']
 for id in ('open','tab-tree','apply-node-name','studio-skip-viewport'):
  need(any(x['type']=='click'and x['id']==id and x['trusted']is True for x in actions),'actual trusted UI setup '+id)
 need(any(x['type']=='click'and x['nodeId']==str(s['selectedId'])and x['trusted']is True for x in actions)and any(x['type']=='change'and x['id']=='file'and x['trusted']is True for x in actions),'actual trusted selection and file input')
def changed_scene(a,ab,z,zb):
 need(a['studio']!=z['studio']and z['scene']==1 and z['name']=='Physical PBR Matrix'and z['serial']>a['serial']and ab!=zb and a['address']==z['address'] and z['focus']['id']=='viewport','actual new Exhibit, frame and pixels following scene action')
 need(z['history']==preview(0,0,None,None) and z['selected']=='' and all(n['name']!=NEW_NAME for n in z['tree']),'actual replaced document loses old local unsaved state')
def orbit(a,ab,z,zb,dyaw,dpitch):
 same(a,z,('camera','serial'))
 c,d=a['camera'],z['camera'];need(all(c[k]==d[k]for k in ('zoom','time','playing'))and abs(d['yaw']-(c['yaw']+dyaw))<1e-12 and abs(d['pitch']-(c['pitch']+dpitch))<1e-12 and z['serial']>a['serial']and ab!=zb,'actual changed camera and real new pixel frame')
def judge(raw,t,spec,seen,old):
 id,setup,steps,required=spec
 need(set(t)=={'id','setup','required','initial','setupTrace','before','steps','status'}and (t['id'],t['setup'],t['required'])==(id,setup,required)and len(t['steps'])==len(steps),'exact ordered trace shape')
 initial=state(t['initial']);need(initial['scene']==0 and initial['focus']['tag']=='BODY','actual initial authored scene and retained startup focus')
 a,ab=frame(raw,t['before'],id+'-before',seen);need(a['focus']['id']==('hierarchy-find'if setup=='input'else'viewport'),'actual keyboard target before action')
 if setup=='local':local_setup(t['setupTrace'],a)
 elif setup=='viewport':need(t['setupTrace']is None and a['scene']==0 and a['studio']==initial['studio']and a['tree']==initial['tree']and a['camera']==initial['camera'],'actual viewport-only focus setup, untouched document')
 else:
  q=t['setupTrace'];need(q['state']==a and a['focus']['input']==dict(value='R105 keyboard control',start=21,end=21),'actual focused normal search input before key')
  need(any(x['type']=='click'and x['id']=='tab-tree'and x['trusted']is True for x in q['actions']),'actual tab control activation')
 out=[];status=('old_modifier_consumed'if old else'fixed_modifier_ignored')if required else'healthy'
 need(t['status']==status,'exact expected old/fixed/healthy trace')
 for i,(step,ks)in enumerate(zip(t['steps'],steps),1):
  need(set(step)=={'chord','principal','events','after','status'}and step['status']==status,'exact step status')
  z,zb=frame(raw,step['after'],id+'-step'+str(i),seen)
  event(step,ks,a['focus'],(old if required else id!='input-focus'))
  need(a['address']==z['address'],'no actual page navigation or reload')
  if required and not old:same(a,z);need(ab==zb,'ignored modifier leaves literal current frame unchanged')
  elif id in ('ctrl-digit-local','plain-digit'):changed_scene(a,ab,z,zb)
  elif id in ('ctrl-orbit','plain-orbit','alt-orbit','meta-orbit','ctrl-alt-orbit'):
   dy,dp={'ctrl-orbit':(-.119,0),'plain-orbit':(-.119,0),'alt-orbit':(0,.102),'meta-orbit':(.119,0),'ctrl-alt-orbit':(0,-.102)}[id]
   orbit(a,ab,z,zb,dy,dp)
  elif id=='edit-chords':
   wanted=OLD_NAME if i%2 else NEW_NAME
   hist=preview(0,1,None,'rename')if i%2 else preview(1,0,'rename',None)
   same(a,z,('tree','selected','picked','history','undo','redo','serial'))
   need(z['selected']==z['picked']==wanted and z['history']==hist and z['serial']>a['serial']and ab==zb,'actual documented edit chord, native history and unchanged geometry pixels')
   expect=[{**n,'name':wanted}if n['id']==a['selectedId']else n for n in a['tree']]
   need(z['tree']==expect and z['selectedId']==a['selectedId'],'exact retained selected identity and one metadata-only name change')
  else:
   same(a,z,('focus',));need(z['focus']=={**a['focus'],'input':{'value':'R105 keyboard control','start':0,'end':21}}and ab==zb,'normal actual input selection, no scene/camera/frame change')
  out.append(dict(chord=ks[0],event=step['principal'],beforeStudio=a['studio'],afterStudio=z['studio'],beforeScene=a['scene'],afterScene=z['scene'],beforeSerial=a['serial'],afterSerial=z['serial'],pixelsChanged=ab!=zb))
  a,ab=z,zb
 return dict(id=id,status=status,steps=out,frames=[t['before']['pixels'],*[x['after']['pixels']for x in t['steps']]])
def main():
 p=argparse.ArgumentParser()
 for n in ('host','source','pages','binding','evidence'):p.add_argument(n,type=Path)
 a=p.parse_args();t,r,pages,bp,e=map(lambda x:x.resolve(),(a.host,a.source,a.pages,a.binding,a.evidence));s=Path(__file__).resolve().parent
 host,source=ct(t),ct(r);runner=dict(runId=int(os.environ['GITHUB_RUN_ID']),attempt=int(os.environ['GITHUB_RUN_ATTEMPT']),job=os.environ['GITHUB_JOB'])
 need(host['commit']==os.environ['GITHUB_SHA']and source==dict(commit=B,tree=BT)and git(t,'rev-list','--parents','-n','1','HEAD').decode().split()[1:]==[B],'literal actual accepted main OLD and direct control host')
 for n in ('browser.cjs','prepare-old.py','verify-browser.py'):
  q=s/n;need(read(q)==git(t,'show','HEAD:'+q.relative_to(t).as_posix()),'literal frozen host helper '+n)
 need(H(read(s/'browser.cjs'))=='59977c5a85708ca933745c9c8f89221ce6d1cbd33551980cb8a15ecdd258a438','exact frozen actual browser scenario')
 prep=read(e/'prepare.json');prepared=J(prep)
 q=subprocess.run([sys.executable,'-B',str(s/'prepare-old.py'),str(t),str(r),str(pages),str(bp)],capture_output=True)
 need(q.returncode==0 and not q.stderr and q.stdout==prep,'independent exact accepted-main preparation replay')
 need(read(e/'prepare.exit')==b'0\n'and read(e/'prepare.stderr')==read(e/'browser.stderr')==b''and read(e/'browser.exit')==b'1\n','actual old named red browser exit, not setup error')
 expect=dict(host=host,source=source,runner=runner,prepared=M(prep),compileOrigin=prepared['compileOrigin'],studio=prepared['studio'],acceptedOrigin=prepared['acceptedOrigin'],reusedAcceptedMain=True)
 b=read(e/'browser.json');report=J(b)
 need(report['schema']=='tria-r105-modifier-browser-v1'and report['source']==expect and report['browser']=='151.0.7922.34'and report['playwright']=='1.62.1'and report['viewport']==[1280,800]and report['fixture']=={'bytes':1328,'sha256':'396154f1a756e4696fa01c5cfd62785a9bc0502dca780458c9d9e4cd14561b17'},'actual source-bound native browser/tooling')
 need((report['oldRed'],report['fixed'],report['healthy'])==(5,0,4),'exact actual five old target and four healthy lanes')
 signals=report['signals'];need(all(signals[k]==[]for k in ('pageErrors','external','requestFailed','http'))and all(x['type']=='warning'for x in signals['console']),'no script/network/console errors')
 need([x['id']for x in report['cases']]==[x[0]for x in SPECS],'exact actual browser cases')
 raw=e/'raw';seen=set();out=[]
 for q,spec in zip(report['cases'],SPECS):
  n=q['id']+'.json';trace=read(raw/n);need(q['trace']=={'file':n,**M(trace)}and n not in seen,'literal actual trace bytes');seen.add(n)
  result=judge(raw,J(trace),spec,seen,True)
  need(q['status']==result['status']and q['frames']==result['frames'],'literal report and independent trace/control join')
  out.append(result)
 need(len(seen)==30 and {x.name for x in raw.iterdir()}==seen and sum(len(x['frames'])for x in out)==21,'exact 9 trace and 21 complete actual CPU RGBA captures')
 print(json.dumps({'schema':'tria-r105-modifier-browser-independent-old-v1','source':expect,'oldRed':5,'fixed':0,'healthy':4,'rawFiles':30,'rgbaFrames':21,'observations':out,'report':M(b),'signals':signals,'scope':'actual browser delivered trusted DOM keyboard events and genuine CPU/WASM full canvas pixels; no OS/browser global shortcut behavior or physical GPU claim'},sort_keys=True,indent=2))
if __name__=='__main__':main()
