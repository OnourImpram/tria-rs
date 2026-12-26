#!/usr/bin/env python3
"""R61 combined native log inventory and immutable R1-R60 retention.
The separate exact source-owner target map is frozen before execution.
All new markers counted; null expected SHA requires an independent owner guard.
"""
import argparse,hashlib,json,pathlib,re
P=pathlib.Path
H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H('\n'.join(sorted(rows)).encode())
J=lambda data:H(json.dumps(data,separators=(',',':'),sort_keys=True).encode())
MARKER=r'R(?:[1-5]\d|60|61|[1-9])[_ /][^\n]+'
SUMMARY=r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
BASE={
 'debug-full':{'counts':[1364,0,13,0,0],'groups':246,'named':245,'markers':5758,'marker_sha':'1540b79fa9c0a00a4ee80f5a092b770cb9fee5e9b717a271a9aca5eb9c94dd2a','named_sha':'dd3117b6226971fa3be20425ac24109e7d5e235c370e398b162cc33d75d59b32'},
 'release-six':{'counts':[783,0,12,0,0],'groups':146,'named':145,'markers':5390,'marker_sha':'fbfc1619829a7f97c5da60c7ef707262d3d9a10f657edefb46a95e00605da859','named_sha':'89846190c4edff0242c8cc757ee188783bbb44ad72c7bb577ac295dbaf7b1555'},
}
ap=argparse.ArgumentParser()
ap.add_argument('log',type=P)
ap.add_argument('exit_file',type=P)
ap.add_argument('--profile',choices=list(BASE),required=True)
ap.add_argument('--target-map',type=P,required=True)
ap.add_argument('--extract',type=P,required=True)
ap.add_argument('--cpu-raw-root',type=P)
args=ap.parse_args()
assert args.exit_file.read_text().strip()=='0','nonzero actual native exit'
raw=args.log.read_bytes();s=raw.decode();release=args.profile=='release-six';prefix='release' if release else 'debug';base=BASE[args.profile]
config=json.loads(args.target_map.read_text())
assert config['scope']=='R61 exact new native targets and existing unit count deltas; predictions checked against actual'
all_new=config['new_targets'];all_existing=config['existing_targets']
new_targets={(t['package'],t['target']):t for t in all_new if not release or t['release']}
existing_targets={(t['package'],t['target']):t for t in all_existing if not release or t['release']}
assert len(new_targets)==sum(not release or t['release'] for t in all_new) and len(existing_targets)==sum(not release or t['release'] for t in all_existing) and not (set(new_targets)&set(existing_targets))
for row in [*new_targets.values(),*existing_targets.values()]:
 assert isinstance(row['passed'],int) and row['passed']>0 and isinstance(row['markers'],int) and row['markers']>=0
 assert (isinstance(row['sha'],str) and re.fullmatch('[0-9a-f]{64}',row['sha'])) or (row['sha'] is None and row.get('independent_guard'))
count_delta=sum(t['passed'] for t in [*new_targets.values(),*existing_targets.values()]);groups_delta=len(new_targets);marker_delta=sum(t['markers'] for t in [*new_targets.values(),*existing_targets.values()])
counts_expected=base['counts'].copy();counts_expected[0]+=count_delta
assert (count_delta,groups_delta,marker_delta)==((10,5,83) if release else (20,7,123)),(count_delta,groups_delta,marker_delta)
results=re.findall(SUMMARY,s);counts=[sum(int(row[i]) for row in results) for i in range(1,6)]
assert len(results)==base['groups']+groups_delta and counts==counts_expected and all(row[0]=='ok' for row in results),(len(results),counts,base['groups']+groups_delta,counts_expected)
markers=re.findall(MARKER,s);old=[m for m in markers if not m.startswith('R61')];new=[m for m in markers if m.startswith('R61')]
assert len(old)==base['markers'] and D(old)==base['marker_sha'],(len(old),D(old))
assert len(new)==marker_delta,(len(new),marker_delta,D(new))
# Exact target block boundaries and original bytes, matching prior R59 guard.
found={};blocks={};current=None;lines=[]
def emit():
 if current is None:return
 assert current not in found,current
 body=''.join(lines);res=re.findall(SUMMARY,body);assert res and all(row[0]=='ok' for row in res),current
 found[current]=[[int(v) for v in row[1:]] for row in res],sorted(re.findall(MARKER,body))
 blocks[current]=body.encode()
for line in s.splitlines(keepends=True):
 if re.match(r'\s*Running (unittests|tests/)',line):
  emit();m=re.search(r'Running (.+?) \(.*?/build/(tria(?:-[^/]+)?)/[^/]+/out/',line);assert m,line
  current=m.group(2),m.group(1);lines=[line]
 elif re.match(r'\s*Doc-tests ',line):
  emit();current=line.split()[-1].replace('_','-'),'doc-tests';lines=[line]
 elif current is not None:lines.append(line)
