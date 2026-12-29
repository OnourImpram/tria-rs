#!/usr/bin/env python3
"""R89 V3 reuse only: literal previous successful Studio observation and strict checks; no engine execution."""
from pathlib import Path
from hashlib import sha256,sha1
import argparse,json,os,re,subprocess,sys
H=lambda b:sha256(b).hexdigest()
P=lambda b:{'bytes':len(b),'sha256':H(b)}
D='scripts/r89-studio-local-scale-corrected-host'
IP=D+'/prior-studio-v2-independent.json'
FP='scripts/r89-fresh-host/prior-r89-fresh-v2-failure.json'
INDEPENDENT={'bytes':195438,'sha256':'58fad8ed66fce7acee962da1bc2bd329b1b34f527fb22c168ec4281eaa954f28'}
FAILURE={'bytes':11838,'sha256':'8169d34075ae47e55c076ebfeed9bf757642698bf2eb458c9a26a97351b53689'}
OLD='49dd109ed020a4f999cb62294c0ad0b0a83bc12f'; OT='cd6f31cbaf5b5784e9a6e451a1fb6db33c7b8de4'
MID='d60b65b47bbbe375428fbf4fb1bb555793285b6c'; MT='8be8c8f30de706397113b7b48e51dd4a33bb1dbf'
NOW='1cfb06fede2560e01318de2a7a3b3037e6d89ab9'; NT='50e5ba0f9e5bd730c4901b4101b9b379332f3b8e'
FMT='9daa6348d09721a5ddeb38f68c4fcae11f565c62'; FT='5c453b746fa07a1f0628af83652980dfc6c01550'
SRC='5f7723a00e7c71d86701c190b971a0290e2096ab48fb2ea99d6a930999bbf75f'
PRIOR_HOST={'commit':OLD,'tree':OT,'buildCommit':OLD,'buildTree':OT,'runId':52412225115,'attempt':1,'job':'fresh-web'}
PRIOR_ORIGIN={'run':52412225115,'job':162126848402,'artifact':18099156894,'original':{'bytes':8024434,'sha256':'f309e3b716b8a1e944c3801d01c01e8274706fc11907bcb7cda7604bd5b2f769'},'independentReceipt':INDEPENDENT,'wholeConclusion':'failure','actualStudioHardJoin':'success'}
PREFIX='dist/r89-combined-fresh-web/'
FIX='crates/tria-wasm/src/geometry/r89_pcd_export_controls.rs'
STUDIO_STRICT={'studio-check-commands.txt'}|{f'studio-{n}.{e}'for n in ('fmt','clippy','wasm-clippy')for e in ('exit','log')}|{f'studio-{n}-tee.exit'for n in ('fmt','clippy','wasm-clippy')}
COMMANDS=['cargo fmt --manifest-path apps/studio/Cargo.toml --all -- --check','cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --all-targets -- -D warnings','cargo clippy --manifest-path apps/studio/Cargo.toml --locked --workspace --all-features --lib --target wasm32-unknown-unknown -- -D warnings']
GEN={'packages/tria-web/wasm/'+n for n in ('BUILD_BINDING.json','SOURCES.sha256','tria_wasm.d.ts','tria_wasm.js','tria_wasm_bg.wasm','tria_wasm_bg.wasm.d.ts','tria_wasm_gpu.d.ts','tria_wasm_gpu.js','tria_wasm_gpu_bg.wasm','tria_wasm_gpu_bg.wasm.d.ts')}
ENV={**os.environ,'GIT_NO_LAZY_FETCH':'1'}
def need(v,m):
 if not v:raise AssertionError(m)
def git(r,*a):return subprocess.check_output(['git','-C',str(r),*a],env=ENV)
def strict(raw):
 def pairs(items):
  d={}
  for k,v in items:need(k not in d,'duplicate JSON '+k);d[k]=v
  return d
 return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda v:(_ for _ in()).throw(ValueError(v)))
