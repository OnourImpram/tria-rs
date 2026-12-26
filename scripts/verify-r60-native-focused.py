#!/usr/bin/env python3
"""R60 independent focused-to-full marker binding and exact facade witness shape."""
import argparse,hashlib,json,pathlib,re
P=pathlib.Path
H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H('\n'.join(sorted(rows)).encode())
MARK=r'R60[_ /][^\n]+'
S=r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
ap=argparse.ArgumentParser()
ap.add_argument('--full',type=P,required=True)
ap.add_argument('--focus',type=P,nargs='*',default=[])
ap.add_argument('--counts',type=int,nargs='*',default=[])
ap.add_argument('--filtered',type=int,nargs='*',default=[])
ap.add_argument('--facade',action='store_true')
args=ap.parse_args()
full=args.full.read_text();markers=re.findall(MARK,full)
assert markers
receipt={'full_marker_count':len(markers),'full_marker_sha_no_lf':D(markers),'full_log_sha256':H(args.full.read_bytes())}
if args.focus:
 assert len(args.focus)==len(args.counts)==len(args.filtered)
 got=[];focus=[]
 for p,n,f in zip(args.focus,args.counts,args.filtered):
  raw=p.read_text();assert re.findall(S,raw)==[('ok',str(n),'0','0','0',str(f))],p
  m=re.findall(MARK,raw);got.extend(m);focus.append({'actual_passed':n,'filtered':f,'log_sha256':H(p.read_bytes()),'marker_sha_no_lf':D(m),'markers':len(m)})
 assert sorted(got)==sorted(markers),(len(got),D(got),len(markers),D(markers))
 receipt['focus_exact_multiset']=True;receipt['focused']=focus
if args.facade:
 assert re.findall(S,full)==[('ok','1','0','0','0','0')]
 cov={};glb=[]
 for m in markers:
  if q:=re.fullmatch(r'R60 asset CPU (required sidecar|required embedded GLB|ordinary GLB reimport): coverage=(\d+) color_diff=0 depth_diff=0 pick=exact',m):
   assert q[1] not in cov;cov[q[1]]=int(q[2])
  elif q:=re.fullmatch(r'R60 asset CPU plain GLB: bytes=(\d+) exact positions/indices/COLOR_0/pixels',m):
   glb.append(int(q[1]))
  else:raise AssertionError(m)
 assert len(markers)==4 and set(cov)=={'required sidecar','required embedded GLB','ordinary GLB reimport'} and len(set(cov.values()))==1 and min(cov.values())>500 and len(glb)==1 and glb[0]>0
 receipt['facade_witness']={'coverage':cov,'plain_glb_bytes':glb[0],'three_image_and_pick_comparisons_exact':True}
print(json.dumps(receipt,indent=2,sort_keys=True))
