#!/usr/bin/env python3
"""Build both Web SDK WASM modules and bind fresh inputs/outputs.

--update records manually built or reused bytes for local development only.
The default check is strict for CI and release. --allow-manual explicitly accepts
an integrity-only manual record, never claiming those bytes were freshly compiled.
"""
from pathlib import Path
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

from artifact_inputs import (WEB_CONTRACT,WEB_REPORT,WEB_STAMP,input_snapshot,
                             build_options,tool_versions,make_binding,verify_binding,file_sha,
                             WEB_MODULE_FILES,WEB_OUTPUT_NAMES,WEB_WASM_DIR)
from package import ROOT,project,regular
from verify_bundle import parse_manifest

CRATE=ROOT/'crates/tria-wasm'
WASM_DIR=WEB_WASM_DIR
WASM=ROOT/WASM_DIR
TARGET='wasm32-unknown-unknown'
MODULES=WEB_CONTRACT['modules']
MODULE_FILES=WEB_MODULE_FILES
OUTPUT_NAMES=WEB_OUTPUT_NAMES
STAMP_NAME=Path(WEB_STAMP).name
REPORT_NAME=Path(WEB_REPORT).name


def wasm_inventory(root,require=True):
    directory=root/WASM_DIR
    if directory.exists() and (not directory.is_dir() or directory.resolve()!=directory):
        raise ValueError('Unsafe Web generated directory')
    actual={p.name for p in directory.iterdir()} if directory.is_dir() else set()
    unexpected=actual-MODULE_FILES-{STAMP_NAME,REPORT_NAME}
    missing=MODULE_FILES-actual if require else set()
    if unexpected or missing:
        raise ValueError('Web generated file inventory mismatch: missing '+', '.join(sorted(missing))
                         +'; unexpected '+', '.join(sorted(unexpected)))
    for name in actual:
        regular(root,WASM_DIR+'/'+name)


def outputs(root):
    wasm_inventory(root)
    return {name:regular(root,name) for name in sorted(OUTPUT_NAMES)}


def stamp_rows(inputs,output_hashes):
    rows={**inputs['files'],**output_hashes}
    return ''.join(f'{digest}  {name}\n' for name,digest in sorted(rows.items()))


def write_binding(root,names,mode,tools,options,prepared_inputs=None):
    current=input_snapshot(root,names,'web')
    if prepared_inputs is not None and current!=prepared_inputs:
        raise ValueError('Web build inputs changed during compilation; rerun --build')
    output_hashes={name:file_sha(path) for name,path in outputs(root).items()}
    binding=make_binding('web',current,output_hashes,tools,options,mode)
    (root/WEB_STAMP).write_text(stamp_rows(current,output_hashes),encoding='utf8',newline='\n')
    (root/WEB_REPORT).write_text(json.dumps(binding,indent=2)+'\n',encoding='utf8',newline='\n')
    return binding


def verify_current(root,names,allow_manual=False,require_tracked=False):
    """Check source/outputs without a compiler, including extracted release ZIPs."""
    if require_tracked:
        missing=(OUTPUT_NAMES|{WEB_STAMP,WEB_REPORT})-set(names)
        if missing:
            raise ValueError('Web release is missing tracked generated files: '+', '.join(sorted(missing)))
    output_paths=outputs(root)
    report=root/WEB_REPORT
    if not report.is_file():
        raise ValueError('Web build binding missing (legacy stamp). Run --build; --update is local manual integrity only.')
    binding=json.loads(regular(root,WEB_REPORT).read_text(encoding='utf8'))
    verify_binding(root,names,'web',binding,output_paths,allow_manual)
    old=parse_manifest(regular(root,WEB_STAMP).read_bytes())
    current={**binding['inputs']['files'],**binding['outputs']}
    if old!=current:
        raise ValueError('Web SOURCES.sha256 differs from the bound input/output inventory; rerun --build')
    return binding


