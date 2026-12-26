"""R68 actual generated WGSL clipboard/download test-only comparator."""
import argparse,hashlib,json,math,re,subprocess,sys,tempfile
from copy import deepcopy
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
pair=lambda b:{'bytes':len(b),'sha256':H(b)}
SCOPE='Actual standalone CPU Studio generated WGSL retrieval and browser clipboard permissions; no GPU shader execution claim'
FILES=('apps/studio/index.html','scripts/r68-studio-wgsl/wgsl-browser.cjs','scripts/r68-studio-wgsl/verify-wgsl.py')
VIEWS=(('desktop',1440,900),('mobile',390,844));MODES=('granted','denied')
COPY='copy-wgsl';DOWNLOAD='download-wgsl';CODE='wgsl-code'
SUCCESS='Copied generated WGSL to clipboard.'
DENIED='Clipboard unavailable. Use Download WGSL.'
LABEL='Generated WGSL source'
def keys(x,v):assert isinstance(x,dict) and set(x)==set(v),(set(x),set(v))
def strict(b):
 def pairs(xs):
  d={}
  for k,v in xs:assert k not in d;d[k]=v
  return d
 return json.loads(b,object_pairs_hook=pairs,parse_constant=lambda x:(_ for _ in ()).throw(ValueError(x)))
def reg(p):
 assert p.is_file() and not p.is_symlink() and p.resolve()==p.absolute(),p
 return p.read_bytes()
def address(a):
 keys(a,('path','search','hash','historyLength','navigationEntries','timeOrigin'))
 assert (a['path'],a['search'],a['hash'])==('/tria-rs/studio/','?scene=live-shader-graph&keep=opaque%20value','#cpu')
 assert type(a['historyLength']) is int and a['historyLength']>=1 and a['navigationEntries']==1 and isinstance(a['timeOrigin'],(int,float)) and a['timeOrigin']>0
def focus(f,id=None,tag=None):
 keys(f,('id','tag','path','focusVisible','documentHasFocus','rect','viewport','scrollWidth','outlineWidth','outlineStyle'))
 assert isinstance(f['id'],str) and isinstance(f['tag'],str) and isinstance(f['path'],str) and f['path'].startswith('html')
 assert all(type(f[k]) is bool for k in ('focusVisible','documentHasFocus'))
 if id is not None:assert f['id']==id and f['tag']==tag and f['focusVisible'] and f['documentHasFocus']
 keys(f['rect'],('x','y','w','h'));assert all(type(v) in (int,float) and math.isfinite(v) for v in f['rect'].values())
 assert all(type(v) in (int,float) and v>0 for v in f['viewport']) and type(f['scrollWidth']) is int and f['scrollWidth']>0
def nav(x,id,tag,mobile=False,readable=False):
 keys(x,('trace','active'));assert isinstance(x['trace'],list) and 1<=len(x['trace'])<=192
 for f in x['trace']:focus(f)
 assert len({(f['path'],f['documentHasFocus']) for f in x['trace']})==len(x['trace'])
 f=x['active'];focus(f,id,tag);assert f==x['trace'][-1]
 r=f['rect'];w,h=f['viewport'];assert r['w']>0 and r['h']>0 and r['x']>=-1 and r['y']>=-1 and r['x']+r['w']<=w+1 and r['y']+r['h']<=h+1
 if mobile and id==DOWNLOAD:assert r['w']>=44 and r['h']>=44
 if readable:assert f['outlineWidth']>=2 and f['outlineStyle'] not in ('none','hidden') and f['scrollWidth']<=w+1
