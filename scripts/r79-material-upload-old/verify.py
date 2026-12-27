#!/usr/bin/env python3
"""Independent R79 actual native logical material queue-write oracle (not GPU timing)."""
import argparse,hashlib,json,re,struct
from pathlib import Path
H=lambda b:hashlib.sha256(b).hexdigest()
row=lambda b:{"bytes":len(b),"sha256":H(b)}
S=128;R=240;P="R79_MATERIAL_UPLOAD_"
PAL=((255,0,0,255),(0,255,0,255),(0,0,255,255),(255,255,0,255));BLACK=(0,0,0,255)
# phase, active source draw count, wanted offset in rows, wanted row count
PHASES=(("cold",1024,0,1024),("warm",1024,0,0),("transform-only",1024,0,0),("one-row-edit",1024,512,1),("warm-edit",1024,0,0),("shrink",512,0,0),("regrow",768,512,256),("grow",4096,0,4096),("warm-grow",4096,0,0),("scattered",4096,0,4096),("rotate",4096,0,4096),("empty",0,0,1),("restore",4096,0,4096),("clear-cache",4096,0,4096),("warm-clear",4096,0,0),("portable-recovery",4096,0,0),("backend-recovery",4096,0,4096))
MODES=(("full1","WebGpuFull",1),("full4","WebGpuFull",4),("tier1","WebGl2Downlevel",1))
def need(v,m):
 if not v:raise AssertionError(m)
def tint(i,phase):
 return PAL[(i+int(phase>=3 and i==512)+int(phase>=9 and i in (0,4095)))%4]
def ids(index):
 n=PHASES[index][1];a=list(range(n))
 return a[17:]+a[:17] if index>=10 else a
