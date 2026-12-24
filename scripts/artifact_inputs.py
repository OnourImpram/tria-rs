"""Source-controlled build-input bindings for local Studio and .crate artifacts.

These records detect stale build outputs during packaging. They are not signatures,
remote attestations, or independently trusted proof of who compiled an artifact.
"""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib
import zlib

from verify_bundle import safe

SCHEMA='tria-build-input-binding-v1'
STUDIO_REPORT='dist/Tria-Studio.html.build.json'
CRATE_REPORT='dist/crate-check.json'
STUDIO_CONTRACT={
    'cargo':['build','--locked','--lib','--release','--target','wasm32-unknown-unknown'],
    'bindgen':['--target','no-modules','--no-typescript','--out-name','studio'],
    'gzip':{'compresslevel':9,'mtime':0},
    'max_html_bytes':8*1024*1024,
    'path_remap':'source=/tria, home=/home; append to Cargo selected Rust flags',
}
CRATE_CONTRACT={
    'cargo_package':['package','--locked','--offline','--allow-dirty','--no-verify','--exclude-lockfile'],
    'validation':['extracted-include-inventory','extracted-consumer','tria-doctests','wasm-assets-tests','wgpu-viewer-compile'],
    'local_dependencies':'exact workspace package version; normalize manifests with approved shared includes',
}
CONTRACTS={'studio':STUDIO_CONTRACT,'crates':CRATE_CONTRACT}
COMMON={'Cargo.toml','rust-toolchain.toml','.gitattributes','scripts/package.py','scripts/artifact_inputs.py','scripts/verify_bundle.py'}
STUDIO_REQUIRED=COMMON|{'apps/studio/Cargo.toml','apps/studio/Cargo.lock','apps/studio/index.html',
                         'apps/studio/node_editor.js','docs/STUDIO-LICENSES.txt','scripts/studio.py'}
CRATE_REQUIRED=COMMON|{'Cargo.lock','AGENTS.md','LICENSE-MIT','LICENSE-APACHE','scripts/crate_bundle.py'}
INCLUDE_ANY=re.compile(r'\binclude(?:_bytes|_str)?!\s*\(\s*')
INCLUDE_LITERAL=re.compile(r'\binclude(?:_bytes|_str)?!\s*\(\s*"([^"\n]+)"')
PATH_ATTR=re.compile(r'#\s*\[\s*path\s*=\s*"([^"\n]+)"\s*\]')
DEPENDENCY_TABLES=('dependencies','dev-dependencies','build-dependencies')


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    with path.open('rb') as source:
        return hashlib.file_digest(source,'sha256').hexdigest()


def tracked_path(root,names,path):
    path=path.resolve()
    if not path.is_relative_to(root):
        raise ValueError('Build input outside release tree: '+str(path))
    name=path.relative_to(root).as_posix()
    if name not in names or not path.is_file():
        raise ValueError('Untracked or missing build input: '+name)
    return name


def member_tables(data):
    for key in DEPENDENCY_TABLES:
        yield data.get(key,{})
    for target in data.get('target',{}).values():
        for key in DEPENDENCY_TABLES:
            yield target.get(key,{})


def studio_inputs(root,names):
    """Local Cargo path dependency closure plus referenced compile-time resources."""
    found=set()
    inputs=set(STUDIO_REQUIRED)
    inherited=tomllib.loads((root/'Cargo.toml').read_text(encoding='utf8')).get('workspace',{}).get('dependencies',{})
    pending=['apps/studio/Cargo.toml']
    while pending:
        manifest=pending.pop()
        if manifest in found:
            continue
        found.add(manifest)
        path=root/manifest
        data=tomllib.loads(path.read_text(encoding='utf8'))
        directory=PurePosixPath(manifest).parent
        prefix=directory.as_posix()+'/'
        inputs.add(manifest)
        # Entire source and shader trees include ordinary module resolution,
        # even modules behind cfg/features we do not attempt to evaluate here.
        source_prefixes={prefix+'src/',prefix+'shaders/'}
        lib=data.get('lib',{}).get('path')
        if lib:
            lib_file=tracked_path(root,names,path.parent/lib)
            inputs.add(lib_file)
            source_prefixes.add(PurePosixPath(lib_file).parent.as_posix()+'/')
        for name in names:
            if any(name.startswith(pre) for pre in source_prefixes):
                inputs.add(name)
        build=data.get('package',{}).get('build')
        if build or prefix+'build.rs' in names:
            # A build script may consume other package files. Bind the whole
            # tracked package rather than speculate about arbitrary script IO.
            inputs.update(n for n in names if n.startswith(prefix))
        for table in member_tables(data):
            for name,spec in table.items():
                if not isinstance(spec,dict):
                    continue
                base=path.parent
                if spec.get('workspace'):
                    spec=inherited.get(name,spec)
                    base=root
                if isinstance(spec,dict) and 'path' in spec:
                    pending.append(tracked_path(root,names,base/spec['path']/'Cargo.toml'))
    # Rust literal includes can point outside src/, e.g. shaders, shared GLBs,
    # schema JSON, readme and the agent guide. Walk any included Rust file too.
    todo=sorted(n for n in inputs if n.endswith('.rs'))
    visited=set()
    while todo:
        name=todo.pop()
        if name in visited:
            continue
        visited.add(name)
        path=root/name
        text=path.read_text(encoding='utf8')
        includes=list(INCLUDE_LITERAL.finditer(text))
        if len(includes)!=len(list(INCLUDE_ANY.finditer(text))):
            raise ValueError('Build input scanner needs explicit support for nonliteral include in '+name)
        refs=[m[1] for m in includes]+PATH_ATTR.findall(text)
        for ref in refs:
            included=tracked_path(root,names,path.parent/ref)
            if included not in inputs and included.endswith('.rs'):
                todo.append(included)
            inputs.add(included)
    return inputs