def state(s,preset,source):
 keys(s,('scene','name','picked','tree','camera','engine','backend','forcedCpu','forcedWebGl2','address','guideCount','preset','info','stage','meta','shaderHidden','nativeWgsl','displayWgsl'))
 assert (s['scene'],s['name'],s['picked'],s['engine'],s['backend'],s['forcedCpu'],s['forcedWebGl2'],s['guideCount'],s['shaderHidden'])==(7,'Live Shader Graph','—','cpu','CPU · Rust/WASM',True,False,1,False)
 address(s['address']);assert s['preset']==str(preset)
 keys(s['camera'],('yaw','pitch','zoom','time','playing'))
 assert s['camera']['playing'] is False and s['camera']['time']==0 and s['camera']['zoom']>0
 assert all(type(s['camera'][k]) in (int,float) and math.isfinite(s['camera'][k]) for k in ('yaw','pitch','zoom','time'))
 assert isinstance(s['tree'],list) and len(s['tree'])>=2
 ids=[]
 for r in s['tree']:
  keys(r,('id','name','depth','visible','selected'))
  assert type(r['id']) is int and type(r['depth']) is int and r['depth']>=0 and isinstance(r['name'],str) and type(r['visible']) is bool and r['selected'] is False
  ids.append(r['id'])
 assert len(ids)==len(set(ids))
 info=strict(s['info']);assert info['preset']==preset and info['name']==('hologram' if preset==0 else 'displaced_waves') and bool(info['hasVertexStage']) is (preset==6)
 assert s['stage']==('FRAG' if preset==0 else 'VERT + FRAG') and re.fullmatch('[0-9a-f]{16}',info['hash'])
 assert s['meta']==f'{info["liveNodes"]} live / {info["eliminatedNodes"]} pruned · #{info["hash"][:8]}'
 assert s['nativeWgsl']==s['displayWgsl']==source
def notice(x):
 keys(x,('notice','status','code'));keys(x['notice'],('text','hidden'));assert isinstance(x['notice']['text'],str) and type(x['notice']['hidden']) is bool
 keys(x['code'],('tabIndex','label'))
 if x['status'] is not None:keys(x['status'],('text','role','live'));assert x['status']['role']=='status'
class Evidence:
 def __init__(self,d):self.d=d.resolve();self.seen=set()
 def read(self,p,n):
  assert p['file']==n and n not in self.seen and re.fullmatch('[a-z0-9-]+[.](?:rgba|wgsl)',n)
  b=reg(self.d/n);assert pair(b)=={k:p[k] for k in ('bytes','sha256')};self.seen.add(n);return b
 def frame(self,q,n):
  keys(q,('scene','serial','w','h','file','bytes','sha256'));assert q['scene']==7 and all(type(q[k]) is int and q[k]>0 for k in ('serial','w','h'))
  b=self.read(q,n);assert len(b)==q['w']*q['h']*4 and len(set(memoryview(b).cast('I')))>32
  return b
 def finish(self,n):assert self.seen=={p.name for p in self.d.iterdir()} and len(self.seen)==n
