#!/usr/bin/env python3
"""Offline/hosted evidence-only join of the two exact partitions. No browser or build."""
import argparse,json,runpy,re
from pathlib import Path
folder=Path(__file__).resolve().parent
s=runpy.run_path(str(folder/'verify.py'));v=s['v']
need,pair,safe,strict,H=(v[n]for n in ('need','pair','safe','strict','H'))
def manifest(e):
    f=e/'ROOT-SHA256SUMS';b=safe(f);seen={}
    for line in b.decode().splitlines():
        m=re.fullmatch(r'([0-9a-f]{64})  \./(.+)',line);need(m,'strict provider checksum row')
        n=m[2];need(not n.startswith('/')and '\\'not in n and all(x not in ('','.','..')for x in n.split('/'))and n not in seen,'safe unique member')
        x=safe(e/n);need(H(x)==m[1],'actual artifact raw checksum '+n);seen[n]=pair(x)
    need(set(seen)=={str(x.relative_to(e))for x in e.rglob('*')if x.is_file()and x!=f}and all(not x.is_symlink()for x in e.rglob('*')),'complete original artifact manifest')
    return pair(b),seen
def join(a):
    t,b,p,bp,op=(x.resolve()for x in (a.test_source,a.build_source,a.pages,a.binding,a.origin));expected_origin_sha=H(safe(op))
    rs={};union=set();producer=None;run=None;host=None
    for vn,root in (('desktop',a.desktop),('mobile',a.mobile)):
        e=root.resolve();mp,members=manifest(e)
        need(set(members)=={'actual.json','actual.exit','actual.stderr','expected-host.json','receipt.json','host-source-origin.txt',*('raw/'+n.name for n in (e/'raw').iterdir())},'complete exact scoped evidence including original source origin')
        args=argparse.Namespace(view=vn,raw=e/'actual.json',runner_exit=e/'actual.exit',runner_stderr=e/'actual.stderr',test_source=t,build_source=b,pages=p,binding=bp,origin=op,expected_host=e/'expected-host.json',evidence=e/'raw',expected_origin_sha=expected_origin_sha)
        r=s['verify'](args);expected=(json.dumps(r,sort_keys=True,indent=2)+'\n').encode();need(safe(e/'receipt.json')==expected,'byte-exact original strict partition receipt replay')
        hostpair={k:r['source'][k]for k in ('commit','tree','buildCommit','buildTree')};runpair={k:r['source'][k]for k in ('runId','attempt')}
        src_lines=safe(e/'host-source-origin.txt').decode().splitlines()
        need(src_lines==[hostpair[k]for k in ('commit','tree','buildCommit','buildTree')],'actual root exact source origin')
        if producer is None:producer=r['partition']['producer'];run=runpair;host=hostpair
        else:need(producer==r['partition']['producer'] and run==runpair and host==hostpair,'shared producer, same exact H/B, same run and attempt')
        names={n for n in members if n.startswith('raw/')};need(len(names)==196 and not names&union,'disjoint actual raw partition');union|=names
        rs[vn]=dict(receipt=pair(expected),manifest=mp,rawFiles=len(names),lane=r['lane'],runnerJob=r['source']['job'])
    need(len(union)==392 and {r['runnerJob']for r in rs.values()}=={'studio-desktop','studio-mobile'},'actual complete distinct lanes')
    need(sum(r['lane']['oldRedCount']for r in rs.values())==8 and sum(len(r['lane']['healthyRetained'])for r in rs.values())==14,'all intended old red and healthy controls')
    return dict(schema='tria-r102-studio-legacy-import-split-join-v1',classification='observed_valid_late_legacy_replacement_erased_intervening_transaction',actualOldWitnesses=8,healthyControls=14,rawFiles=392,noJs=2,host=host,run=run,producer=producer,partitions=rs,noBuild=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for k in ('test-source','build-source','pages','binding','origin','desktop','mobile'):p.add_argument('--'+k,type=Path,required=True)
    print(json.dumps(join(p.parse_args()),sort_keys=True,indent=2))
