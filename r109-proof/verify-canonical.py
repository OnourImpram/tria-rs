#!/usr/bin/env python3
"""Targeted combined producer: exact source input snapshot, fresh package and installed bytes."""
import argparse,hashlib,json,pathlib,shutil,subprocess,sys
P=argparse.ArgumentParser()
P.add_argument('phase',choices=['before','after','final'])
for k in ('lane','out','consumer'):P.add_argument('--'+k,type=pathlib.Path,required=True)
P.add_argument('--tree',required=True);P.add_argument('--input-sha',required=True);P.add_argument('--input-count',type=int,required=True)
a=P.parse_args();L,O,Q=map(pathlib.Path.resolve,(a.lane,a.out,a.consumer));B='d2ce05970fe1e72fd85031e0190c756adf1bfb98'
H=lambda b:hashlib.sha256(b).hexdigest();git=lambda *x:subprocess.check_output(['git','-C',str(L),*x]);
assert git('rev-parse','HEAD^{tree}').decode().strip()==a.tree and git('show','-s','--format=%P','HEAD').decode().strip()==B
sys.dont_write_bytecode=True;sys.path.insert(0,str(L/'scripts'))
from artifact_inputs import input_snapshot,WEB_REBUILD_FILES,WEB_REPORT,WEB_STAMP
from web_sources import verify_current
from npm_package_inventory import expected_members,verify_tarball
names=set(git('ls-tree','-r','--name-only','HEAD').decode().splitlines());assert len(names)>6200
status=git('status','--porcelain=v1','-z','--untracked-files=all').decode().split('\0');status=[x for x in status if x]
if a.phase=='before':assert not status,status
else:assert all(x.startswith(' M ') and x[3:] in WEB_REBUILD_FILES for x in status),status
snapshot=input_snapshot(L,names,'web');assert snapshot['sha256']==a.input_sha and len(snapshot['files'])==a.input_count
origin={'source':git('rev-parse','HEAD').decode().strip(),'tree':a.tree,'parent':B,'inputCount':a.input_count,'inputSHA256':a.input_sha,'inputSnapshot':snapshot}
if a.phase=='before':
    assert not (L/'packages/tria-web/dist').exists()
    (O/'before.json').write_text(json.dumps(origin,indent=2,sort_keys=True)+'\n');sys.exit(0)
assert json.loads((O/'before.json').read_bytes())==origin
binding=verify_current(L,names,require_tracked=True);assert binding['mode']=='fresh_build' and binding['inputs']==snapshot and len(binding['outputs'])==11
pkg=L/'packages/tria-web';prefix='packages/tria-web/';package_names={n.removeprefix(prefix) for n in names if n.startswith(prefix)}
expected=expected_members(package_names,json.loads((pkg/'package.json').read_bytes()));assert len(expected)==70 and len([n for n in expected if n.startswith('dist/')])==30
assert {str(x.relative_to(pkg)) for x in (pkg/'dist').rglob('*') if x.is_file()}=={n for n in expected if n.startswith('dist/')}
archive=O/'canonical/tria-rs-web-1.0.0.tgz';report=verify_tarball(archive,pkg,expected);installed=Q/'node_modules/@tria-rs/web'
assert {str(f.relative_to(installed)) for f in installed.rglob('*') if f.is_file()}==expected
for row in report['files']:
    f=installed/row['path'];assert f.is_file() and not f.is_symlink() and f.resolve()==f.absolute() and H(f.read_bytes())==row['sha256']
report.update({'status':'PASS','origin':origin,'bindingSHA256':H((L/WEB_REPORT).read_bytes()),'freshBuild':binding,'exactInstalledMembers':len(expected),'trackedAfterChanges':status})
if a.phase=='after':
    for n in sorted(WEB_REBUILD_FILES):
        dst=O/'generated'/n;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(L/n,dst)
    for n in sorted(n for n in expected if n.startswith('dist/')):
        dst=O/'emitted'/n;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(pkg/n,dst)
    (O/'canonical-package-report.json').write_text(json.dumps(report,indent=2,sort_keys=True)+'\n')
else:
    assert report==json.loads((O/'canonical-package-report.json').read_bytes())
    for n in WEB_REBUILD_FILES:assert (O/'generated'/n).read_bytes()==(L/n).read_bytes()
    for n in expected:
        if n.startswith('dist/'):assert (O/'emitted'/n).read_bytes()==(pkg/n).read_bytes()
print(json.dumps({'status':'PASS','phase':a.phase,'inputCount':a.input_count,'inputSHA256':a.input_sha,'archiveSHA256':report['archiveSha256'],'canonicalMembers':70,'emittedMembers':30,'freshOutputCount':11,'installedExact':True,'sourceUnchangedExceptGenerated':True},sort_keys=True))