def image(index):
 n=PHASES[index][1]
 # Four physical pixels per visible tile, original ID derives from screen.
 return bytes(v for y in range(S) for x in range(S) for v in (tint((y//2)*64+x//2,index)if (y//2)*64+x//2<n else BLACK))
def extent(mode,rows):
 if mode!="tier1":return (0,0)
 needed=rows*15
 return (needed,1)if needed<=2048 else (2048,(needed+2047)//2048)
def full_bytes(mode,rows):
 x,y=extent(mode,rows)
 return rows*R if mode!="tier1"else x*y*16
def check_table(data,mode,index):
 order=ids(index);rows=max(len(order),1)
 need(len(data)==full_bytes(mode,rows),"full independent reference upload length")
 if not order:
  need(data[:R]==bytes(R),"exact empty dummy material")
 for pos,ordinal in enumerate(order):
  packed=data[pos*R:(pos+1)*R]
  need(struct.unpack_from("<4f",packed)==tuple(v/255 for v in tint(ordinal,index)),"independent base row color")
  need(struct.unpack_from("<f",packed,36)[0]==.25+ordinal/8192,"independent roughness row order")
  flags=struct.unpack_from("<f" if mode=="tier1"else "<I",packed,96)[0]
  need(flags==513,"independent material flags")
 need(not any(data[rows*R:]),"explicit zero texture padding")
def model(index,mode,phase,role):
 name,n,start,wanted=PHASES[index];rows=max(n,1)
 cap=262144 if index<7 else 1048576
 ext=extent(mode,rows)
 byte_count=full_bytes(mode,rows)
 if mode=="tier1"or role=="reference"or phase=="legacy":
  calls,offset,length=1,0,byte_count
 else:
  calls,offset,length=int(wanted!=0),start*R,wanted*R
 return rows,cap,ext,calls,offset,length
def expected_markers(phase):
 old=phase=="legacy";need(old or phase=="desired","phase")
 out=[]
 for mode,tier,samples in MODES:
  for role in ("candidate","reference"):out.append(("adapter",mode,role,tier,samples))
  total=ref_total=call_total=red=0
  for i,(name,active,_,_) in enumerate(PHASES):
   if name=="portable-recovery":out.append(f"{P}PORTABLE mode={mode} typed_frame=true writes=0")
   if name=="backend-recovery":out.append(f"{P}BACKEND mode={mode} real_callback=true consumed_once=true writes=0")
   for role in ("candidate","reference"):
    rows,cap,ext,calls,off,length=model(i,mode,phase,role)
    out.append(f"{P}ROW mode={mode} phase={name} role={role} materials={rows} calls={calls} offset={off} bytes={length} capacity={cap} extent={ext[0]}x{ext[1]} rgba_exact=true table_exact=true")
    if role=="candidate":
     total+=length;call_total+=calls
     if (calls,off,length)!=model(i,mode,"desired",role)[3:]:red+=1
    else:ref_total+=length
  need(red==(9 if old and mode!="tier1"else 0),"independent gap count")
  need(total==(10486000 if mode=="tier1"else 10383600 if old else 6205920),"independent phase sum")
  out.append(f"{P}MODE mode={mode} phases=17 unresolved={red} calls={call_total} bytes={total} reference_bytes={ref_total} raw=68")
 out.append(f"{P}DONE phase={phase} targets=18 unresolved={18 if old else 0} healthy=33 raw=204")
 return out
def inventory():
 return {f"{m}-{p[0]}-{r}.{k}"for m,_,_ in MODES for p in PHASES for r in ("candidate","reference") for k in ("rgba","upload")}
def verify(log,reader,names,phase,exit_code,prior=None):
 old=phase=="legacy";expected=expected_markers(phase)
 actual=re.findall(r"^(?:test [^ ]+ \.\.\. )?(R79_MATERIAL_UPLOAD_[^\n]+)",log,re.M)
 need(len(expected)==len(actual),"complete marker count/order")
 adapters=[]
 for a,b in zip(actual,expected):
  if isinstance(b,tuple):
   _,m,r,t,n=b
   need(a.startswith(f"{P}ADAPTER mode={m} role={r} tier={t} samples={n} AdapterInfo {{")and re.search(r'name: "[^"\n]*llvmpipe[^"\n]*"',a,re.I)and "device_type: Cpu"in a and "backend: Vulkan"in a,"actual software Vulkan identity")
   adapters.append(a)
  else:need(a==b,"exact marker "+str(b))
 need(len(adapters)==6,"two actual adapter requests per native mode")
 if old:
  need(exit_code==101 and len(re.findall(r"panicked at",log))==1 and re.search(r"assertion `left == right` failed: R79 redundant full-tier material upload capability\s+left: 18\s+right: 0",log)and re.search(r"test result: FAILED\. 0 passed; 1 failed;",log),"sole deliberate old red")
 else:need(exit_code==0 and "panicked at"not in log and re.search(r"test result: ok\. 1 passed; 0 failed;",log),"actual desired success")
 need(names==inventory()and len(names)==204,"complete immutable image/payload inventory")
 result={};changed_targets=set();modes={}
 def raw(name):
  need(name not in result,"duplicate raw "+name)
  b=reader(name);result[name]=row(b);return b
 for mode,_,_ in MODES:
  capacity=0;memory=bytearray();total=ref_total=calls_total=0
  for i,(name,n,_,_) in enumerate(PHASES):
   expect=image(i)
   reference=raw(f"{mode}-{name}-reference.rgba");actual_img=raw(f"{mode}-{name}-candidate.rgba")
   need(reference==expect and actual_img==expect,"whole independent rendered RGBA "+mode+"/"+name)
   source=raw(f"{mode}-{name}-reference.upload");check_table(source,mode,i)
   pay=raw(f"{mode}-{name}-candidate.upload")
   rows,cap,ext,calls,off,length=model(i,mode,phase,"candidate")
   need(len(pay)==length and len(source)==full_bytes(mode,rows),"actual payload length")
   total+=length;ref_total+=len(source);calls_total+=calls
   if mode=="tier1":need(pay==source,"Tier1 exact unchanged padded payload")
   else:
    if capacity!=cap:capacity=cap;memory=bytearray(b"\xcd"*cap);need(off==0 and length==rows*R,"all new active rows initialized")
    need(pay==source[off:off+length],"actual dirty bytes exact to full reference")
    memory[off:off+length]=pay
    need(memory[:rows*R]==source,"actual replay complete active table "+mode+"/"+name)
    if model(i,mode,"legacy","candidate")[3:]!=model(i,mode,"desired","candidate")[3:]:
     changed_targets.add(f"{mode}-{name}-candidate.upload")
  modes[mode]={"bytes":total,"referenceBytes":ref_total,"calls":calls_total}
 need(len(result)==204 and len(changed_targets)==18,"exact changed-scope classification")
 out={"verified":True,"phase":phase,"exit":exit_code,"targets":18,"unresolved":18 if old else 0,"healthy":33,"rawCount":204,"rgbaCount":102,"uploadPayloadCount":102,"adapters":adapters,"modes":modes,"raw":result,"qualification":"Actual native software Vulkan logical queue write bytes and complete RGBA, not physical VRAM/throughput/timing or comparative engine claims."}
 if prior:
  need(not old and prior["verified"]and prior["phase"]=="legacy"and prior["unresolved"]==18 and set(prior["raw"])==set(result),"exact admitted prior")
  changed={k for k in result if result[k]!=prior["raw"][k]}
  need(changed==changed_targets and len(changed)==18,"only 18 candidate upload payloads changed")
  out["oldNew"]={"changedPayloads":18,"retainedCompleteBuffers":186,"allRGBAExact":102,"allReferencePayloadsExact":51}
 return out
def synthetic_read(name,phase):
 m,rest=name.split("-",1);prefix,kind=rest.rsplit(".",1)
 role=prefix.rsplit("-",1)[1];p=prefix.rsplit("-",1)[0]
 i=next(i for i,x in enumerate(PHASES)if x[0]==p)
 if kind=="rgba":return image(i)
 rows,cap,ext,calls,off,length=model(i,m,phase,role)
 # Synthetic payload independent from renderer, sufficient for parser checks;
 # actual native cold reference supplies every real remaining packed word.
 out=bytearray(full_bytes(m,rows))
 for j,ordinal in enumerate(ids(i)):
  struct.pack_into("<4f",out,j*R,*[v/255 for v in tint(ordinal,i)])
  struct.pack_into("<f",out,j*R+36,.25+ordinal/8192)
  struct.pack_into("<f"if m=="tier1"else"<I",out,j*R+96,513)
 return bytes(out[off:off+length])
def synthetic_log(phase):
 rows=[]
 for x in expected_markers(phase):
  if isinstance(x,tuple):
   _,m,r,t,n=x;rows.append(f'{P}ADAPTER mode={m} role={r} tier={t} samples={n} AdapterInfo {{ name: "llvmpipe SYNTHETIC", device_type: Cpu, backend: Vulkan }}')
  else:rows.append(x)
 if phase=="legacy":rows+=["thread 'synthetic' panicked at x:","assertion `left == right` failed: R79 redundant full-tier material upload capability"," left: 18"," right: 0","test result: FAILED. 0 passed; 1 failed;"]
 else:rows.append("test result: ok. 1 passed; 0 failed;")
 return "\n".join(rows)+"\n"
def pure():
 names=inventory();read_old=lambda q:synthetic_read(q,"legacy");read_new=lambda q:synthetic_read(q,"desired")
 a=synthetic_log("legacy");b=synthetic_log("desired")
 prior=verify(a,read_old,names,"legacy",101)
 n=verify(b,read_new,names,"desired",0,prior)
 need(n["oldNew"]["changedPayloads"]==18,"pure transition")
 rejected=0
 def reject(f):
  nonlocal rejected
  try:f()
  except AssertionError:rejected+=1
  else:raise AssertionError("synthetic mutation accepted")
 reject(lambda:verify(a,read_old,names,"legacy",0))
 reject(lambda:verify(b,read_new,names,"desired",101,prior))
 reject(lambda:verify(b,read_new,names|{"extra"},"desired",0,prior))
 for altered in (b.replace("device_type: Cpu","device_type: DiscreteGpu",1),b.replace("offset=122880","offset=122876",1),b.replace("calls=0","calls=1",1),b.replace("consumed_once=true","consumed_once=false",1)):
  reject(lambda:verify(altered,read_new,names,"desired",0,prior))
 for target in ("full1-one-row-edit-candidate.upload","full4-regrow-candidate.upload","tier1-cold-reference.upload","full1-warm-candidate.rgba"):
  def corrupt(q):
   data=read_new(q)
   return bytes([data[0]^1])+data[1:]if q==target else data
  reject(lambda:verify(b,corrupt,names,"desired",0,prior))
 need(rejected==11,"pure strict negatives")
 return {"pure":True,"notRuntimeEvidence":True,"targets":18,"healthy":33,"rawCount":204,"afterChangedPayloads":18,"retained":186,"negativeRejections":rejected}
def main():
 p=argparse.ArgumentParser();p.add_argument("--pure",action="store_true");p.add_argument("--phase",choices=("legacy","desired"));p.add_argument("--log");p.add_argument("--raw");p.add_argument("--exit",type=int);p.add_argument("--prior");p.add_argument("--out");a=p.parse_args()
 if a.pure:out=pure()
 else:
  need(all(v is not None for v in (a.phase,a.log,a.raw,a.exit,a.out)),"actual arguments")
  folder=Path(a.raw)
  need(folder.is_dir()and not folder.is_symlink()and all(q.is_file()and not q.is_symlink()for q in folder.iterdir()),"safe exact raw files")
  log=Path(a.log).read_bytes();out=verify(log.decode(),lambda q:(folder/q).read_bytes(),{q.name for q in folder.iterdir()},a.phase,a.exit,json.loads(Path(a.prior).read_text())if a.prior else None)
  out["actualLogSHA256"]=H(log)
  Path(a.out).write_text(json.dumps(out,indent=2,sort_keys=True)+"\n")
 print(json.dumps({k:v for k,v in out.items()if k not in ("raw","adapters")},sort_keys=True))
if __name__=="__main__":main()