def inspect(raw,rc,path):
 r=strict(raw);keys(r,('schema','scope','source','playwright','browser','lanes','noJs','signals','targetPassed'))
 assert (r['schema'],r['scope'],r['playwright'])==('tria-r68-studio-wgsl-v1',SCOPE,'1.62.1')
 assert re.fullmatch('[0-9]+[.][0-9]+[.][0-9]+[.][0-9]+',r['browser']) and r['signals']=={'errors':[],'external':[],'http':[]}
 counts=[x['count'] for x in r['lanes']]+[x['downloadCount'] for x in r['noJs']]
 assert len(counts)==6 and set(counts) in ({0},{1});desired=counts==[1]*6
 assert r['targetPassed'] is desired and rc==int(not desired)
 ev=Evidence(path);sources={};rows=[]
 for l,(v,w,h,m) in zip(r['lanes'],[(v,w,h,m) for v,w,h in VIEWS for m in MODES],strict=True):
  keys(l,('view','w','h','permission','perm','initial','first','count','rows','away','back'))
  assert (l['view'],l['w'],l['h'],l['permission'])==(v,w,h,m) and l['perm']=={'available':True,'state':m}
  focus(l['initial']);assert l['initial']['tag']=='BODY' and l['initial']['documentHasFocus'];focus(l['first'],'studio-skip-viewport','BUTTON')
  first=None
  for x,preset in zip(l['rows'],(0,6),strict=True):
   keys(x,('preset','select','source','before','afterCopy','copy','copyCall','clipboard','noticeBefore','noticeAfter','frames','download','codeFocus'));assert x['preset']==preset
   prefix=v+'-'+m+'-p'+str(preset);nav(x['select'],'shader-preset','SELECT');nav(x['copy'],COPY,'BUTTON')
   src=ev.read(x['source'],prefix+'.wgsl');text=src.decode();spec=pair(src)
   assert '@fragment' in text and 'fn fs_main' in text
   if preset==6:assert '@vertex' in text and 'fn vs_main' in text
   if preset in sources:assert sources[preset]==src
   else:sources[preset]=src
   if first is None:first=spec
   state(x['before'],preset,spec);state(x['afterCopy'],preset,spec);assert x['before']==x['afterCopy']
   keys(x['copyCall'],('text','settled','ok','error'))
   assert x['copyCall']['text'].encode()==src and x['copyCall']['settled'] is True
   notice(x['noticeBefore']);notice(x['noticeAfter']);assert x['noticeBefore']['notice']['hidden'] is True
   if desired:
    assert x['noticeAfter']['status']['text']==(SUCCESS if m=='granted' else DENIED)
    assert x['noticeAfter']['code']=={'tabIndex':'0','label':LABEL}
   else:
    assert x['noticeAfter']['status'] is None and x['noticeAfter']['code']['tabIndex'] is None
    if m=='granted':assert x['noticeAfter']['notice']=={'text':SUCCESS,'hidden':False}
    else:assert x['noticeAfter']['notice']==x['noticeBefore']['notice']
   if m=='granted':
    assert x['copyCall']['ok'] is True and x['copyCall']['error'] is None and x['clipboard'].encode()==src
   else:
    assert x['copyCall']['ok'] is False and x['clipboard'] is None
    keys(x['copyCall']['error'],('name','message'));assert x['copyCall']['error']['name'] in ('NotAllowedError','SecurityError') and x['copyCall']['error']['message']
   f=x['frames'];keys(f,('before','after'));b=ev.frame(f['before'],prefix+'-before.rgba');a=ev.frame(f['after'],prefix+'-after-copy.rgba');assert a==b and (f['before']['w'],f['before']['h'])==(f['after']['w'],f['after']['h'])
   if desired:
    d=x['download'];keys(d,('activation','name','file','bytes','sha256','state','frame'));nav(d['activation'],DOWNLOAD,'BUTTON',v=='mobile');assert d['name']=='tria-generated.wgsl'
    assert ev.read(d,prefix+'-download.wgsl')==src and d['state']==x['before']
    assert ev.frame(d['frame'],prefix+'-after-download.rgba')==b
    nav(x['codeFocus'],CODE,'PRE',readable=True)
   else:assert x['download'] is None and x['codeFocus'] is None
   rows.append({'view':v,'permission':m,'preset':preset,'source':spec,'nativeClipboardResultExact':True,'nativeDownloadExact':desired,'fullCpuControlExact':True})
  assert l['away']=={'scene':1,'shaderHidden':True,'copyVisible':False,'downloadVisible':False}
  assert l['back']=={'preset':'0','source':first,'display':first,'guideCount':1}
 assert sources[0]!=sources[6]
 for n,(v,w,h) in zip(r['noJs'],VIEWS,strict=True):
  assert n=={'view':v,'w':w,'h':h,'generated':'','shaderHidden':True,'copyVisible':False,'downloadCount':int(desired),'downloadVisible':False,'skipHidden':True,'guideCount':1}
 ev.finish(40 if desired else 24)
 return {'scope':SCOPE,'classification':'observed_native_wgsl_retrieval' if desired else 'confirmed_guarded_old_wgsl_retrieval_gap','runnerExit':rc,'raw':pair(raw),'browser':r['browser'],'playwright':r['playwright'],'rows':rows,'actualGrantedCopies':4,'actualDeniedCopies':4,'actualNativeDownloads':8 if desired else 0,'sourceFiles':8,'rawRgba':24 if desired else 16,'noJsControls':2,'allExact':True}
