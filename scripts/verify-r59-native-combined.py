#!/usr/bin/env python3
"""Strict R59 combined native workspace/scoped-release verifier.
Pure audit of complete actual native raw logs. No product source is modified.
"""
import argparse,hashlib,json,pathlib,re

P=pathlib.Path
H=lambda data:hashlib.sha256(data).hexdigest()
D=lambda rows:H("\n".join(sorted(rows)).encode())
J=lambda data:H(json.dumps(data,separators=(",",":"),sort_keys=True).encode())
MARKER=r'R(?:[1-5]\d|[1-9])[_ /][^\n]+'
SUMMARY=r'test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out'
ap=argparse.ArgumentParser()
ap.add_argument("log",type=P)
ap.add_argument("exit_file",type=P)
ap.add_argument("--profile",required=True,choices=["debug-full","release-six"])
ap.add_argument("--extract",required=True,type=P)
ap.add_argument("--cpu-raw-root",type=P)
args=ap.parse_args()
assert args.exit_file.read_text().strip()=="0","nonzero actual native exit"
raw=args.log.read_bytes();s=raw.decode()
release=args.profile=="release-six"
prefix="release" if release else "debug"
counts_expected=[765,0,12,0,0] if release else [1321,0,13,0,0]
summary_count=140 if release else 237
named_count=139 if release else 236
prior_count=5232 if release else 5507
prior_sha="137f320b61836dc1cd9f4215a439df60bc6201027a413872980e09047aa9e8e5" if release else "4e6b3f6efea3390280c2fbb5c8a5ba48587f437420e2f4089911ffe463ff0b4b"
prior_named_sha="bf5dc603ac18aa3637cdc3170b2d3e69e58663f31dd603cf64472eab5a6260f3" if release else "a4c5c5867d2eaf28e5105baf49f6cb520fb493e522a81e8ae30bebeab19208a7"
results=re.findall(SUMMARY,s)
counts=[sum(int(row[i]) for row in results) for i in range(1,6)]
assert len(results)==summary_count and counts==counts_expected and all(row[0]=="ok" for row in results),(len(results),counts)
markers=re.findall(MARKER,s)
old=[m for m in markers if not m.startswith("R59")]
new=[m for m in markers if m.startswith("R59")]
assert len(old)==prior_count and D(old)==prior_sha,(len(old),D(old))
assert len(new)==(78 if release else 101),(len(new),D(new))
corners=[m for m in new if m.startswith("R59_") and not m.startswith("R59_POINT_")]
asset=[m for m in new if m.startswith("R59 ")]
points=[m for m in new if m.startswith("R59_POINT_")]
assert len(corners)==24 and D(corners)=="8187aa102ba24a30d1f9a35368366394bcb3c6743fd982ec6d4442c7ca21fcc9",(len(corners),D(corners))
if release:assert not asset
else:assert len(asset)==23 and D(asset)=="37d7c1a080124ade0165699d0362f0742cfbcd9b05b9e77891eaecdba173f111",(len(asset),D(asset))
assert len(points)==54
for stem,n in (("TARGET",17),("BASELINE",9),("LEGACY",1),("QUERY",17),("ADDITIVE",9),("SCOPE",1)):
 assert sum(m.startswith("R59_POINT_"+stem+" ") for m in points)==n,stem
point_baseline=[m for m in points if m.startswith(("R59_POINT_TARGET ","R59_POINT_BASELINE ","R59_POINT_LEGACY "))]
assert len(point_baseline)==27 and H(("\n".join(sorted(point_baseline))+"\n").encode())=="6b403793f0daef5cead747883a9f672189653b9ab936cd16d637f854ee08d4b4"
# Save exact raw target blocks from the real full log (same newlines and summaries).
found={};blocks={};current=None;lines=[]
def emit():
 if current is None:return
 assert current not in found,current
 body="".join(lines);res=re.findall(SUMMARY,body);assert res and all(row[0]=="ok" for row in res),current
 found[current]=[[int(v) for v in row[1:]] for row in res],sorted(re.findall(MARKER,body))
 blocks[current]=body.encode()
for line in s.splitlines(keepends=True):
 if re.match(r"\s*Running (unittests|tests/)",line):
  emit();m=re.search(r"Running (.+?) \(.*?/build/(tria(?:-[^/]+)?)/[^/]+/out/",line);assert m,line
  current=m.group(2),m.group(1);lines=[line]
 elif re.match(r"\s*Doc-tests ",line):
  emit();current=line.split()[-1].replace("_","-"),"doc-tests";lines=[line]
 elif current is not None:lines.append(line)
