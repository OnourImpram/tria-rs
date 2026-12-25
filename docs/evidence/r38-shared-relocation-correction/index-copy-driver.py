from pathlib import Path
import hashlib,subprocess,sys,tempfile,json,tarfile,io
e=Path('tria-evidence/r38-release-correction-preflight').resolve()
p=Path('tria-evidence/r37-distribution-independent-audit/original.zip').resolve()
assert hashlib.sha256(p.read_bytes()).hexdigest()=='bea5b96d2c4b2737369f6d3ab079f6503180cdf7c03f29ff6ad6285b2c449c5a'
repo=Path('tria-r38-source-integrated').resolve()
common='58eaa7fb9463174b0f5016a80c0ca83383078588'
assert subprocess.check_output(['git','-C',str(repo),'rev-parse',common+'^{tree}']).decode().strip()=='53d497e44c8118fd09dfbd5014df9d9d7f082819'
source=subprocess.check_output(['git','-C',str(repo),'archive','--format=tar',common])
with tempfile.TemporaryDirectory(prefix='tria-r38-release-index-')as tmp:
 root=Path(tmp).resolve()
 with tarfile.open(fileobj=io.BytesIO(source))as t:t.extractall(root,filter='data')
 for name,h in [('package.py','b8623cca8707e8629b8c79889dec292a967e60feddd5cb1ffab70286cdbd5c29'),('test_package_inventory.py','4b500ead0edc77521fef94d04088bd35293cd89ae4ac34a344f554428224be83')]:
  b=(e/name).read_bytes();assert hashlib.sha256(b).hexdigest()==h;(root/'scripts'/name).write_bytes(b)
 subprocess.run(['git','init','-q',str(root)],check=True)
 subprocess.run(['git','-C',str(root),'add','--all'],check=True)
 expected={n.decode()for n in subprocess.check_output(['git','-C',str(repo),'ls-tree','-r','--name-only','-z',common]).split(b'\0')if n}
 actual={n.decode()for n in subprocess.check_output(['git','-C',str(root),'ls-files','-z']).split(b'\0')if n}
 assert expected==actual,(len(expected),len(actual),sorted(expected^actual)[:5])
 q=subprocess.run([sys.executable,'-B','scripts/test_release_quality.py'],cwd=root,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
 (e/'test_release_quality-index-copy.log').write_bytes(q.stdout)
 print(q.stdout.decode());r={'scope':'Actual release quality tests in disposable exact tracked Git-index copy of R38 common plus two candidate Python scripts, not extracted stale manifest and no build/network.','sourceEntries':len(actual),'exit':q.returncode,'logSha256':hashlib.sha256(q.stdout).hexdigest()}
 (e/'index-copy-receipt.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))
sys.exit(q.returncode)
