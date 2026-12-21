#!/usr/bin/env python3
"""Pair Tria's forced CPU transform traversal with the pinned Three.js traversal."""
import argparse, csv, hashlib, io, json, platform, statistics, subprocess, tempfile, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JS = """
import {Object3D} from "./reference.mjs";
const now = process.hrtime.bigint;
console.log("workload,instances,run,iterations,ns_per_iteration");
for (const n of [100,1000,10000]) {
    const root=new Object3D();
    for(let i=0;i<n;i++) {
        const o=new Object3D();
        o.position.set(i%100-50,Math.floor(i/100)-50,-20);
        root.add(o);
    }
    function traverse() {
        root.updateMatrixWorld(true);
        let sum=0;
        for(const o of root.children)sum+=o.matrixWorld.elements[12];
        return sum;
    }
    const k=20000/n;
    for(let i=0;i<5;i++)traverse();
    for(let j=0;j<15;j++){
        let sum=0;
        const t=now();
        for(let i=0;i<k;i++)sum+=traverse();
        const ns=Number(now()-t)/k;
        if(sum!==-n*k/2)throw Error("Bad traversal");
        console.log(["traverse",n,j,k,Math.trunc(ns)].join(","));
    }
}
"""
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive',type=Path, help='Trusted Three.js dev ZIP corresponding to evidence/three.json')
    parser.add_argument('--output',type=Path,default=ROOT/'dist/benchmark')
    parser.add_argument('--pairs',type=int,default=5)
    args=parser.parse_args()
    if not 1<=args.pairs<=50:
        parser.error('pairs must be in 1..50')
    args.output.mkdir(exist_ok=True,parents=True)
    expected=json.loads((ROOT/'docs/evidence/three.json').read_text())
    with args.archive.open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest()!=expected['sha256']:
            raise SystemExit("Unknown source hash. Inspect and audit a new source before executing.")
    with zipfile.ZipFile(args.archive) as z:
        core=z.read(next(n for n in z.namelist() if n.endswith('/build/three.core.js')))
    with tempfile.TemporaryDirectory() as tmp:
        base=Path(tmp)
        (base/'reference.mjs').write_bytes(core)
        (base/'bench.mjs').write_text(JS,encoding='utf8')
        commands={'tria':(['cargo','bench','--locked','-p','tria','--bench','workloads','--no-default-features'],ROOT),
                  'three':(['node','bench.mjs'],base)}
        results={label:[] for label in commands}
        for pair in range(args.pairs):
            for label in (['tria','three'] if pair%2==0 else ['three','tria']):
                command,path=commands[label]
                text=subprocess.check_output(command,text=True,cwd=path)
                rows=list(csv.DictReader(io.StringIO(text)))
                if len(rows)!=(90 if label=='tria' else 45):
                    raise SystemExit('Wrong sample count')
                results[label].extend([dict(pair=pair,**row) for row in rows])
    meta={'rustc':subprocess.check_output(['rustc','--version'],text=True).strip(),
          'node':subprocess.check_output(['node','-v'],text=True).strip(),
          'os':platform.system()+' '+platform.machine(), 'three_sha256':expected['sha256']}
    meta['process_pairs']=args.pairs
    for label,samples in results.items():
        with (args.output/(label+'.csv')).open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=list(samples[0]),lineterminator='\n')
            writer.writeheader()
            writer.writerows(samples)
        buckets={}
        for row in samples:
            key=row['workload']+'_'+row['instances']
            buckets.setdefault(key,{}).setdefault(row['pair'],[]).append(int(row['ns_per_iteration']))
        assert all(len(x)==args.pairs and all(len(y)==15 for y in x.values()) for x in buckets.values())
        per_process={k:[statistics.median(a) for a in v.values()] for k,v in buckets.items()}
        meta[label+'_process_medians_ns']=per_process
        meta[label+'_median_ns']={k:statistics.median(v) for k,v in per_process.items()}
    report=json.dumps(meta,indent=2)
    print(report)
    (args.output/'traversal.json').write_text(report+'\n',encoding='utf8')

if __name__=='__main__':
    main()
