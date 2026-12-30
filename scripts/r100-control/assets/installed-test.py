"""Write only the four exact import/wasm-location substitutions; inverse check."""
import sys
from pathlib import Path
src, dest = map(Path, sys.argv[1:])
b = src.read_bytes()
swaps = {
    b'"../src/index.ts"': b'"@tria-rs/web"',
    b'"../src/gpu.ts"': b'"@tria-rs/web/gpu"',
    b'new URL("../wasm/tria_wasm_bg.wasm", import.meta.url)': b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_bg.wasm"))',
    b'new URL("../wasm/tria_wasm_gpu_bg.wasm", import.meta.url)': b'new URL(import.meta.resolve("@tria-rs/web/wasm/tria_wasm_gpu_bg.wasm"))',
}
result = b
for a, z in swaps.items():
    assert result.count(a) == 1 and result.count(z) == 0
    result = result.replace(a, z)
rev = result
for a, z in swaps.items():
    assert rev.count(z) == 1
    rev = rev.replace(z, a)
assert rev == b
dest.write_bytes(result)
