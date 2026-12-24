// A standalone npm package cannot check the original Rust sources. Check its
// exact generated output inventory and fresh-build marker before packing.
// The repository's web_sources.py and package.py additionally verify sources.
import { createHash } from 'node:crypto';
import { existsSync, lstatSync, readFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';

const root = new URL('./', import.meta.url);
const prefix = 'packages/tria-web/';
const modules = ['tria_wasm', 'tria_wasm_gpu'].flatMap(name =>
  ['.js', '.d.ts', '_bg.wasm', '_bg.wasm.d.ts'].map(suffix => name + suffix));
const expected = [...modules.map(name => 'wasm/' + name), 'LICENSE-MIT', 'LICENSE-APACHE', 'THIRD_PARTY.txt'];
function read(path) {
  const url = new URL(path, root);
  if (!lstatSync(url).isFile()) throw Error('Not a regular Web package file: ' + path);
  return readFileSync(url);
}
function sameSet(actual, expected) {
  const ordered = [...expected].sort();
  return actual.length === ordered.length && [...actual].sort().every((name, i) => name === ordered[i]);
}
try {
  const wasm = new URL('wasm', root);
  if (!lstatSync(wasm).isDirectory()) throw Error('Unsafe Web generated directory');
  if (!sameSet(readdirSync(wasm), [...modules, 'BUILD_BINDING.json', 'SOURCES.sha256']))
    throw Error('Web generated file inventory mismatch');
  const record = JSON.parse(read('wasm/BUILD_BINDING.json'));
  if (record.schema !== 'tria-build-input-binding-v1' || record.kind !== 'web' || record.mode !== 'fresh_build')
    throw Error('Web npm release requires a fresh build binding; run python3 scripts/web_sources.py --build');
  if (!sameSet(Object.keys(record.outputs ?? {}), expected.map(name => prefix + name)))
    throw Error('Web binding output inventory mismatch');
  for (const path of expected) {
    const actual = createHash('sha256').update(read(path)).digest('hex');
    if (actual !== record.outputs[prefix + path]) throw Error('Web artifact checksum mismatch: ' + path);
  }
  const stamped = new Map();
  for (const line of read('wasm/SOURCES.sha256').toString('utf8').trimEnd().split('\n')) {
    const match = /^([a-f0-9]{64})  (.+)$/.exec(line);
    if (!match || stamped.has(match[2])) throw Error('Malformed or duplicate Web source checksum');
    stamped.set(match[2], match[1]);
  }
  if (!record.inputs?.files || !Object.keys(record.inputs.files).length)
    throw Error('Missing Web source binding inventory');
  const combined = {...record.inputs.files, ...record.outputs};
  if (!sameSet([...stamped.keys()], Object.keys(combined)) ||
      Object.entries(combined).some(([path, hash]) => stamped.get(path) !== hash))
    throw Error('Web SOURCES.sha256 differs from the bound inventory');
  const repository = new URL('../../', root);
  const sourceCheck = new URL('scripts/web_sources.py', repository);
  if (existsSync(new URL('Cargo.toml', repository)) && existsSync(sourceCheck)) {
    const python = process.env.PYTHON || (process.platform === 'win32' ? 'python' : 'python3');
    const checked = spawnSync(python, [fileURLToPath(sourceCheck)],
      { cwd: fileURLToPath(repository), stdio: 'inherit' });
    if (checked.error) throw checked.error;
    if (checked.status !== 0) throw Error('Web Rust source binding check failed');
  } else {
    console.log('Web npm binding: 11 generated checksums verified (Rust source check requires repository)');
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
