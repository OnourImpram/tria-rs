#!/usr/bin/env python3
"""Render accepted embedded GLBs, including all animation clips, without saving external assets."""
from pathlib import Path
import argparse,hashlib,json,subprocess,zipfile
root=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('archive',type=Path)
parser.add_argument('--binary',type=Path,default=root/'target/release/examples/check_glb')
parser.add_argument('--report',type=Path,default=root/'dist/screen.json')
opts=parser.parse_args()
source=json.loads((root/'docs/evidence/assets_static.json').read_text())
with opts.archive.open('rb') as f:
    if hashlib.file_digest(f,'sha256').hexdigest()!=source['sha256']:
        raise SystemExit('Use the archive matching assets_static.json')
records={}
with zipfile.ZipFile(opts.archive) as z:
    for name,entry in source['assets'].items():
        if not (entry['status']=='ok' and name.endswith('.glb')):continue
        if z.getinfo(name).file_size>64<<20:raise SystemExit(name)
        p=subprocess.run([opts.binary.resolve()],input=z.read(name),capture_output=True,timeout=90)
        record=json.loads(p.stdout) if p.stdout else {}
        if p.returncode:record['error']=p.stderr.decode('utf8','replace')[-300:]
        print(name,record,flush=True)
        records[name]=record
report=dict(sha256=source['sha256'],resolution=[192,144],tested=len(records),
    passed=sum('error' not in item for item in records.values()),
    frames=sum(len(item.get('covered',[])) for item in records.values()),assets=records)
opts.report.parent.mkdir(exist_ok=True,parents=True)
opts.report.write_text(json.dumps(report,indent=2)+'\n')
print(report['passed'],report['tested'],report['frames'])
raise SystemExit(int(report['passed']!=report['tested']))
