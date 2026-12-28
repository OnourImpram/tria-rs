import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, rmSync, symlinkSync, writeFileSync } from 'node:fs';
import { request } from 'node:http';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { serve } from './serve.mjs';

test('the server hands out the files of its folder and nothing beside it', async (t) => {
  const top = mkdtempSync(join(tmpdir(), 'serve-')), dist = join(top, 'dist');
  t.after(() => rmSync(top, { recursive: true }));
  mkdirSync(join(dist, 'sub'), { recursive: true });
  mkdirSync(join(top, 'dist-other'));
  for (const name of ['secret', 'dist/index.html', 'dist/sub/a.js', 'dist-other/b.js']) writeFileSync(join(top, name), name);
  symlinkSync(join(top, 'secret'), join(dist, 'link'));
  symlinkSync(top, join(dist, 'up'));
  symlinkSync(join(dist, 'sub/a.js'), join(dist, 'inside.js'));
  const { home, close } = await serve(path => [dist, '.' + (path === '/' ? '/index.html' : path)]);
  t.after(close);
  // As it stands, which `fetch` would clean up.
  const get = path => new Promise((done, failed) => {
    const { hostname, port } = new URL(home);
    request({ hostname, port, path }, response => {
      let body = '';
      response.on('data', part => { body += part; }).on('end', () => done([response.statusCode, body]));
    }).on('error', failed).end();
  });
  for (const [path, body] of [['/', 'dist/index.html'], ['/sub/a.js?x=1', 'dist/sub/a.js'], ['/inside.js', 'dist/sub/a.js'], ['/none', '<p>']]) assert.deepEqual(await get(path), [200, body], path);
  for (const path of ['/link', '/up/secret', '/../secret', '/%2e%2e/secret', '/..%2fsecret', '/%2e%2e%2fdist-other%2fb.js', '/sub', '/missing', '/%00', '/' + encodeURIComponent(join(top, 'secret'))]) assert.deepEqual(await get(path), [404, ''], path);
  assert.deepEqual(await get('/%zz'), [400, '']);
});
