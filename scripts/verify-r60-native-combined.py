#!/usr/bin/env python3
"""R60 combined native log inventory and immutable R1-R59 retention.
The separate exact source-owner target map is frozen before execution.
All new markers counted; null expected SHA requires an independent owner guard.
"""
import argparse,hashlib,json,pathlib,re
P=pathlib.Path
H=lambda b:hashlib.sha256(b).hexdigest()
D=lambda rows:H('\n'.join(sorted(rows)).encode())
J=lambda data:H(json.dumps(data,separators=(',',':'),sort_keys=True).encode())
MARKER=r'R(?:[1-5]\d|60|[1-9])[_ /][^\n]+'
SUMMARY=r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
BASE={
 'debug-full':{'counts':[1321,0,13,0,0],'groups':237,'named':236,'markers':5608,'marker_sha':'02df739ba036f974e4641c9fe4bf7f2db6f8484a7b1cc9defcad065976314851','named_sha':'11041e36b9df8473809ae59b95a6679d077fe3729e9dfabba8bcefa57d75560e'},
 'release-six':{'counts':[765,0,12,0,0],'groups':140,'named':139,'markers':5310,'marker_sha':'ede5e95abf8d376e84300c492ea77606ef8738a4d4fff67979262323eec140da','named_sha':'db1d17ff5f1938f85bf908bda66dd7d9982ae9b08c6f029ff4f1834095b074f5'},
}
# Geometry predictions from frozen tests and actual V2 baseline raw words/images.
NORMALS=[
 {'package':'tria-geometry','target':'tests/r60_base_normals_legacy.rs','name':'normal-geometry-legacy','passed':3,'markers':7,'sha':'75bec6094b0b3e11d3f1251c7e2da5a5a69573d2e4301ef392bce2b305d33fc5','release':True},
 {'package':'tria-geometry','target':'tests/r60_base_normals.rs','name':'normal-geometry-desired','passed':5,'markers':16,'sha':'e1df2cd5ce7a52fecba1385b4138f88337cdfa28985d66b8af3c537907ef4327','release':True},
 {'package':'tria-render','target':'tests/r60_base_normals_legacy.rs','name':'normal-render-legacy','passed':1,'markers':2,'sha':'532d500f99af23b17840f85fc180f4551ba4a998bb9bf30e3f6a23ea41e2337a','release':True},
 {'package':'tria-render','target':'tests/r60_base_normals.rs','name':'normal-render-desired','passed':1,'markers':2,'sha':'079b182c537254153e02b48da3c4f65fc5086a238a11b4c48100bdd1e9233913','release':True},
]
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
assert config['scope']=='R60 exact new native targets and existing R60 unit count deltas; predictions checked against actual'
all_new=NORMALS+config['new_targets'];all_existing=config['existing_targets']
new_targets={(t['package'],t['target']):t for t in all_new if not release or t['release']}
existing_targets={(t['package'],t['target']):t for t in all_existing if not release or t['release']}
assert len(new_targets)==sum(not release or t['release'] for t in all_new) and len(existing_targets)==sum(not release or t['release'] for t in all_existing) and not (set(new_targets)&set(existing_targets))
for row in [*new_targets.values(),*existing_targets.values()]:
 assert isinstance(row['passed'],int) and row['passed']>0 and isinstance(row['markers'],int) and row['markers']>=0
 assert (isinstance(row['sha'],str) and re.fullmatch('[0-9a-f]{64}',row['sha'])) or (row['sha'] is None and row.get('independent_guard'))
count_delta=sum(t['passed'] for t in [*new_targets.values(),*existing_targets.values()]);groups_delta=len(new_targets);marker_delta=sum(t['markers'] for t in [*new_targets.values(),*existing_targets.values()])
counts_expected=base['counts'].copy();counts_expected[0]+=count_delta
results=re.findall(SUMMARY,s);counts=[sum(int(row[i]) for row in results) for i in range(1,6)]
assert len(results)==base['groups']+groups_delta and counts==counts_expected and all(row[0]=='ok' for row in results),(len(results),counts,base['groups']+groups_delta,counts_expected)
markers=re.findall(MARKER,s);old=[m for m in markers if not m.startswith('R60')];new=[m for m in markers if m.startswith('R60')]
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
 result,all_m=found[k];m=[x for x in all_m if x.startswith('R60')];prior=[x for x in all_m if not x.startswith('R60')]
 assert len(m)==t['markers'] and (t['sha'] is None or D(m)==t['sha']),(k,len(m),D(m))
 seen_new.extend(m)
 if k in new_targets:
  assert result==[[t['passed'],0,0,0,0]] and not prior,(k,result,prior)
 else:
  assert len(result)==1 and result[0][0]>=t['passed']
  result[0][0]-=t['passed'];found[k]=(result,prior)
 target=args.extract/f"{prefix}-{t['name']}.log"
 target.write_bytes(blocks[k]);target_receipts[t['name']]={'passed_delta':t['passed'],'markers':len(m),'marker_sha_no_lf':D(m),'raw_bytes':len(blocks[k]),'raw_sha256':H(blocks[k]),'independent_guard_required':t.get('independent_guard')}
assert sorted(seen_new)==sorted(new)
canonical=[[k[0],k[1],v[0],v[1]] for k,v in sorted(found.items()) if k not in new_targets]
assert len(canonical)==base['named'] and J(canonical)==base['named_sha'],(len(canonical),J(canonical))
# Extract retained R59 raw-point and corner blocks for separate guarded evidence.
for key,name in [(('tria-render','tests/r59_raw_point_picking_legacy.rs'),'r59-raw-point'),(('tria-geometry','tests/r59_expanded_indices.rs'),'r59-geometry-desired')]:
 assert key in blocks
 (args.extract/f'{prefix}-{name}.log').write_bytes(blocks[key])
receipt={'profile':args.profile,'actual_raw_sha256':H(raw),'actual_raw_bytes':len(raw),'actual_exit':0,'native_counts':counts,'summary_count':len(results),'named_count':len(found),'prior_markers':len(old),'prior_marker_sha_no_lf':D(old),'prior_named_canonical_sha256':J(canonical),'new_markers':len(new),'new_marker_sha_no_lf':D(new),'targets':target_receipts,'frozen_target_map_sha256':H(args.target_map.read_bytes())}
if not release:
 assert args.cpu_raw_root is not None
 for name,count,sha in [('r56-cpu-raw',61,'eaa43f655a4fc85942775def67c9c26c5d7df414f606c089dac31957f0396348'),('r57-cpu-raw',87,'0a00622918663e84ef641f7c261fb404a76ca958c7f579cfaf44c3e199d55d3f')]:
  files=sorted((args.cpu_raw_root/name).glob('*.rgba'));assert len(files)==count and all(p.is_file() and not p.is_symlink() for p in files)
  data={p.name:p.read_bytes() for p in files};assert all(len(b) in (50052,66564) and b[3::4]==bytes([255])*(len(b)//4) for b in data.values())
  digests={n:H(b) for n,b in data.items()};assert J(digests)==sha,(name,J(digests));receipt[name]={'actual_exact_prior_count':count,'digest_map_sha256':J(digests),'opaque':True}
print(json.dumps(receipt,sort_keys=True,indent=2))
