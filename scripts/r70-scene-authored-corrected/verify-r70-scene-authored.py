#!/usr/bin/env python3
"""R70 strict real old-red/new-green classifier for authored scene metadata/snapshot."""
import argparse, collections, hashlib, json, pathlib, re
H=lambda b:hashlib.sha256(b).hexdigest()
TESTS={
 'r70_legacy_prune_healthy_retired_and_foreign':'R70_AUTHOR_HEALTHY_PRUNE live=7 kept=7 stale_gone=3 repeated=true graph_exact=true',
 'r70_legacy_snapshot_healthy_edit_add_remove':'R70_AUTHOR_HEALTHY_SNAPSHOT before=7 after=6 added=1 removed=2 transformed=1 exact=true',
}
PRUNE='r70_prune_retains_every_live_authored_node_when_world_invalid'
SNAP='r70_snapshot_captures_authored_locals_despite_invalid_world'
CASES=[('invalid-root',2,1,0),('invalid-descendant',3,1,0),('world-overflow',3,2,1)]
def expected(mode):
 old=mode=='baseline';out={n:[v] for n,v in TESTS.items()}
 out[PRUNE]=[];out[SNAP]=[]
 for label,prefix,changed,old_changed in CASES:
  kept=prefix if old else 7
  out[PRUNE].append(f'R70_AUTHOR_PRUNE case={label} live=7 prefix={prefix} kept={kept} stale_gone=3 restored={kept} graph_exact=true')
  captured=prefix if old else 7;removed=7-captured;changes=old_changed if old else changed
  out[SNAP].append(f'R70_AUTHOR_SNAPSHOT case={label} live=7 prefix={prefix} captured={captured} removed={removed} changed={changes} recovery_added={removed} recovery_changed={changes} expected_changed={changed} locals_exact={str(not old).lower()} graph_exact=true')
 return out
def validate(directory,profile,mode):
 old=mode=='baseline';raw=(directory/f'{profile}.log').read_bytes();text=raw.decode()
 assert (directory/f'{profile}.exit').read_bytes()==(b'101\n' if old else b'0\n')
 want=expected(mode);headers=list(re.finditer(r'(?m)^test (r70_[a-z0-9_]+) \.\.\. ',text))
 assert collections.Counter(x[1] for x in headers)==collections.Counter(want.keys())
 assert len(re.findall(r'(?m)^test .+? \.\.\. ',text))==4
 allrows=re.findall(r'R70_AUTHOR_[^\r\n]+',text)
 assert collections.Counter(allrows)==collections.Counter(x for group in want.values() for x in group)
 for i,x in enumerate(headers):
  end=headers[i+1].start() if i+1<len(headers) else len(text);block=text[x.start():end];name=x[1]
  assert re.findall(r'R70_AUTHOR_[^\r\n]+',block)==want[name],name
  red=old and name in (PRUNE,SNAP)
  assert re.findall(r'(?m)^(ok|FAILED)$',block)==(['FAILED'] if red else ['ok']),name
  if red:
   assert len(re.findall(r'(?m)^thread .* panicked at ',block))==1,name
   assert ('R70_EXPECT_PRUNE_AUTHORED_LIVE' if name==PRUNE else 'R70_EXPECT_SNAPSHOT_AUTHORED_LOCALS') in block
  else:assert not re.search(r'(?m)^thread .* panicked at ',block),name
 assert re.findall(r'(?m)^test result: (ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; (\d+) measured; (\d+) filtered out',text)==[('FAILED','2','2','0','0','0') if old else ('ok','4','0','0','0','0')]
 panic_rows=re.findall(r'(?m)^thread .* panicked at ',text)
 assert len(panic_rows)==(2 if old else 0)
 assert ('could not compile' not in text) and not re.search(r'(?m)^error\[E\d+\]:',text)
 return {'tests':4,'passed':2 if old else 4,'failed':2 if old else 0,'markers':len(allrows),'markers_sha256_sorted_no_terminal_lf':H('\n'.join(sorted(allrows)).encode()),'named_rows':{n:len(v) for n,v in sorted(want.items())},'raw_sha256':H(raw),'intended_failure_tests':[PRUNE,SNAP] if old else []}
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',choices=('baseline','corrected'),required=True);p.add_argument('--dir',type=pathlib.Path,required=True);p.add_argument('--out',type=pathlib.Path,required=True);a=p.parse_args()
 rows={t:validate(a.dir,t,a.mode) for t in ('debug','release')};assert rows['debug']['markers_sha256_sorted_no_terminal_lf']==rows['release']['markers_sha256_sorted_no_terminal_lf']
 out={'classification':'actual_old_scene_authoring_metadata_and_snapshot_loss' if a.mode=='baseline' else 'actual_corrected_scene_authoring_metadata_and_snapshot_controls_pass','mode':a.mode,'profiles':rows,'scope':'Only authored metadata live membership and full local snapshot/diff; invalid zero quaternions and finite world composition overflow retain local structure. World evaluation still errors and visits its existing partial prefix, query visibility unchanged.'}
 a.out.write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
if __name__=='__main__':main()
