import { existsSync } from 'node:fs';
import { mkdir, symlink } from 'node:fs/promises';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

type Settings = {
  directory: string;
  stateDirectory: string;
  port?: number;
  flavor?: 'full' | 'chromium';
  documentsOrigin?: string;
  signal?: AbortSignal;
};

function required(path: string) {
  if (!existsSync(path)) throw new Error(`Missing PDF runtime path ${path}`);
  return path;
}

export async function startPdfService(settings: Settings) {
  settings.signal?.throwIfAborted();
  const base = resolve(settings.directory);
  const work = resolve(settings.stateDirectory);
  const flavor = settings.flavor ?? 'full';
  const port = settings.port ?? 0;
  const engine = required(join(base, 'runtime', `gotenberg-${flavor}`));
  required(join(base, 'chromium', 'chrome-linux', 'headless_shell'));
  const officeRoot = join(base, 'office', 'usr');
  const officeProgram = join(officeRoot, 'lib', 'libreoffice', 'program');
  await mkdir(work, { mode: 0o700, recursive: true });
  const temp = join(work, 'tmp');
  await mkdir(temp, { mode: 0o700, recursive: true });
  const data = join(work, 'data');
  const fontsDirectory = join(officeRoot, 'share', 'fonts');
  if (existsSync(fontsDirectory)) {
    await mkdir(data, { mode: 0o700, recursive: true });
    await symlink(fontsDirectory, join(data, 'fonts'), 'dir').catch(error => {
      if (error.code !== 'EEXIST') throw error;
    });
  }

  const env: Record<string, string | undefined> = {
    ...process.env,
    CHROMIUM_BIN_PATH: required(join(base, 'runtime', 'run-chromium')),
    HOME: work,
    TMPDIR: temp,
    XDG_DATA_HOME: data,
    XDG_CACHE_HOME: join(work, 'cache'),
  };
  delete env.FONTCONFIG_FILE;
  if (flavor === 'full') {
    Object.assign(env, {
      LIBREOFFICE_BIN_PATH: required(join(base, 'runtime', 'run-libreoffice')),
      UNOCONVERTER_BIN_PATH: required(join(base, 'runtime', 'run-unoconverter')),
      QPDF_BIN_PATH: required(join(base, 'runtime', 'run-qpdf')),
      PYTHONPATH: [officeProgram, join(officeRoot, 'lib', 'python3', 'dist-packages')].join(':'),
      SAL_USE_VCLPLUGIN: 'svp',
      UNO_PATH: officeProgram,
      URE_BOOTSTRAP: `vnd.sun.star.pathname:${officeProgram}/fundamentalrc`,
      UNO_TYPES: ['types.rdb', 'types/offapi.rdb', 'types/oovbaapi.rdb']
        .map(name => pathToFileURL(join(officeProgram, name)).href).join(' '),
      UNO_SERVICES: ['services.rdb', 'services/services.rdb', 'services/pyuno.rdb']
        .map(name => pathToFileURL(join(officeProgram, name)).href).join(' '),
    });
  }
  // Native helper shells must start with the host's own libraries.
  delete env.LD_LIBRARY_PATH;
  delete env.LD_PRELOAD;
  const allow = ['file:///' + temp.replace(/^\/+/, '').replace(/[.*+?^${}()|[\]\\]/g, '\\$&') + '/'];
  if (settings.documentsOrigin) {
    const documents = new URL(settings.documentsOrigin);
    if (documents.protocol !== 'http:' || documents.hostname !== '127.0.0.1'
        || documents.pathname !== '/' || !documents.port || documents.username || documents.password) {
      throw new Error('PDF documents origin must use a private IPv4 loopback port');
    }
    allow.push(`http://127\\.0\\.0\\.1:${documents.port}/public/pdf/`);
  }

  const argumentsList = [
    engine, `--api-port=${port}`, '--api-timeout=180s', '--chromium-start-timeout=150s', '--chromium-auto-start',
    '--chromium-deny-list=^$', `--chromium-allow-list=^(?:${allow.join('|')})`,
    '--webhook-disable', '--log-format=json', '--gotenberg-graceful-shutdown-duration=2s',
  ];
  if (flavor === 'full') argumentsList.push('--libreoffice-start-timeout=60s');
  if (process.env.BIGCAPITAL_PDF_DEBUG === '1') argumentsList.push('--log-level=debug');
  settings.signal?.throwIfAborted();
  const child = Bun.spawn(argumentsList, { cwd: work, env, stdout: 'pipe', stderr: 'inherit' });
  const indicator = 'BIGCAPITAL_GOTENBERG_URL=';
  let address: string | undefined;
  let tail = '';
  const streaming = (async () => {
    const reader = child.stdout.pipeThrough(new TextDecoderStream()).getReader();
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      process.stdout.write(value);
      tail += value;
      const lines = tail.split('\n');
      tail = lines.pop() ?? '';
      for (const line of lines) {
        if (line.startsWith(indicator)) address = line.slice(indicator.length).trim();
      }
    }
  })();
  let stopping: Promise<void> | undefined;
  function stop() {
    stopping ??= (async () => {
      if (child.exitCode === null) {
        child.kill('SIGTERM');
        const orderly = await Promise.race([
          child.exited.then(() => true),
          Bun.sleep(2600).then(() => false),
        ]);
        if (!orderly && child.exitCode === null) child.kill('SIGKILL');
      }
      await child.exited;
      await streaming;
    })();
    return stopping;
  }
  const onAbort = () => void stop().catch(error => console.error('Failed to stop Gotenberg', error));
  settings.signal?.addEventListener('abort', onAbort, { once: true });
  void child.exited.then(() => settings.signal?.removeEventListener('abort', onAbort));
  if (settings.signal?.aborted) onAbort();
  try {
    const startDeadline = performance.now() + 210_000;
    while (performance.now() < startDeadline) {
      settings.signal?.throwIfAborted();
      if (child.exitCode !== null) throw new Error(`Gotenberg exited with code ${child.exitCode}`);
      if (address) {
        const url = new URL(address);
        if (url.protocol !== 'http:' || url.hostname !== '127.0.0.1' || !url.port) {
          throw new Error('Unexpected PDF service address');
        }
        const timeout = AbortSignal.timeout(1200);
        const signal = settings.signal ? AbortSignal.any([timeout, settings.signal]) : timeout;
        const health = await fetch(new URL('/health', url), { signal }).catch(() => undefined);
        settings.signal?.throwIfAborted();
        if (health?.ok) return { url: url.origin, stop, exited: child.exited };
      }
      await Bun.sleep(500);
    }
    throw new Error('Gotenberg did not report health before the startup deadline');
  } catch (error) {
    await stop();
    throw error;
  }
}

if (import.meta.main) {
  const [directory, stateDirectory, port, flavor, documentsOrigin] = Bun.argv.slice(2);
  if (!directory || !stateDirectory || (flavor && flavor !== 'full' && flavor !== 'chromium')) {
    throw new Error('Usage: bun start-pdf.ts RUNTIME STATE [PORT] [full|chromium] [DOCUMENTS_ORIGIN]');
  }
  const service = await startPdfService({ directory, stateDirectory, port: port ? Number(port) : 0,
    flavor: flavor as 'full' | 'chromium' | undefined, documentsOrigin });
  console.log(`PDF_SERVICE_READY=${service.url}`);
  process.once('SIGTERM', () => void service.stop());
  process.once('SIGINT', () => void service.stop());
  process.exitCode = await service.exited;
}
