#!/usr/bin/env python3
"""Strict actual same-host LUT old/new and R69 retained; independently qualify historical anchors."""
import argparse,hashlib,importlib.util,json,re,sys
from pathlib import Path
D=Path(__file__).resolve().parent;sp=importlib.util.spec_from_file_location('lut',D/'verify-lut.py');lut=importlib.util.module_from_spec(sp);sp.loader.exec_module(lut)
p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();E=a.root
sha=lambda b:hashlib.sha256(b).hexdigest();row=lambda b:{'bytes':len(b),'sha256':sha(b)}
def need(ok,msg):
 if not ok:raise AssertionError(msg)
def log(n):return (E/(n+'.log')).read_text()
def exitcode(n):return int((E/(n+'.exit')).read_text())
def marks(s,k):return [l.split(k,1)[1].strip() for l in s.splitlines() if k in l]
def countdiff(a,b):
 need(len(a)==len(b),'equal image extent');return sum(a[i:i+4]!=b[i:i+4]for i in range(0,len(a),4))
def verify_r69(n):
 s=log(n);need(exitcode(n)==0 and re.search(r'^test result: ok\. 1 passed; 0 failed; 0 ignored; 0 measured; 1 filtered out;',s,re.M) and 'NOT RUN' not in s,'actual R69 terminal '+n)
 d=E/(n+'-raw');need(d.is_dir() and not d.is_symlink(),'raw directory');raw={}
 for f in d.iterdir():
  need(f.is_file() and not f.is_symlink() and f.suffix=='.rgba','raw file');b=f.read_bytes();need(len(b)==96*96*4,'full R69 extent');raw[f.name]=b
 need(len(raw)==273,'R69 complete 273');rows=marks(s,'R69_BAKED_ROW ');need(len(rows)==45 and marks(s,'R69_BAKED_DONE ')==['modes=3 rows=45 old=0'],'R69 complete target terminal');adapters=marks(s,'R69_BAKED_ADAPTER ');need(len(adapters)==3 and all('llvmpipe' in x and 'backend: Vulkan' in x and 'device_type: Cpu' in x for x in adapters),'actual R69 adapters')
 modes=['full1','full4','tier1'];targets={m:0 for m in modes};alln=set()
 for line in rows:
  fields=dict(x.split('=',1) for x in line.split());m,c=fields['mode'],fields['case'];need(m in modes and set(fields)=={'mode','case','target','full_target','diff','old','status'} and fields['old']=='0','exact R69 row');name=m+'-'+c+'-';roles={k:raw[name+k+'.rgba']for k in ('ordinary','ordinary-repeat','reference','reference-repeat','requested','requested-repeat')};keys={name+k+'.rgba' for k in roles};need(not alln&keys,'unique R69 cases');alln|=keys
  for k in ('ordinary','reference','requested'):need(roles[k]==roles[k+'-repeat'],'complete warm repeat')
  diff=countdiff(roles['ordinary'],roles['reference']);need(diff==int(fields['diff']) and (diff>100 if fields['target']=='1' else diff==0),'independent R69 reference gap');full=(m!='tier1' and fields['target']=='1');need(fields['full_target']==str(int(full))and roles['requested']==roles['reference' if full else 'ordinary'],'actual requested endpoint');targets[m]+=int(full);f=name+'implicit-mip-control.rgba'
  if f in raw:need(countdiff(roles['reference'],raw[f])>5,'actual mip witness');alln.add(f)
 need(targets=={'full1':11,'full4':11,'tier1':0} and set(raw)==alln and marks(s,'R69_BAKED_MODE_DONE ')==[f'mode={m} targets={targets[m]} old=0 mip_controls=1'for m in modes],'complete R69 semantic and raw inventory');return {'verified':True,'adapters':adapters,'targets':targets,'raw':{n:row(b)for n,b in sorted(raw.items())}}
