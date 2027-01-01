#!/usr/bin/env python3
"""Strict current native witness AND optional exact original OLD raw join."""
from pathlib import Path
import argparse,hashlib,json,re,subprocess,sys,zipfile
def sha(b):return hashlib.sha256(b).hexdigest()
p=argparse.ArgumentParser()
p.add_argument('evidence',type=Path)
p.add_argument('--old-zip',type=Path)
a=p.parse_args()
e=a.evidence
frozen=Path(__file__).with_name('verify-old.py')
assert sha(frozen.read_bytes())=='60b0e8a2a2fa9bc5595b92cb5c467071587da13ebf4c124efdfeb9dd9bc051dd'
result=json.loads(subprocess.check_output([sys.executable,str(frozen),str(e),'new']))
for profile in ('debug','release'):
 log=(e/f'{profile}-supplement.log').read_text()
 assert (e/f'{profile}-supplement.exit').read_text().strip()=='0'
 assert re.search(r'test result: ok\. 2 passed; 0 failed; 0 ignored;',log)
 assert log.count('R107_RAW_LINE_BOUNDS_SAFETY_OK')==1
 assert log.count('R107_RAW_LINE_INDEX_SAFETY_OK')==1
 assert 'error[E' not in log and 'could not compile' not in log and 'panicked at' not in log
result['supplemental']={'debug':2,'release':2}
files={str(p.relative_to(e)) for profile in ('debug','release') for p in (e/profile).iterdir() if p.suffix in ('.hdr','.rgba','.depth')}
assert len(files)==96
result['oldRawJoin']='deferred-local-original'
if a.old_zip:
 assert sha(a.old_zip.read_bytes())=='50ce4bd1a1ac2698f97edb791d721353b8aa543fd1cdb286f786752ed6851498'
 with zipfile.ZipFile(a.old_zip) as z:
  assert z.testzip() is None and len(z.namelist())==107
  assert sha(z.read('strict.json'))=='a407673852a51e9db1709f0e65dbfd781f183aa21164231f6eabb39317139e02'
  prior={n for n in z.namelist() if Path(n).suffix in ('.hdr','.rgba','.depth')}
  assert prior==files
  for n in files: assert z.read(n)==(e/n).read_bytes(),n
 result['oldRawJoin']='96/96 byte-identical original'
print(json.dumps(result,sort_keys=True))