emit()
assert len(found)==named_count,(len(found),named_count)
added={
("tria-geometry","tests/r59_expanded_indices.rs"):("geometry-desired",4,11,"f50b6ff404ed4ffad15f1f921bcc15e0b86103e139212da00d0e9319ea6bccb6"),
("tria-geometry","tests/r59_expanded_indices_legacy.rs"):("geometry-legacy",2,5,"08842b3c3b1492d11306717d979150e1dfd5c5cb001085ee96202150ad5b1e86"),
("tria-render","tests/r59_expanded_indices.rs"):("render-desired",2,4,"83df2dc08ff55af47ff4389ec98e47bbf545f4b682b88bc7bc40e6ed4a91c806"),
("tria-render","tests/r59_expanded_indices_legacy.rs"):("render-legacy",2,4,"802d40e7bdfee7ebbdd8de779257314813af05bd696e8f43493ebfa3c1d7bbcd"),
("tria-render","tests/r59_raw_point_picking_legacy.rs"):("raw-point",4,54,None)}
if not release:added[("tria","tests/r59_instanced_node_weights.rs")]=("instanced-node-weights",9,23,"37d7c1a080124ade0165699d0362f0742cfbcd9b05b9e77891eaecdba173f111")
assert set(added).issubset(found)
args.extract.mkdir(parents=True,exist_ok=True)
target_receipts={}
for k,(name,n,rows,sha) in sorted(added.items()):
 result,m=found[k]
 assert result==[[n,0,0,0,0]] and len(m)==rows and (sha is None or D(m)==sha),k
 target=args.extract/f"{prefix}-{name}.log"
 target.write_bytes(blocks[k])
 target_receipts[name]={"passed":n,"markers":rows,"marker_sha_no_lf":D(m),"raw_bytes":len(blocks[k]),"raw_sha256":H(blocks[k])}
# Only one existing named summary changes: one pure pre-allocation unit.
geometry_unit=("tria-geometry","unittests src/lib.rs")
assert found[geometry_unit][0]==[[56,0,0,0,0]]
assert re.search(r'test [^\r\n]*expanded_index_count_preflights_budget_and_u32_capacity \.\.\. ok',blocks[geometry_unit].decode())
found[geometry_unit][0][0][0]-=1
canonical=[[k[0],k[1],v[0],v[1]] for k,v in sorted(found.items()) if k not in added]
assert len(canonical)==(134 if release else 230)
assert J(canonical)==prior_named_sha,(len(canonical),J(canonical))
receipt={"profile":args.profile,"actual_raw_sha256":H(raw),"actual_raw_bytes":len(raw),"actual_exit":0,"native_counts":counts,"summary_count":len(results),"named_count":len(found),"prior_markers":len(old),"prior_marker_sha_no_lf":D(old),"prior_named_canonical_sha256":J(canonical),"new_markers":len(new),"new_marker_sha_no_lf":D(new),"new_corners":{"count":len(corners),"sha_no_lf":D(corners)},"new_assets":{"count":len(asset),"sha_no_lf":D(asset)},"new_raw_points":{"count":len(points),"sha_no_lf":D(points),"strict_independent_raw_guard_required":True},"targets":target_receipts,"new_existing_geometry_unit_count":1}
if not release:
 assert args.cpu_raw_root is not None
 for name,count,sha in (("r56-cpu-raw",61,"eaa43f655a4fc85942775def67c9c26c5d7df414f606c089dac31957f0396348"),("r57-cpu-raw",87,"0a00622918663e84ef641f7c261fb404a76ca958c7f579cfaf44c3e199d55d3f")):
  files=sorted((args.cpu_raw_root/name).glob("*.rgba"))
  assert len(files)==count and all(p.is_file() and not p.is_symlink() for p in files)
  data={p.name:p.read_bytes() for p in files}
  assert all(len(b) in (50052,66564) and b[3::4]==bytes([255])*(len(b)//4) for b in data.values())
  digests={n:H(b) for n,b in data.items()}
  assert J(digests)==sha,(name,J(digests))
  receipt[name]={"actual_exact_prior_count":count,"digest_map_sha256":J(digests),"opaque":True}
print(json.dumps(receipt,sort_keys=True,indent=2))