anchor=json.loads((D/'historical-anchors.json').read_bytes());need(anchor['verifiedOriginals'] and anchor['oldCompileHistorical']['actual_compile_exit']==101 and len(anchor['lutExpectedTargets'])==36,'actual historical old compiler proof')
# The old compiler absence is already actual and immutably pinned. Do not
# recompile the deliberately absent API on this focused paired runtime. Both
# literal same-host raw arms are evaluated by the unmodified guard function.
old=lut.verify(E/'old-lut.log',E/'old-lut-raw','legacy',exitcode('old-lut'));new=lut.verify(E/'new-lut.log',E/'new-lut-raw','desired',exitcode('new-lut'),old)
need(old['profiles']==new['profiles'] and new['old_new']=={'expected_changed':36,'retained':280,'exact_prior_target_reference':True},'same runner strict LUT36/280')
older=verify_r69('old-r69');newer=verify_r69('new-r69');need(older['adapters']==newer['adapters']and older['raw']==newer['raw'],'same-host exact entire retained R69 273');need(all((E/'old-r69-raw'/n).read_bytes()==(E/'new-r69-raw'/n).read_bytes()for n in older['raw']),'literal R69 whole byte equality')
# Exact causal orientation only. Old/new same-run gates above never use a
# numerical tolerance. Historical anchors may fail if this runner produces
# neither previously observed whole map; preserve that fact separately.
oldanchor=anchor['lutOld'];newanchor=anchor['lutFailedCurrent'];targets=set(anchor['lutExpectedTargets']);need(set(oldanchor)==set(newanchor)==set(old['raw'])==set(new['raw']),'exact LUT historical inventory')
corrected_old={n:(oldanchor[n.rsplit('-',1)[0]+'-reference.rgba']if n in targets else v)for n,v in oldanchor.items()};restored_current={n:(newanchor[n.rsplit('-',1)[0]+'-source.rgba']if n in targets else v)for n,v in newanchor.items()}
compare=lambda x,y:sorted(n for n in set(x)|set(y)if x.get(n)!=y.get(n))
need(len(compare(corrected_old,newanchor))==anchor['originalHistoricalDriftCounts']['lutRawDifferenceFromExpectedCorrected']==15,'prior exact observed LUT historical delta');need(len(compare(anchor['r69Prior'],anchor['r69FailedCurrent']))==anchor['originalHistoricalDriftCounts']['r69Raw']==18,'prior exact observed R69 delta')
l0=not compare(old['raw'],oldanchor)and not compare(new['raw'],corrected_old);l1=not compare(new['raw'],newanchor)and not compare(old['raw'],restored_current);r0=older['raw']==anchor['r69Prior'];r1=newer['raw']==anchor['r69FailedCurrent'];status={'lut':{'oldAnchor':l0,'newAnchor':l1,'oldVersusHistoricalOld':compare(old['raw'],oldanchor),'newVersusHistoricalCurrent':compare(new['raw'],newanchor),'newVersusPredictedHistoricalOldCorrected':compare(new['raw'],corrected_old),'oldVersusRestoredHistoricalCurrent':compare(old['raw'],restored_current)},'r69':{'priorAnchor':r0,'currentAnchor':r1,'pairVersusPrior':compare(older['raw'],anchor['r69Prior']),'pairVersusCurrent':compare(newer['raw'],anchor['r69FailedCurrent'])}}
ok=(l0 or l1) and (r0 or r1);q={'verifiedWithinPair':True,'verifiedHistoricalAnchors':ok,'historicalStatus':status,'oldHistoricalCompilerProof':anchor['oldCompileHistorical'],'lutOld':old,'lutNew':new,'r69Old':older,'r69New':newer,'selectedRaw':1178,'historicalOriginalFailuresPreserved':True,'qualification':'literal complete within-pair bytes and historical whole-map anchor orientations; no numerical tolerance, no particular driver mechanism or physical GPU performance claim'};need(not a.out.exists(),'fresh paired receipt');a.out.write_text(json.dumps(q,sort_keys=True,indent=2)+'\n');print(f'R74_PAIR_WITHIN exact LUT36/280 R69=273; historical LUT old={str(l0).lower()} new={str(l1).lower()}, R69 prior={str(r0).lower()} current={str(r1).lower()}');sys.exit(0 if ok else 2)