def provenance(raw,a):
    r=strict(raw)["source"];keys(r,("commit","tree","buildCommit","buildTree","runId","attempt","job","files","built","origin"))
    host=strict(reg(a.expected_host.resolve()))
    assert {k:r[k] for k in ("commit","tree","buildCommit","buildTree","runId","attempt","job")}==host
    assert all(re.fullmatch("[0-9a-f]{40}",host[k]) for k in ("commit","tree","buildCommit","buildTree"))
    assert all(type(host[k]) is int and host[k]>0 for k in ("runId","attempt")) and re.fullmatch("[A-Za-z0-9_-]+",host["job"])
    T,B,P=a.test_source.resolve(),a.build_source.resolve(),a.pages.resolve()
    G=lambda d,*x:subprocess.check_output(["git","-C",str(d),*x])
    for d,c,t in ((T,r["commit"],r["tree"]),(B,r["buildCommit"],r["buildTree"])):
        assert G(d,"rev-parse","HEAD","HEAD^{tree}").decode().splitlines()==[c,t] and not G(d,"status","--porcelain","--untracked-files=no")
    assert set(r["files"])==set(FILES)
    for n,pin in r["files"].items():
        root=B if n.startswith("apps/") else T
        b=reg(root/n);assert b==G(root,"show","HEAD:"+n) and pair(b)==pin,n
    sys.path.insert(0,str(B/"scripts"))
    from artifact_inputs import verify_binding
    from package import project,validate_studio,STUDIO
    p=P/"studio/index.html";b=reg(p);bb=reg(a.binding.resolve());binding=strict(bb)
    verify_binding(B,{n for n,_ in project(B)},"studio",binding,{STUDIO:p})
    assert validate_studio(p)==binding["embedded_wasm_sha256"]
    for n,h in binding["inputs"]["files"].items():assert H(G(B,"show","HEAD:"+n))==h,n
    built={**pair(b),"bindingSha256":H(bb),"bindingBytes":len(bb),"embeddedWasmSha256":binding["embedded_wasm_sha256"],"inputCount":len(binding["inputs"]["files"]),"inputSha256":binding["inputs"]["sha256"]}
    assert built==r["built"]
    ob=reg(a.origin.resolve());oi=strict(ob)
    assert re.fullmatch("[0-9a-f]{64}",a.expected_origin_sha) and H(ob)==a.expected_origin_sha and r["origin"]==pair(ob)
    assert oi["schema"]=="tria-r68-studio-build-origin-v1" and oi["source"]=={"commit":r["buildCommit"],"tree":r["buildTree"]} and oi["studio"]==built
    if a.expect=="old":
        assert oi["mode"]=="reused_verified_main_pages" and oi["compileOrigin"]["runId"]!=r["runId"]
        for n in ("deploymentArtifact","browserArtifact"):
            v=oi["compileOrigin"][n];assert v["artifact"]>0 and v["bytes"]>0 and re.fullmatch("[0-9a-f]{64}",v["sha256"])
    else:
        assert oi["mode"]=="fresh_for_observation" and oi["compileOrigin"]=={k:r[k] for k in ("runId","attempt","job")}
    return r,oi
