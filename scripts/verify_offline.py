#!/usr/bin/env python3
"""Check the vendored ZIP in an empty Cargo home with an already installed toolchain."""
from pathlib import Path
import argparse,os,subprocess,json,tempfile
root=Path(__file__).resolve().parents[1]
arg=argparse.ArgumentParser(description=__doc__)
arg.add_argument('--report',type=Path,default=root/'dist/offline.json')
opts=arg.parse_args()
if not (root/'vendor').is_dir() or not (root/'.cargo/config.toml').is_file():
    raise SystemExit('Extract the distribution with vendor and .cargo/config.toml first.')
with tempfile.TemporaryDirectory() as home:
    env={**os.environ,'CARGO_HOME':home,'CARGO_NET_OFFLINE':'true','CARGO_PROFILE_DEV_DEBUG':'0'}
    gates=[['cargo','test','--locked','--offline','--workspace'],
           ['cargo','check','--locked','--offline','--manifest-path','crates/tria-wgpu/Cargo.toml','--all-features','--all-targets'],
           ['cargo','check','--locked','--offline','--manifest-path','apps/studio/Cargo.toml','--target','wasm32-unknown-unknown','--lib']]
    passed=[]
    for g in gates:
        subprocess.run(g,check=True,env=env,cwd=root)
        passed.append(' '.join(g))
    opts.report.parent.mkdir(parents=True,exist_ok=True)
    opts.report.write_text(json.dumps(dict(empty_cargo_home=True,offline=True,passed=passed),indent=2)+'\n')
    print('Passed',len(passed),'offline Cargo checks')