def build():
    names={name for name,_ in project(rebuilding_web=True)}
    prepared=input_snapshot(ROOT,names,'web')
    wasm_inventory(ROOT,require=False)
    bindgen=os.environ.get('WASM_BINDGEN','wasm-bindgen')
    wanted=re.search(r'^wasm-bindgen = "=([\d.]+)"',(CRATE/'Cargo.toml').read_text(encoding='utf8'),re.M)[1]
    try:
        have=subprocess.check_output([bindgen,'--version'],text=True).split()[-1]
    except OSError:
        have='none'
    if have!=wanted:
        raise ValueError(f'wasm-bindgen {wanted} is needed and {bindgen} is {have}. Install wasm-bindgen-cli {wanted} or set WASM_BINDGEN.')
    manifest=['--manifest-path',str(CRATE/'Cargo.toml'),'--locked']
    flags=['-C','target-feature=+simd128',f'--remap-path-prefix={ROOT}=/tria',
           f'--remap-path-prefix={Path.home()}=/home']
    env={**os.environ,'CARGO_ENCODED_RUSTFLAGS':'\x1f'.join(flags)}
    env.pop('RUSTFLAGS',None)
    options=build_options(ROOT,env,'web')
    tools=tool_versions(ROOT,env,'web')
    target=Path(json.loads(subprocess.check_output(['cargo','metadata',*manifest,'--format-version','1','--no-deps'],
                                                   cwd=ROOT,env=env))['target_directory'])
    # Complete both modules before replacing the committed generated files.
    # A partial build cannot receive a fresh binding.
    with tempfile.TemporaryDirectory() as folder:
        temp=Path(folder)
        for module in MODULES:
            name,profile=module['name'],module['profile']
            extra=['--features',','.join(module['features'])] if module['features'] else []
            subprocess.run(['cargo','build',*manifest,'--lib','--target',TARGET,'--profile',profile,*extra],
                           check=True,env=env,cwd=ROOT)
            subprocess.run([bindgen,'--target','web','--out-dir',str(temp),'--out-name',name,
                            str(target/TARGET/profile/'tria_wasm.wasm')],check=True,env=env,cwd=ROOT)
        if {p.name for p in temp.iterdir()}!=MODULE_FILES:
            raise ValueError('Unexpected wasm-bindgen output inventory')
        subprocess.run([sys.executable,str(ROOT/'scripts/notices.py'),'--web'],check=True,env=env,cwd=ROOT)
        after_names={name for name,_ in project(rebuilding_web=True)}
        if input_snapshot(ROOT,after_names,'web')!=prepared or build_options(ROOT,env,'web')!=options:
            raise ValueError('Web build inputs or options changed during compilation; rerun --build')
        WASM.mkdir(parents=True,exist_ok=True)
        for name in sorted(MODULE_FILES):
            shutil.copyfile(temp/name,WASM/name)
    write_binding(ROOT,after_names,'fresh_build',tools,options,prepared)
    return verify_current(ROOT,{name for name,_ in project()})


def manual_update():
    names={name for name,_ in project()}
    # Never fabricate observed tool versions or configuration from this machine:
    # the manually built bytes may have come from somewhere else.
    tools={'manual_record':'source/output inventory only; compile tooling was not observed'}
    options={'contract':WEB_CONTRACT,'environment_sha256':{},'cargo_config_sha256':{}}
    return write_binding(ROOT,names,'manual_unverified',tools,options)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--build',action='store_true',help='Fresh rebuild both modules and record their sources and outputs')
    mode.add_argument('--update',action='store_true',help='Record manual/unverified module bytes for local development')
    parser.add_argument('--allow-manual',action='store_true',help='Allow explicit manual integrity check, not release proof')
    opts=parser.parse_args()
    try:
        if opts.build:
            record=build()
        elif opts.update:
            record=manual_update()
        else:
            record=verify_current(ROOT,{name for name,_ in project()},opts.allow_manual)
    except (ValueError,OSError,subprocess.CalledProcessError,KeyError,TypeError) as err:
        sys.exit(str(err))
    if record['mode']=='manual_unverified':
        print('Manual/unverified Web binding: input/output integrity only. Release and CI require --build; local check: --allow-manual.')
    else:
        print('Fresh Web binding matches current sources and both module output inventories.')
    print('Bound',len(record['inputs']['files']),'source files and',len(record['outputs']),'generated files')
    return 0


if __name__=='__main__':
    sys.exit(main())
