#!/usr/bin/env python3
"""Pure matcher regression: no browser, product runtime, provider access or compilation."""
import ast,base64,gzip,hashlib,runpy
from pathlib import Path
root=Path(__file__).resolve().parent
producer=runpy.run_path(str(root/'prepare-input.py'))
wasm=b'\0asm\1\0\0\0';sha=hashlib.sha256(wasm).hexdigest()
enc=lambda b:base64.b64encode(b)
html=lambda b:b"  const wasmGz = Uint8Array.from(atob('"+b+b"'), c => c.charCodeAt(0));\n"
good=html(enc(gzip.compress(wasm,mtime=0)))
assert producer['verified_wasm'](good,sha)==wasm
tests=(
    (b'no embedded marker',sha),
    (html(b'!!!!'),sha),
    (html(enc(b'not gzip')),sha),
    (html(enc(gzip.compress(b'not wasm',mtime=0))),sha),
    (good,'0'*64),
)
for i,(raw,digest) in enumerate(tests):
    try:producer['verified_wasm'](raw,digest)
    except (AssertionError,OSError,ValueError):pass
    else:raise AssertionError(f'invalid input admitted {i}')
def pattern(path):
    node=ast.parse(path.read_text())
    matches=[x.value for x in ast.walk(node)if isinstance(x,ast.Constant) and isinstance(x.value,bytes)and x.value.startswith(b'const wasmGz')]
    assert len(matches)==1
    return matches[0]
# Both matcher consumers must use the identical accepted one-close prefix.
assert pattern(root/'prepare-input.py')==pattern(root/'verify-source.py')==rb"const wasmGz = Uint8Array\.from\(atob\('([A-Za-z0-9+/=]+)'\)"
print('R102_STUDIO_SPLIT_V2_WASM_PREFIX_PASS valid=1 invalid=5 exact_matchers=2')