def read(p):
 need(p.is_file() and not p.is_symlink() and p.resolve()==p,'safe literal regular file '+str(p));return p.read_bytes()
def identity(r,c,t,parent):
 b=git(r,'cat-file','commit',c);ls=b.split(b'\n\n',1)[0].splitlines()
 need(ls[0]==b'tree '+t.encode() and [x.decode()[7:]for x in ls if x.startswith(b'parent ')]==[parent] and sha1(b'commit '+str(len(b)).encode()+b'\0'+b).hexdigest()==c,'exact recorded commit, tree and sole parent '+c)
def membermap(d,expected):
 need(d.is_dir() and d.resolve()==d and not d.is_symlink(),'exact artifact extracted directory')
 files={}
 for p in d.rglob('*'):
  need(not p.is_symlink() and p.resolve()==p,'no symlink in previous extracted evidence')
  if p.is_dir():continue
  n=p.relative_to(d).as_posix();need(n not in files and re.fullmatch('[A-Za-z0-9_./-]+',n)and n in expected,'exact regular artifact member '+n)
  files[n]=P(read(p))
 need(files==expected,'all exact immutable extracted artifact members')
 return files
def full(r,prior,previous_partial,e,pre):
 i=read(r/IP);f=read(r/FP);need(P(i)==INDEPENDENT and P(f)==FAILURE and i==git(r,'show','HEAD:'+IP) and f==git(r,'show','HEAD:'+FP),'exact two independently admitted prior receipts')
 ind=strict(i);failed=strict(f)
 need(ind['schema']=='tria-r89-independent-corrected-studio-actual-v2' and ind['status']=='ACTUAL_CURRENT_SCOPED_AND_TERMINAL_JOIN_PASS' and ind['provider']['terminal']['scopedStudioHardJoin']=='success' and ind['provider']['terminal']['providerReportedWholeConclusion']=='failure','genuine prior scoped success, entire shared failed')
 need({k:ind['provider'][k]for k in ('run','job','artifact','original')}=={k:PRIOR_ORIGIN[k]for k in ('run','job','artifact','original')} and ind['provider']['terminal']['log']==failed['providerLog'] and ind['source']['host']==PRIOR_HOST and ind['source']['normalized']=={'commit':MID,'tree':MT},'exact prior identity and actual terminal log')
 need(failed['schema']=='tria-r89-fresh-web-v2-failure-independent-v1' and failed['checkout']==OLD and failed['normalized']==MID and failed['normalizedTree']==MT and failed['providerConclusion']=='failure' and failed['noCurrentWebProducerExecuted'] is True and failed['gpuStrictActualSuccess'] is True and failed['studioStrictAllThreeActualSuccess'] is True and failed['studioSeparateHardJoinSuccess'] is True and failed['studioOriginalArtifact']==18099156894 and failed['studioActualCount']==500,'previous actual V2 Studio and strict success, no prior new Web')
 h,t=git(r,'rev-parse','HEAD','HEAD^{tree}').decode().splitlines();run=int(os.environ['GITHUB_RUN_ID']);attempt=int(os.environ['GITHUB_RUN_ATTEMPT']);job=os.environ['GITHUB_JOB']
 need(h==os.environ['GITHUB_SHA'] and run>52412225115 and attempt>0 and job=='fresh-web','current distinct actual V3 host')
 identity(r,h,t,NOW);identity(r,NOW,NT,MID);identity(r,MID,MT,FMT);identity(r,OLD,OT,MID)
 need(git(r,'rev-parse',FMT+'^{tree}').decode().strip()==FT and git(r,'diff','--name-status',MID,NOW).decode().splitlines()==['M\t'+FIX],'sole current test-only import removal')
 before=git(r,'show',MID+':'+FIX);after=git(r,'show',NOW+':'+FIX)
 need(P(before)=={'bytes':3314,'sha256':'afe3eaad9d35df8020968ca6e1d1c3570117b0660081aa41696db7bfe384f157'} and P(after)=={'bytes':3300,'sha256':'0dbb74b2c9c98ba9559dda2960ad5a09a88ce244c11df3c51efc6bd19a5c4665'} and before.count(b'use super::*;\n')==1 and before.replace(b'use super::*;\n',b'',1)==after,'exact14B removal')
 changed=set(git(r,'diff','--name-only','HEAD').decode().splitlines())
 need(not changed if pre else changed<=GEN,'only the current fresh Web output paths may differ after observation reuse')
 need(ind['source']['allSourceLiteral'] is True and ind['source']['sourceInputCount']==279 and ind['source']['sourceInputSha']==SRC,'independently admitted complete Studio source closure')
 members=membermap(prior,ind['allCurrentMembers']);need(len(members)==ind['currentCrc']==500 and ind['currentManifest']==499,'prior exact500/499')
 lines=read(prior/'SHA256SUMS').decode().splitlines();m={}
 for line in lines:
  x=re.fullmatch(r'([a-f0-9]{64})  \./([A-Za-z0-9_./-]+)',line);need(x is not None and x[2] not in m,'exact prior unique manifest row');m[x[2]]=x[1]
 need(list(m)==sorted(set(members)-{'SHA256SUMS'}) and len(m)==499 and all(m[n]==members[n]['sha256']for n in m),'prior raw entire499 hash join')
 actual=strict(read(prior/'receipt.json'));need(P(read(prior/'receipt.json'))==ind['originalGuardReceipt'] and actual==ind['guardReceipt'] and actual['allExact'] is True and actual['actualTargetLanes']==2 and actual['native']['files']==38 and actual['browserEvidenceFiles']==432 and actual['noJs']==2,'actual old desired receipt complete')
 need(all(v['completeRows']==74 and v['rawFiles']==216 and v['actualTypedDenials']==32 for v in actual['views']) and all(read(prior/n)==b'0\n'for n in ('native.exit','actual.exit','guard.exit','runner.exit','pages.build.exit')),'actual prior native, browser, guard, build and observer zero')
 raw={n:v for n,v in members.items()if n.startswith(('native/','raw/'))};need(len(raw)==470 and len(ind['retainedRaw'])==216 and len(ind['newRaw'])==254 and raw=={**ind['retainedRaw'],**ind['newRaw']} and ind['all216OldLiteral'] is True and ind['additional254BrowserRaw'] is True,'prior observed new254 and retained216 each literal')
 record=strict(read(prior/'studio-pages.build.json'));presh=strict(read(prior/'source-preflight.json'));host=strict(read(prior/'expected-host.json'));origin=strict(read(prior/'origin.json'))
 need(host==PRIOR_HOST and presh['host']==PRIOR_HOST and origin['source']=={'commit':OLD,'tree':OT} and origin['compileOrigin']=={'runId':52412225115,'attempt':1,'job':'fresh-web'} and origin['mode']=='fresh_for_observation','previous actual source and genuine fresh provenance only')
 sys.path.insert(0,str(r/'scripts'));from artifact_inputs import input_snapshot,verify_binding
 from package import project,STUDIO,validate_studio
 from build_pages import collect_pages_static
 tracked=set(git(r,'ls-files','-z').decode().rstrip('\0').split('\0'));snap=input_snapshot(r,tracked,'studio');need(snap==record['inputs'] and len(snap['files'])==279 and snap['sha256']==SRC,'actual complete unchanged Studio 279 closure')
 for n,sha in snap['files'].items():
  b=read(r/n);need(H(b)==sha and b==git(r,'show',OLD+':'+n)==git(r,'show',MID+':'+n)==git(r,'show',NOW+':'+n)==git(r,'show','HEAD:'+n),'complete prior/current literal compiler source '+n)
 for n,v in presh['ownerFiles'].items():
  b=read(r/n);need(P(b)==v and b==git(r,'show',OLD+':'+n)==git(r,'show',MID+':'+n)==git(r,'show',NOW+':'+n)==git(r,'show','HEAD:'+n),'all exact prior/current frozen observation fixture and owner source '+n)
 names={n for n,_ in project(r)}
 verify_binding(r,names,'studio',record,{STUDIO:prior/'Tria-Studio.html'})
 embed=validate_studio(prior/'Tria-Studio.html')
 need(P(read(prior/'studio-pages.build.json'))==ind['freshStudioBinding'] and embed==ind['embeddedWasm']['sha256']==actual['studio']['embeddedWasmSha256'],'prior actual compiled Studio artifact/embedded binding, no new compile')
 site={n:P(v)for n,v in collect_pages_static(r,names).items()};site.update({'.nojekyll':P(b''),'studio/index.html':P(read(prior/'Tria-Studio.html'))})
 need(len(site)==37 and site==ind['all37Pages']==strict(read(prior/'pages-files.json'))['files'],'prior actual37 product/static rows remain equal')
 strict_expected=failed['studioStrictFiles'];need(set(strict_expected)==STUDIO_STRICT and len(strict_expected)==10,'exact prior10 successful strict Studio output membership')
 for n,v in strict_expected.items():
  pb=read(previous_partial/PREFIX/n);cb=read(e/n);need(P(pb)==v and pb==cb,'exact prior bytes copied as prior evidence, no current strict rerun '+n)
  if n.endswith('.exit'):need(pb==b'0\n','prior actual strict zero '+n)
 need(read(e/'studio-check-commands.txt').decode().splitlines()==COMMANDS and read(e/'studio-fmt.log')==b'','prior exact actual three strict commands')
 need(failed['studioStrictAllThreeActualSuccess'] is True,'actual recorded strict outputs success')
 return {'schema':'tria-r89-studio-reused-v2-v1','priorOrigin':PRIOR_ORIGIN,'priorWebPartial':{'run':52412225115,'job':162126848402,'artifact':18100240023,'original':failed['original'],'independentReceipt':FAILURE},'currentSource':{'host':{'commit':h,'tree':t,'runId':run,'attempt':attempt,'job':job},'normalized':{'commit':NOW,'tree':NT},'priorNormalized':{'commit':MID,'tree':MT}},'sourceInputCount':279,'sourceInputSha256':SRC,'all500MembersExact':True,'manifest499Exact':True,'nativeRaw38':True,'browserRaw432':True,'prior216Literal':True,'new254PreviousActual':True,'strictStudioPrior10Exact':True,'currentStrictStudioCopied':True,'strictStudioMembers':strict_expected,'newStudioBuild':False,'newNativeRun':False,'newBrowserRun':False,'priorFreshStudioObservationReused':True,'all37PriorPagesExact':True,'priorActualGeneratedStudio':actual['studio'],'priorReceipt':ind['originalGuardReceipt']}
def main():
 p=argparse.ArgumentParser();p.add_argument('mode',choices=['pre','hard']);p.add_argument('--root',type=Path,required=True);p.add_argument('--prior',type=Path,required=True);p.add_argument('--partial',type=Path,required=True);p.add_argument('--evidence',type=Path,required=True);a=p.parse_args()
 r,prior,partial,e=(x.resolve()for x in (a.root,a.prior,a.partial,a.evidence));q=full(r,prior,partial,e,a.mode=='pre');o=e/'studio-reused-v2.json';b=(json.dumps(q,sort_keys=True,indent=2)+'\n').encode()
 if a.mode=='pre':
  with o.open('xb')as f:f.write(b)
 else:need(read(o)==b,'unchanged exact prior Studio reuse receipt after one current Web producer')
 print('R89_STUDIO_V2_REUSE_'+a.mode.upper()+'_PASS prior500 manifest499 native38 browser432 retained216 previousNew254 strict10 input279 noNewStudioBuild')
if __name__=='__main__':main()
