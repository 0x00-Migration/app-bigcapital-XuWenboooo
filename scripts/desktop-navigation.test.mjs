import { afterAll, beforeAll, expect, test } from 'bun:test';
import { copyFile, mkdir, mkdtemp, rm, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const document = '<!doctype html><title>Bigcapital readiness entry</title>';
const navigation = { accept: 'text/html,application/xhtml+xml', 'sec-fetch-dest': 'document' };

for (const entry of ['backend', 'backend/backend']) {
  let directory;
  let child;
  let origin;

  beforeAll(async () => {
    directory = await mkdtemp(join(tmpdir(), 'bigcapital-navigation-'));
    await mkdir(join(directory, entry), { recursive: true });
    await mkdir(join(directory, 'backend/payload'));
    await mkdir(join(directory, 'web'));
    await writeFile(join(directory, 'backend/payload/launch.json'), '{}');
    await writeFile(join(directory, 'web/index.html'), document);
    for (const file of ['server.mjs', 'garage.mjs']) {
      await copyFile(new URL('../backend/' + file, import.meta.url), join(directory, entry, file));
    }

    const socket = Bun.serve({ hostname: '127.0.0.1', port: 0, fetch: () => new Response() });
    origin = 'http://127.0.0.1:' + socket.port;
    await socket.stop();
    child = Bun.spawn([process.execPath, join(directory, entry, 'server.mjs')], {
      env: { ...process.env, PORT: new URL(origin).port, ACDE_APP_DATA: '' },
      stdout: 'ignore',
      stderr: 'ignore',
    });

    for (let attempt = 1; attempt <= 100; attempt++) {
      const status = await fetch(origin + '/api/desktop/status')
        .then((response) => response.json()).catch(() => undefined);
      if (status?.state === 'failed') return;
      if (child.exitCode !== null) throw new Error('Bigcapital never started listening');
      await Bun.sleep(25);
    }
    throw new Error('The readiness handler did not report the incomplete fixture');
  });

  afterAll(async () => {
    if (child) {
      child.kill();
      await child.exited;
    }
    if (directory) await rm(directory, { recursive: true });
  });

  test(entry + ' serves reloads through the startup document', async () => {
    for (const route of [
      '/', '/app/bigcapital/index.html', '/auth/login',
      '/financial-reports/profit-loss-sheet?period=current',
      '/invoices', '/invoices/42/edit', '/preferences/general',
      '/auth/reset_password/test.with.periods', '/auth/invite/test.with.periods/accept',
      '/payment/test.with.periods',
    ]) {
      const response = await fetch(origin + route, { headers: navigation });
      expect(response.status, route).toBe(200);
      expect(response.headers.get('content-type')).toBe('text/html; charset=utf-8');
      expect(response.headers.get('cache-control')).toBe('no-store');
      expect(await response.text()).toBe(document);
    }
    const withoutFetchMetadata = await fetch(origin + '/invoices', { headers: { accept: 'text/html' } });
    expect(await withoutFetchMetadata.text()).toBe(document);

    const head = await fetch(origin + '/invoices', { method: 'HEAD', headers: navigation });
    expect(head.status).toBe(200);
    expect(await head.text()).toBe('');
  });

  test(entry + ' keeps readiness failures on API, files and non-document calls', async () => {
    for (const route of ['/api/auth/meta', '/api', '/API/invoices', '/__bigcapital/detail',
      '/assets/chunk.js', '/app/bigcapital/assets/chunk.js', '/public/invoice/42',
      '/socket.io', '/swagger-json', '/invoices/42/export.pdf', '/api/attachments/42']) {
      const response = await fetch(origin + route, { headers: navigation });
      expect(response.status, route).toBe(503);
      expect(await response.text()).not.toBe(document);
    }
    for (const options of [
      { method: 'POST', headers: navigation },
      { headers: { accept: 'application/json' } },
      { headers: { accept: '*/*', 'sec-fetch-dest': 'script' } },
    ]) {
      const response = await fetch(origin + '/invoices', options);
      expect(response.status).toBe(503);
    }
    for (const route of ['/api/desktop/status', '/__bigcapital/status']) {
      const status = await fetch(origin + route, { headers: navigation });
      expect(status.status).toBe(503);
      expect((await status.json()).state).toBe('failed');
    }
  });
}
