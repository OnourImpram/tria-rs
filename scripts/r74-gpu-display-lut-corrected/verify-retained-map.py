#!/usr/bin/env python3
"""Exact current retained805 comparison; save full mismatches, never tolerance."""
import argparse,hashlib,json,sys
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--root',type=Path,required=True);p.add_argument('--prior',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();prev=json.loads(a.prior.read_text());assert prev['verified'];ref=prev['r73']['full_current_raw'];counts={'gpu-raw':300,'r55-raw':72,'r69-raw':273,'r69-supp-raw':36,'r72-cpu-raw':31,'r72-gpu-raw':93};actual={}
for n,count in counts.items():
 d=a.root/n;assert d.is_dir() and not d.is_symlink()
 for f in d.iterdir():
  assert f.is_file() and not f.is_symlink() and f.suffix=='.rgba';b=f.read_bytes();actual[n+'/'+f.name]={'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()}
 assert sum(k.startswith(n+'/') for k in actual)==count
assert len(actual)==len(ref)==805 and not a.out.exists();delta={n:{'prior':ref.get(n),'current':actual.get(n)} for n in sorted(set(ref)|set(actual)) if ref.get(n)!=actual.get(n)}
same=sum(actual.get(n)==v for n,v in ref.items())
a.out.write_text(json.dumps({'verified':not delta,'unchanged':same,'changed':805-same,'deltas':delta,'raw':actual,'qualification':'literal historical whole-buffer comparison, no tolerance or inferred external cause'},indent=2,sort_keys=True)+'\n');print(f'R74_RETAINED_MAP exact={same}/805 changed={805-same}');sys.exit(2 if delta else 0)
