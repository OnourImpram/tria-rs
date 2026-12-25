#!/usr/bin/env python3
"""Derive a strict R54 browser reference from an exact checked-out Git revision,
the verified canonical npm archive/report and its offline installed package.
No WASM build, no dependency fetch, no browser execution.
"""
import argparse, hashlib, json, re, subprocess, tarfile
from pathlib import Path
if not __debug__:raise SystemExit('assertions required')
def sha(b):return hashlib.sha256(b).hexdigest()
def need(x,m):
    if not x:raise AssertionError(m)
def git(repo,*args):
    return subprocess.check_output(['git','-C',str(repo),*args])
def main():
    p=argparse.ArgumentParser()
    p.add_argument('repo',type=Path);p.add_argument('commit');p.add_argument('tree')
    p.add_argument('archive',type=Path);p.add_argument('report',type=Path);p.add_argument('installed',type=Path)
    p.add_argument('arm',choices=('baseline','corrected'));p.add_argument('input_count',type=int);p.add_argument('member_count',type=int);p.add_argument('out',type=Path)
    a=p.parse_args();need(re.fullmatch('[0-9a-f]{40}',a.commit) and re.fullmatch('[0-9a-f]{40}',a.tree),'exact source IDs')
    need(git(a.repo,'rev-parse',a.commit+'^{commit}').decode().strip()==a.commit and git(a.repo,'rev-parse',a.commit+'^{tree}').decode().strip()==a.tree,'exact source tree')
    if a.arm=='baseline':need(a.commit=='83070d474520b4217a9b7fae91789e6e888e57a5' and a.tree=='8b1fccc57e448a3f887a1e645157eed3edc8b51d' and a.input_count==220 and a.member_count==70,'exact R53 accepted baseline')
    raw=a.archive.read_bytes();report_raw=a.report.read_bytes();report=json.loads(report_raw)
    need(report['archiveSha256']==sha(raw) and report['archiveBytes']==len(raw) and report['name']=='@tria-rs/web' and report['version']=='1.0.0','actual exact canonical archive')
    members={};member_data={}
    with tarfile.open(a.archive,'r:gz') as t:
        for m in t:
            need(m.isfile() and m.name.startswith('package/') and '..' not in m.name.split('/'),'safe exact npm member')
            name=m.name[len('package/'):];need(name and name not in members,'unique npm member')
            b=t.extractfile(m).read();need(len(b)==m.size,'exact npm bytes');members[name]={'bytes':len(b),'sha256':sha(b)};member_data[name]=b
    expected={x['path']:{'bytes':x['bytes'],'sha256':x['sha256']}for x in report['files']}
    need(len(report['files'])==len(expected)==len(members)==a.member_count and members==expected and sum(x['bytes']for x in members.values())==report['unpackedBytes'],'all canonical report members and lengths')
    actual={}
    for path in a.installed.rglob('*'):
        need(not path.is_symlink(),'installed symlink')
        if path.is_dir():continue
        need(path.is_file(),'installed nonregular file')
        b=path.read_bytes();actual[path.relative_to(a.installed).as_posix()]={'bytes':len(b),'sha256':sha(b)}
    need(actual==members,'actual installed exact archive')
    for name,b in member_data.items():
        if not name.startswith('dist/'):
            need(git(a.repo,'show',a.commit+':packages/tria-web/'+name)==b,'direct Git package member '+name)
    binding_raw=member_data['wasm/BUILD_BINDING.json'];binding=json.loads(binding_raw)
    need(binding['schema']=='tria-build-input-binding-v1' and binding['kind']=='web' and binding['mode']=='fresh_build','fresh source-bound WASM')
    inputs=binding['inputs']['files'];need(len(inputs)==a.input_count,'exact full Web input closure')
    canonical=json.dumps(dict(sorted(inputs.items())),separators=(',',':'),ensure_ascii=False).encode()
    need(sha(canonical)==binding['inputs']['sha256'],'complete input digest')
    for path,h in inputs.items():need(sha(git(a.repo,'show',a.commit+':'+path))==h,'exact Git bound input '+path)
    need(len(binding['outputs'])==11,'exact output closure')
    for path,h in binding['outputs'].items():
        need(path.startswith('packages/tria-web/') and members[path[len('packages/tria-web/'):]]['sha256']==h,'exact bound output '+path)
    paths=['crates/tria-wgpu/src/cache.rs','crates/tria-wgpu/src/gpu.rs'];added='crates/tria-wgpu/src/static_opaque_bundle.rs'
    if a.arm=='corrected':paths.append(added)
    else:need(added not in inputs,'baseline must not contain new bundle product')
    result=dict(arm=a.arm,commit=a.commit,tree=a.tree,reportSha256=sha(report_raw),archiveSha256=sha(raw),archiveBytes=len(raw),unpackedBytes=report['unpackedBytes'],memberCount=a.member_count,bindingSha256=sha(binding_raw),inputSha256=binding['inputs']['sha256'],inputCount=a.input_count,sourceInputs={p:inputs[p]for p in paths},memberHashes=members)
    a.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n');print('verified exact Git and complete archive/installed/bound source/output maps',sha(a.out.read_bytes()))
if __name__=='__main__':main()