emit()
assert len(found)==base['named']+groups_delta,(len(found),base['named']+groups_delta)
assert (set(new_targets)|set(existing_targets))<=set(found)
args.extract.mkdir(parents=True,exist_ok=True);target_receipts={};seen_new=[]
for k,t in sorted({**new_targets,**existing_targets}.items()):
 result,all_m=found[k];m=[x for x in all_m if x.startswith('R61')];prior=[x for x in all_m if not x.startswith('R61')]
 assert len(m)==t['markers'] and (t['sha'] is None or D(m)==t['sha']),(k,len(m),D(m))
 seen_new.extend(m)
 if k in new_targets:
  assert result==[[t['passed'],0,0,0,0]] and not prior,(k,result,prior)
 else:
  assert len(result)==1 and result[0][0]>=t['passed']
  if t.get('exact_new_test'):
   assert len(re.findall(r'^test '+re.escape(t['exact_new_test'])+r' \.\.\. ok$',blocks[k].decode(),re.M))==1,(k,t['exact_new_test'])
  result[0][0]-=t['passed'];found[k]=(result,prior)
 target=args.extract/f"{prefix}-{t['name']}.log"
 target.write_bytes(blocks[k]);target_receipts[t['name']]={'passed_delta':t['passed'],'markers':len(m),'marker_sha_no_lf':D(m),'raw_bytes':len(blocks[k]),'raw_sha256':H(blocks[k]),'independent_guard_required':t.get('independent_guard')}
assert sorted(seen_new)==sorted(new)
canonical=[[k[0],k[1],v[0],v[1]] for k,v in sorted(found.items()) if k not in new_targets]
assert len(canonical)==base['named'] and J(canonical)==base['named_sha'],(len(canonical),J(canonical))
# Restore exactly the one deliberate old R58 marker for independent old canonical verification.
change=config['historical_single_replacement']
if not release:
 k=(change['package'],change['target']);assert k in found
 result,rows=found[k]
 assert result==[[8,0,0,0,0]] and len(rows)==change['marker_count'] and D(rows)==change['expected_sha']
 text=blocks[k].decode()
 assert text.count(change['old_test'])==0 and len(re.findall(r'^test '+re.escape(change['new_test'])+r' \.\.\.',text,re.M))==1
 assert old.count(change['old_marker'])==0 and old.count(change['new_marker'])==1
 old_recovered=[change['old_marker'] if row==change['new_marker'] else row for row in old]
 assert D(old_recovered)=='26c97cd7c481a1de3234a303cee179a96a0cc086bd989cc440b6a97feb17006e'
 restored_rows=[change['old_marker'] if row==change['new_marker'] else row for row in rows]
 assert D(restored_rows)==change['original_sha']
 original_canonical=[[key[0],key[1],value[0],sorted(restored_rows) if key==k else value[1]] for key,value in sorted(found.items()) if key not in new_targets]
 assert J(original_canonical)=='d4b014d518015386fa7aab4eb0727196999f4541a3cdf44c104033144bdabb0a'
# Exact retained prior target extraction for all previous guard scopes.
retained=[
 (('tria-render','tests/r59_raw_point_picking_legacy.rs'),'r59-raw-point',True),
 (('tria-geometry','tests/r59_expanded_indices.rs'),'r59-geometry-desired',True),
 (('tria-geometry','tests/r60_base_normals.rs'),'normal-geometry-desired',True),
 (('tria-render','tests/r60_base_normals.rs'),'normal-render-desired',True),
 (('tria-render','tests/r60_raw_world_radius_legacy.rs'),'raw-ray-legacy',True),
 (('tria-render','tests/r60_raw_world_radius_desired.rs'),'raw-ray-desired',True),
 (('tria-assets','tests/r60_khr_meshopt_rc.rs'),'khr-meshopt-rc',False),
 (('tria-assets','tests/r60_khr_meshopt_rc_admission.rs'),'khr-meshopt-admission',False),
 (('tria','tests/r60_khr_meshopt_rc.rs'),'khr-meshopt-facade',False),
]
for key,name,in_release in retained:
 if release and not in_release:continue
 assert key in blocks,key
 (args.extract/f'{prefix}-{name}.log').write_bytes(blocks[key])
receipt={'profile':args.profile,'actual_raw_sha256':H(raw),'actual_raw_bytes':len(raw),'actual_exit':0,'native_counts':counts,'summary_count':len(results),'named_count':len(found),'prior_markers':len(old),'prior_marker_sha_no_lf':D(old),'prior_named_canonical_sha256':J(canonical),'new_markers':len(new),'new_marker_sha_no_lf':D(new),'targets':target_receipts,'frozen_target_map_sha256':H(args.target_map.read_bytes())}
if not release:
 assert args.cpu_raw_root is not None
 for name,count,sha in [('r56-cpu-raw',61,'eaa43f655a4fc85942775def67c9c26c5d7df414f606c089dac31957f0396348'),('r57-cpu-raw',87,'0a00622918663e84ef641f7c261fb404a76ca958c7f579cfaf44c3e199d55d3f')]:
  files=sorted((args.cpu_raw_root/name).glob('*.rgba'));assert len(files)==count and all(p.is_file() and not p.is_symlink() for p in files)
  data={p.name:p.read_bytes() for p in files};assert all(len(b) in (50052,66564) and b[3::4]==bytes([255])*(len(b)//4) for b in data.values())
  digests={n:H(b) for n,b in data.items()};assert J(digests)==sha,(name,J(digests));receipt[name]={'actual_exact_prior_count':count,'digest_map_sha256':J(digests),'opaque':True}
print(json.dumps(receipt,sort_keys=True,indent=2))