def self_test():
 # Pure synthetic parser controls only: no actual clipboard, runtime or WGSL compiler proof.
 def synthetic(d,desired):
  def source(p):return (('@vertex fn vs_main() {}\n' if p==6 else '')+'@fragment fn fs_main() {}\n').encode()
  def act(v,id,tag):
   w,h=dict((name,(w,h)) for name,w,h in VIEWS)[v]
   return {'id':id,'tag':tag,'path':'html > synthetic-'+id,'focusVisible':tag!='BODY','documentHasFocus':True,'rect':{'x':2,'y':2,'w':80,'h':44},'viewport':[w,h],'scrollWidth':w,'outlineWidth':2,'outlineStyle':'solid'}
  def nav0(v,id,tag):
   a=act(v,id,tag);return {'trace':[a],'active':a}
  def st(p,src):
   h='1234567890123456' if p==0 else 'abcdef0123456789'
   info={'preset':p,'name':'hologram' if p==0 else 'displaced_waves','liveNodes':4,'eliminatedNodes':0,'hasVertexStage':p==6,'hash':h,'param0':0}
   return {'scene':7,'name':'Live Shader Graph','picked':'—','tree':[{'id':1,'name':'root','depth':0,'visible':True,'selected':False},{'id':2,'name':'mesh','depth':1,'visible':True,'selected':False}],
     'camera':{'yaw':.44,'pitch':.28,'zoom':1,'time':0,'playing':False},'engine':'cpu','backend':'CPU · Rust/WASM','forcedCpu':True,'forcedWebGl2':False,
     'address':{'path':'/tria-rs/studio/','search':'?scene=live-shader-graph&keep=opaque%20value','hash':'#cpu','historyLength':2,'navigationEntries':1,'timeOrigin':1},'guideCount':1,'preset':str(p),'info':json.dumps(info),
     'stage':'FRAG' if p==0 else 'VERT + FRAG','meta':'4 live / 0 pruned · #'+h[:8],'shaderHidden':False,'nativeWgsl':src,'displayWgsl':src}
  def f(n,b):(d/n).write_bytes(b);return {'file':n,**pair(b)}
  def rgba(n,p,serial):
   b=bytes(v for i in range(64) for v in ((i+p)%256,(i*3)%256,(i*7)%256,255));return {'scene':7,'serial':serial,'w':8,'h':8,**f(n,b)}
  ls=[];no=[]
  for v,w,h in VIEWS:
   for m in MODES:
    rr=[];b0=None
    for p in (0,6):
     pref=v+'-'+m+'-p'+str(p);b=source(p);src=f(pref+'.wgsl',b);ss=st(p,pair(b))
     if b0 is None:b0=pair(b)
     before={'notice':{'text':'','hidden':True},'status':{'text':'','role':'status','live':None} if desired else None,'code':{'tabIndex':'0','label':LABEL} if desired else {'tabIndex':None,'label':None}}
     after=deepcopy(before)
     if desired:after['status']['text']=SUCCESS if m=='granted' else DENIED
     elif m=='granted':after['notice']={'text':SUCCESS,'hidden':False}
     download=None;code=None
     if desired:
      download={'activation':nav0(v,DOWNLOAD,'BUTTON'),'name':'tria-generated.wgsl',**f(pref+'-download.wgsl',b),'state':deepcopy(ss),'frame':rgba(pref+'-after-download.rgba',p,3)}
      code=nav0(v,CODE,'PRE')
     rr.append({'preset':p,'select':nav0(v,'shader-preset','SELECT'),'source':src,'before':ss,'afterCopy':deepcopy(ss),'copy':nav0(v,COPY,'BUTTON'),
       'copyCall':{'text':b.decode(),'settled':True,'ok':m=='granted','error':None if m=='granted' else {'name':'NotAllowedError','message':'synthetic test only'}},
       'clipboard':b.decode() if m=='granted' else None,'noticeBefore':before,'noticeAfter':after,'frames':{'before':rgba(pref+'-before.rgba',p,1),'after':rgba(pref+'-after-copy.rgba',p,2)},'download':download,'codeFocus':code})
    ls.append({'view':v,'w':w,'h':h,'permission':m,'perm':{'available':True,'state':m},'initial':act(v,'','BODY'),'first':act(v,'studio-skip-viewport','BUTTON'),'count':int(desired),'rows':rr,
      'away':{'scene':1,'shaderHidden':True,'copyVisible':False,'downloadVisible':False},'back':{'preset':'0','source':b0,'display':b0,'guideCount':1}})
   no.append({'view':v,'w':w,'h':h,'generated':'','shaderHidden':True,'copyVisible':False,'downloadCount':int(desired),'downloadVisible':False,'skipHidden':True,'guideCount':1})
  return {'schema':'tria-r68-studio-wgsl-v1','scope':SCOPE,'source':{},'playwright':'1.62.1','browser':'151.0.0.1','lanes':ls,'noJs':no,'signals':{'errors':[],'external':[],'http':[]},'targetPassed':desired}
 enc=lambda x:json.dumps(x).encode()
 with tempfile.TemporaryDirectory() as td:
  d=Path(td);a=d/'old';b=d/'new';a.mkdir();b.mkdir();x=synthetic(a,False);y=synthetic(b,True)
  assert inspect(enc(x),1,a)['classification']=='confirmed_guarded_old_wgsl_retrieval_gap'
  assert inspect(enc(y),0,b)['classification']=='observed_native_wgsl_retrieval'
  def reject(fn,new=True,rc=None):
   z=deepcopy(y if new else x);fn(z)
   try:inspect(enc(z),int(not new) if rc is None else rc,b if new else a)
   except (AssertionError,TypeError,KeyError,ValueError):return
   raise AssertionError('Malformed/mixed observation accepted')
  reject(lambda z:z['lanes'].pop())
  reject(lambda z:z['lanes'][0].update(count=0))
  reject(lambda z:z['lanes'][0]['perm'].update(state='denied'))
  reject(lambda z:z['lanes'][1]['rows'][0]['copyCall'].update(ok=True,error=None))
  reject(lambda z:z['lanes'][0]['rows'][0].update(clipboard='incorrect'))
  reject(lambda z:z['lanes'][0]['rows'][0]['source'].update(sha256='0'*64))
  reject(lambda z:z['lanes'][0]['back'].update(source={'bytes':0,'sha256':'0'*64}))
  reject(lambda z:z['lanes'][0]['rows'][0]['download'].update(name='wrong.wgsl'))
  reject(lambda z:z['lanes'][0]['rows'][0]['frames']['after'].update(sha256='0'*64))
  reject(lambda z:z['lanes'][0]['rows'][0]['codeFocus']['active'].update(id='copy-wgsl'))
  reject(lambda z:z['noJs'][0].update(downloadVisible=True))
  reject(lambda z:z['lanes'][0]['rows'][0]['afterCopy']['camera'].update(yaw=1))
  reject(lambda z:z['lanes'][1]['rows'][0]['noticeAfter']['status'].update(text=SUCCESS))
  reject(lambda z:z['lanes'][1]['rows'][0]['noticeAfter']['notice'].update(text=SUCCESS,hidden=False),False)
  reject(lambda z:z['lanes'][0]['rows'][0]['before']['tree'][1].update(id=1))
  reject(lambda z:z['lanes'][0]['rows'][0]['before'].update(guideCount=0))
  reject(lambda z:z['signals']['external'].append('network'))
  reject(lambda z:None,True,1)
 print('Parser-only R68 WGSL checks: exact old/desired branches; 18 malformed/mixed rejected; no actual browser claim.')
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--self-test',action='store_true')
 for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence'):p.add_argument('--'+n,type=Path)
 p.add_argument('--expect',choices=('old','desired'));p.add_argument('--expected-origin-sha')
 a=p.parse_args()
 if a.self_test:self_test();return
 assert all(getattr(a,n.replace('-','_')) is not None for n in ('raw','runner-exit','test-source','build-source','pages','binding','origin','expected-host','evidence','expect','expected-origin-sha'))
 raw=reg(a.raw.resolve());rc=reg(a.runner_exit.resolve());assert rc in (b'0\n',b'1\n')
 r=inspect(raw,int(rc),a.evidence);assert r['classification']==('confirmed_guarded_old_wgsl_retrieval_gap' if a.expect=='old' else 'observed_native_wgsl_retrieval')
 r['source'],r['compileOrigin']=provenance(raw,a);print(json.dumps(r,indent=2))
if __name__=='__main__':main()
