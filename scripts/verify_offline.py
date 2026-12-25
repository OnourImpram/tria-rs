#!/usr/bin/env python3
"""Cold offline Cargo checks for every workspace of the fully vendored source archive."""
from pathlib import Path
import argparse
import json
import os
import subprocess
import sys
import tempfile
import tomllib
from dependency_inventory import WORKSPACES, locked_inventory, verify_vendor

ROOT=Path(__file__).resolve().parents[1]


def check_vendor_config(root):
    config=root/'.cargo/config.toml'
    if not config.is_file() or config.is_symlink() or config.resolve()!=config:
        raise ValueError('Extract the distribution with its vendor directory and .cargo/config.toml')
    expected={'source':{'crates-io':{'replace-with':'vendored-sources'},'vendored-sources':{'directory':'vendor'}}}
    if tomllib.loads(config.read_text(encoding='utf8'))!=expected:
        raise ValueError('Cargo source configuration must select the distribution vendor directory')


def cargo_gates():
    def check(label,command,*extra):
        return [command,'--locked','--offline','--manifest-path',WORKSPACES[label],*extra]
    return {
        'core-host':check('core','test','--workspace','--all-features'),
        'core-minimal':check('core','test','-p','tria','--no-default-features'),
        'gpu-host':check('gpu','check','--all-features','--all-targets'),
        'gpu-webgl-wasm':check('gpu','check','--features','webgl','--lib','--target','wasm32-unknown-unknown'),
        'wasm-host':check('wasm','test','--all-features','--lib'),
        'wasm-target':check('wasm','check','--all-features','--lib','--target','wasm32-unknown-unknown'),
        'studio-target':check('studio','check','--all-features','--lib','--target','wasm32-unknown-unknown'),
        'game-host':check('game','test','--all-features'),
        'game-target':check('game','check','--all-features','--lib','--target','wasm32-unknown-unknown'),
    }


def cold_env(home,target):
    env={**os.environ,'CARGO_HOME':str(home),'CARGO_TARGET_DIR':str(target),'CARGO_NET_OFFLINE':'true',
         'CARGO_PROFILE_DEV_DEBUG':'0','CARGO_PROFILE_TEST_DEBUG':'0'}
    for key in ('CARGO_ENCODED_RUSTFLAGS','RUSTFLAGS','RUSTDOCFLAGS','CARGO_BUILD_TARGET',
                'RUSTC','RUSTDOC','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER',
                'CARGO_BUILD_BUILD_DIR','CARGO_BUILD_TARGET_DIR','CARGO_BUILD_RUSTFLAGS'):
        env.pop(key,None)
    return env


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report',type=Path,default=ROOT/'dist/offline.json')
    parser.add_argument('--preflight-only',action='store_true',help='Verify lockfile/vendor integrity without claiming a build')
    opts=parser.parse_args()
    opts.report.parent.mkdir(parents=True,exist_ok=True)
    report={'schema':'tria-cold-offline-v1','status':'running','scope':'Cargo offline, installed toolchain, host and wasm32; not physical target tests',
            'gates':[]}
    def save():
        opts.report.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
    try:
        inventory=locked_inventory(ROOT)
        report['lockfiles']=inventory['workspaces']
        report['registry_packages']=inventory['registry_packages']
        check_vendor_config(ROOT)
        report['vendor']=verify_vendor(ROOT/'vendor',inventory)
    except (OSError,ValueError,KeyError,TypeError) as err:
        report['status']='vendor_preflight_failed'
        report['reason']=str(err)
        save()
        print(err,file=sys.stderr)
        return 1
    if opts.preflight_only:
        report['status']='preflight_passed_no_build'
        save()
        print('Vendor preflight passed; no Cargo build was run.')
        return 0
    try:
        report['toolchain']={'rustc':subprocess.check_output(['rustc','-Vv'],text=True).strip(),
                             'cargo':subprocess.check_output(['cargo','-V'],text=True).strip()}
    except (OSError,subprocess.CalledProcessError) as err:
        report['status']='toolchain_unavailable'
        report['reason']=str(err)
        save()
        print(err,file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as directory:
        path=Path(directory)
        home,target=path/'cargo-home',path/'target'
        home.mkdir()
        target.mkdir()
        report['empty_cargo_home']=not any(home.iterdir())
        report['empty_target_dir']=not any(target.iterdir())
        report['offline']=True
        env=cold_env(home,target)
        save()
        for name,gate in cargo_gates().items():
            argv=['cargo',*gate]
            print('Checking',name,flush=True)
            proc=subprocess.run(argv,cwd=ROOT,env=env,text=True,stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT,errors='replace')
            row={'name':name,'command':' '.join(argv),'exit':proc.returncode,
                 'log_tail':proc.stdout.splitlines()[-20:]}
            report['gates'].append(row)
            if proc.returncode:
                report['status']='build_failed'
                save()
                print(proc.stdout)
                return proc.returncode
            save()
    report['status']='passed'
    save()
    print('Passed',len(report['gates']),'cold offline Cargo checks across',len(WORKSPACES),'workspaces')
    return 0


if __name__=='__main__':
    sys.exit(main())
