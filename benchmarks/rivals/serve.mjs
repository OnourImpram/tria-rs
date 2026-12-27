// The files of a benchmark for a browser on this machine, and no others.
import { createServer } from 'node:http';
import { readFileSync, realpathSync, statSync } from 'node:fs';
import { extname, resolve, sep } from 'node:path';

const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript', '.wasm': 'application/wasm', '.glb': 'model/gltf-binary' };
// Only an isolated page gets a clock of 5 microseconds. Any other has to do with 100.
const ISOLATED = { 'Cross-Origin-Opener-Policy': 'same-origin', 'Cross-Origin-Embedder-Policy': 'require-corp', 'Cross-Origin-Resource-Policy': 'same-origin' };

/** The file `name` below `root`, or null where it is none, or a link leads out of the folder. */
export function fileBelow(root, name) {
  try {
    const top = realpathSync(root), path = realpathSync(resolve(top, name));
    return path.startsWith(top + sep) && statSync(path).isFile() ? path : null;
  } catch { return null; }
}

/**
 * Serves `/none`, an empty page, and what `folderOf(path)` gives as a folder and a name in it. `send` may
 * take a body over, by returning true. Resolves with the address of the server and a function that ends it.
 */
export async function serve(folderOf, send = () => false) {
  const server = createServer((request, response) => {
    let path;
    try { path = decodeURIComponent(new URL(request.url, 'http://x').pathname); } catch { return response.writeHead(400).end(); }
    if (path === '/favicon.ico') return response.writeHead(204).end();
    // A browser with a window refuses to stay on a page that is not there.
    if (path === '/none') return response.writeHead(200, { 'Content-Type': 'text/html' }).end('<p>');
    const [root, name] = folderOf(path) ?? [], file = root === undefined ? null : fileBelow(root, name);
    if (!file) return response.writeHead(404).end();
    const body = readFileSync(file);
    response.writeHead(200, { ...ISOLATED, 'Content-Type': TYPES[extname(file)] ?? 'application/octet-stream' });
    if (!send(file, body, response)) response.end(body);
  });
  await new Promise(done => server.listen(0, '127.0.0.1', done));
  return { home: `http://127.0.0.1:${server.address().port}`, close: () => server.close() };
}