def input_snapshot(root,source_names,kind):
    root=root.resolve()
    names=set(source_names)
    required=STUDIO_REQUIRED if kind=='studio' else CRATE_REQUIRED if kind=='crates' else None
    if required is None:
        raise ValueError('Unknown build binding kind: '+kind)
    missing=required-names
    if missing:
        raise ValueError('Missing tracked build inputs: '+', '.join(sorted(missing)))
    selected=(studio_inputs(root,names) if kind=='studio' else required|{n for n in names if n.startswith('crates/')})
    files={}
    for name in sorted(selected):
        path=root/safe(name)
        if not path.is_file() or path.is_symlink() or path.resolve()!=path:
            raise ValueError('Missing or unsafe build input: '+name)
        files[name]=file_sha(path)
    digest=sha(json.dumps(files,sort_keys=True,separators=(',',':')).encode())
    return {'sha256':digest,'files':files}


def build_options(root,env,kind):
    """Record actual compiler/config options by digest, not raw host-specific values."""
    root=root.resolve()
    home=str(Path.home())
    keys={'RUSTFLAGS','CARGO_ENCODED_RUSTFLAGS','RUSTC','RUSTDOC','RUSTC_WRAPPER','RUSTC_WORKSPACE_WRAPPER',
          'RUSTUP_TOOLCHAIN','CARGO_INCREMENTAL','SOURCE_DATE_EPOCH','CC','CXX','AR','CFLAGS','CXXFLAGS','LDFLAGS'}
    prefixes=('CARGO_PROFILE_','CARGO_TARGET_','CARGO_BUILD_','PKG_CONFIG_','CC_','CFLAGS_','CXX_','CXXFLAGS_','AR_')
    # Output/cache directory names are deliberately not semantic compiler flags.
    exclude={'CARGO_TARGET_DIR','CARGO_BUILD_TARGET_DIR','CARGO_BUILD_BUILD_DIR','CARGO_BUILD_JOBS'}
    flags={}
    for key,value in sorted(env.items()):
        if key not in exclude and (key in keys or key.startswith(prefixes)):
            portable=value.replace(str(root),'<source>').replace(home,'<home>')
            flags[key]=sha(portable.encode())
    configs={}
    cargo_home=Path(env.get('CARGO_HOME',str(Path.home()/'.cargo'))).expanduser()
    locations=[('cargo-home',cargo_home)]+[
        ('source' if i==0 else f'ancestor-{i}',parent/'.cargo')
        for i,parent in enumerate((root,*root.parents))]
    for label,folder in locations:
        for name in ('config','config.toml'):
            path=folder/name
            if path.is_file():
                configs[label+'/'+name]=file_sha(path)
    return {'contract':CONTRACTS[kind],'environment_sha256':flags,'cargo_config_sha256':configs}


def tool_versions(root,env,kind):
    commands={'rustc':[env.get('RUSTC') or env.get('CARGO_BUILD_RUSTC') or 'rustc','-Vv'],'cargo':['cargo','-V']}
    if kind=='studio':
        commands['wasm-bindgen']=['wasm-bindgen','--version']
    versions={name:subprocess.check_output(command,cwd=root,env=env,text=True).strip()
              for name,command in commands.items()}
    versions['python']=sys.version.split()[0]
    if kind=='studio':
        versions['zlib']=zlib.ZLIB_RUNTIME_VERSION
    return versions


def make_binding(kind,inputs,outputs,tools,options,mode='fresh_build'):
    return {'schema':SCHEMA,'kind':kind,'mode':mode,'inputs':inputs,
            'outputs':dict(sorted(outputs.items())),'tools':tools,'options':options}


def verify_binding(root,names,kind,record,outputs):
    """Compare source-controlled input set and actual artifact bytes; no compiler required."""
    if not isinstance(record,dict) or record.get('schema')!=SCHEMA or record.get('kind')!=kind:
        raise ValueError('Missing or unknown '+kind+' build binding schema')
    if record.get('mode')!='fresh_build':
        raise ValueError(kind+' release requires a fresh build binding')
    if not isinstance(record.get('options'),dict) or record['options'].get('contract')!=CONTRACTS[kind]:
        raise ValueError(kind+' build contract changed; regenerate artifacts')
    tools=record.get('tools',{})
    required={'cargo','rustc','python'}|({'wasm-bindgen','zlib'} if kind=='studio' else set())
    if not isinstance(tools,dict) or not all(isinstance(tools.get(k),str) and tools[k] for k in required):
        raise ValueError('Incomplete '+kind+' tool version record')
    for key in ('environment_sha256','cargo_config_sha256'):
        values=record['options'].get(key)
        if not isinstance(values,dict) or not all(isinstance(v,str) and re.fullmatch(r'[a-f0-9]{64}',v) for v in values.values()):
            raise ValueError('Invalid '+kind+' build option digest inventory')
    current=input_snapshot(root,names,kind)
    recorded=record.get('inputs')
    if current!=recorded:
        old=recorded.get('files',{}) if isinstance(recorded,dict) else {}
        if not isinstance(old,dict):
            old={}
        changed=sorted(n for n in set(old)|set(current['files']) if old.get(n)!=current['files'].get(n))
        raise ValueError(kind+' build inputs changed; regenerate artifacts: '+', '.join(changed[:8]))
    actual={name:file_sha(path) for name,path in outputs.items()}
    if actual!=record.get('outputs'):
        raise ValueError(kind+' artifact checksum or inventory changed; regenerate artifacts')
