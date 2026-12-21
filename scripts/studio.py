#!/usr/bin/env python3
"""Create a self-contained local WebGPU and CPU viewer with embedded Rust/Wasm."""
from pathlib import Path
import html, argparse, base64, json, subprocess, tempfile

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / 'apps/studio'
TARGET = 'wasm32-unknown-unknown'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / 'dist/Tria-Studio.html')
    parser.add_argument('--no-build', action='store_true', help='Use current release Wasm')
    options = parser.parse_args()
    manifest = ['--manifest-path', str(APP / 'Cargo.toml'), '--locked']
    if not options.no_build:
        subprocess.run(['cargo','build',*manifest,'--lib','--release','--target', TARGET], check=True)
    target = Path(json.loads(subprocess.check_output(
        ['cargo','metadata',*manifest,'--format-version','1','--no-deps']))['target_directory'])
    wasm = target / TARGET / 'release/tria_studio.wasm'
    with tempfile.TemporaryDirectory() as pkg:
        subprocess.run(['wasm-bindgen','--target','no-modules','--out-dir',pkg,
                        '--out-name','studio',str(wasm)], check=True)
        js = (Path(pkg)/'studio.js').read_text(encoding='utf8')
        data = base64.b64encode((Path(pkg)/'studio_bg.wasm').read_bytes()).decode('ascii')
    template = (APP/'index.html').read_text(encoding='utf8')
    assert template.count('/*GLUE*/') == template.count('__WASM__') == 1
    content = template.replace('/*GLUE*/',js.replace('</script',r'<\/script')).replace('__WASM__',data)
    content=content.replace("__NOTICES__",html.escape((ROOT/"docs/STUDIO-LICENSES.txt").read_text(encoding="utf8")))
    options.output.parent.mkdir(parents=True,exist_ok=True)
    options.output.write_bytes(content.encode('utf8'))
    print(options.output,options.output.stat().st_size,'bytes')


if __name__ == '__main__':
    main()
