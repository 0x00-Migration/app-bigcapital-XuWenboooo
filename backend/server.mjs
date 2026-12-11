import { createHash, randomBytes } from 'node:crypto';
import { constants, createReadStream, existsSync } from 'node:fs';
import { access, mkdir, mkdtemp, open, readFile, rename, rm, stat, writeFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { isAbsolute, join, relative, resolve, sep } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { dlopen, FFIType, ptr } from 'bun:ffi';
import { startGarage } from './garage.mjs';

// The two official SDKs emit backend/server.js and backend/backend/server.js respectively.
const entryDirectory = fileURLToPath(new URL('.', import.meta.url));
const here = existsSync(join(entryDirectory, 'payload', 'launch.json')) ? entryDirectory : resolve(entryDirectory, '..');
const payload = join(here, 'payload');
const webRoot = resolve(here, '../web');
const dataRoot = process.env.ACDE_APP_DATA;
const data = dataRoot && join(dataRoot, 'bigcapital');
const loopback = '127.0.0.1';
const common = { ...process.env };
const instance = randomBytes(12).toString('hex');
const children = new Map();
const selectedPorts = new Set();
const libc = dlopen('libc.so.6', {
  flock: { args: [FFIType.i32, FFIType.i32], returns: FFIType.i32 },
  socket: { args: [FFIType.i32, FFIType.i32, FFIType.i32], returns: FFIType.i32 },
  bind: { args: [FFIType.i32, FFIType.ptr, FFIType.u32], returns: FFIType.i32 },
  getsockname: { args: [FFIType.i32, FFIType.ptr, FFIType.ptr], returns: FFIType.i32 },
  close: { args: [FFIType.i32], returns: FFIType.i32 },
}).symbols;
let databaseLock;
let socketDirectory;
let pdfService;
let pdfStarting;
let pdfExit;
const pdfAbort = new AbortController();
let state = 'starting';
let startupPhase = 'Checking application files…';
let bootError;
let stopping;
let nestOrigin;
let systemMigrations;
let coldStart;
const deadline = 120_000;

function expect(condition, message) {
  if (!condition) throw new Error(message);
}

function wasStopped() {
  if (stopping) throw new Error('Desktop runtime is stopping');
}

function inPayload(path) {
  expect(typeof path === 'string' && !isAbsolute(path), 'Expected relative payload path');
  const result = resolve(payload, path);
  expect(relative(payload, result) !== '..' && !relative(payload, result).startsWith('..' + sep),
    'Payload path escapes release tree');
  return result;
}

async function sha256(file) {
  const hash = createHash('sha256');
  for await (const block of createReadStream(file)) hash.update(block);
  return hash.digest('hex');
}

async function loadPayload() {
  const manifest = JSON.parse(await readFile(join(payload, 'launch.json'), 'utf8'));
  expect(manifest.schemaVersion === 1 && manifest.complete === true, 'Complete Bigcapital release manifest required');
  expect(manifest.platform === 'linux-x64', 'The payload architecture does not match the app');
  for (const [path, digest] of Object.entries(manifest.requiredSha256)) {
    expect(/^[a-f0-9]{64}$/.test(digest) && await sha256(inPayload(path)) === digest, `Release resource did not verify: ${path}`);
  }
  return manifest;
}

function registerProcess(name, child) {
  children.set(name, child);
  void child.exited.then((code) => {
    children.delete(name);
    if (state === 'ready' && !stopping) {
      bootError = `${name} exited with status ${code}`;
      console.error(bootError);
      void stop('failed');
    }
  });
  return child;
}

function spawn(name, argv, options = {}) {
  return registerProcess(name, Bun.spawn(argv, { stdin: 'ignore', stdout: 'inherit', stderr: 'inherit', ...options }));
}

async function command(name, argv, { input, timeout = deadline, idleTimeout, observeProgress, ...options } = {}) {
  const child = spawn(name, argv, { stdout: 'pipe', stderr: 'pipe', ...options, stdin: input === undefined ? 'ignore' : 'pipe' });
  if (input !== undefined) {
    child.stdin.write(input);
    await child.stdin.end();
  }
  const stdout = new Response(child.stdout).text();
  const stderr = new Response(child.stderr).text();
  let timeoutReason;
  let force;
  function terminate(reason) {
    if (timeoutReason) return;
    timeoutReason = reason;
    child.kill('SIGTERM');
    force = setTimeout(() => child.kill('SIGKILL'), 2000);
  }
  const timer = setTimeout(() => terminate(`exceeded ${timeout / 1000}s`), timeout);
  const stopWatching = idleTimeout ? watchFirstInitialization(child, idleTimeout, terminate) : undefined;
  const stopObserving = observeProgress?.(terminate);
  const [code, out, error] = await Promise.all([child.exited, stdout, stderr]).finally(() => {
    clearTimeout(timer);
    clearTimeout(force);
    stopWatching?.();
    stopObserving?.();
  });
  if (timeoutReason) throw new Error(`${name} ${timeoutReason}: ${error.slice(-2000)}`);
  if (code !== 0) throw new Error(`${name} exited with status ${code}: ${error.slice(-2000)}`);
  return out;
}

// New MySQL system tables can take several minutes on a busy removable drive. Read the
// ordinary child's I/O counters to distinguish continuing database work from an idle process.
function watchFirstInitialization(child, idleTimeout, terminate) {
  let closed = false;
  let timer;
  let previous;
  let lastChange = Date.now();
  async function sample() {
    const report = await readFile(`/proc/${child.pid}/io`, 'utf8').catch(() => '');
    if (closed) return;
    const counters = report.match(/^(?:rchar|wchar|read_bytes|write_bytes): \d+$/gm);
    if (counters?.length === 4) {
      const current = counters.join(' ');
      if (current !== previous) {
        previous = current;
        lastChange = Date.now();
        const bytes = Number(report.match(/^write_bytes: (\d+)$/m)[1]);
        startupPhase = `Initializing the local MySQL database… ${Math.floor(bytes / 1048576)} MiB written.`;
      } else if (Date.now() - lastChange >= idleTimeout) {
        terminate(`made no read/write progress for ${idleTimeout / 1000}s`);
        return;
      }
    }
    timer = setTimeout(sample, 15_000);
  }
  timer = setTimeout(sample, 15_000);
  return () => { closed = true; clearTimeout(timer); };
}

function watchAccountingMigrations(readCount, terminate) {
  const idleLimit = 360_000;
  let lastCount = 0;
  let lastProgress = performance.now();
  let closed = false;
  let timer;
  async function sample() {
    const observed = (await readCount().catch(() => '')).trim();
    if (closed) return;
    if (/^\d+$/.test(observed)) {
      const count = Number(observed);
      if (count > lastCount) {
        lastCount = count;
        lastProgress = performance.now();
      }
      startupPhase = `Applying migrations to the accounting database… ${count} applied.`;
    }
    if (performance.now() - lastProgress >= idleLimit) {
      terminate('made no new migration progress for 360s');
      return;
    }
    timer = setTimeout(sample, 15_000);
  }
  timer = setTimeout(sample, 15_000);
  return () => {
    closed = true;
    clearTimeout(timer);
  };
}

async function poll(name, live, test, timeout = deadline, retryMs = 250) {
  const end = Date.now() + timeout;
  while (Date.now() < end) {
    wasStopped();
    if (live && live.exitCode !== null) throw new Error(`${name} exited before readiness`);
    if (await test().catch(() => false)) return;
    await Bun.sleep(retryMs);
  }
  throw new Error(`${name} did not become ready`);
}

function port() {
  // The acde backend wrapper projects Bun listeners onto the app's gateway.
  // The native child services need actual loopback ports in the guest kernel.
  for (let attempt = 0; attempt < 16; attempt++) {
    const fd = libc.socket(2, 1 | 0x80000, 0); // AF_INET, SOCK_STREAM | SOCK_CLOEXEC
    expect(fd >= 0, 'Could not create a native loopback socket');
    try {
      const address = Buffer.alloc(16);
      address.writeUInt16LE(2, 0); // sockaddr_in.sin_family
      address[4] = 127;
      address[7] = 1;
      const size = new Uint32Array([address.byteLength]);
      expect(libc.bind(fd, ptr(address), address.byteLength) === 0
        && libc.getsockname(fd, ptr(address), ptr(size)) === 0, 'Could not select a native loopback port');
      const value = address.readUInt16BE(2);
      expect(value > 0, 'Native socket returned a zero port');
      if (!selectedPorts.has(value)) {
        selectedPorts.add(value);
        return value;
      }
    } finally {
      libc.close(fd);
    }
  }
  throw new Error('The kernel did not allocate a separate loopback port');
}

async function privateDir(path) {
  await mkdir(path, { recursive: true, mode: 0o700 });
  const info = await stat(path);
  expect(info.isDirectory() && info.uid === process.getuid() && (info.mode & 0o077) === 0, `Expected current-user private directory: ${path}`);
  return path;
}

async function getSecrets() {
  const file = join(data, 'runtime-secrets.json');
  try {
    const keys = JSON.parse(await readFile(file, 'utf8'));
    const info = await stat(file);
    expect(info.uid === process.getuid() && (info.mode & 0o077) === 0, 'Runtime secrets must be private');
    expect(['jwt', 'mysql', 'redis', 'garageRpc', 'garageAdmin', 'garageSecret'].every((key) => /^[a-f0-9]{64,96}$/.test(keys[key]))
      && /^GK[a-f0-9]{24}$/.test(keys.garageAccess),
      'Runtime secrets are malformed');
    return keys;
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
    const hex = (size = 32) => randomBytes(size).toString('hex');
    const keys = { jwt: hex(48), mysql: hex(), redis: hex(), garageRpc: hex(), garageAdmin: hex(),
      garageAccess: 'GK' + hex(12), garageSecret: hex() };
    await writeFile(file, JSON.stringify(keys) + '\n', { mode: 0o600, flag: 'wx' });
    return keys;
  }
}

async function stopProcess(child, grace = 10_000) {
  if (child.exitCode !== null) return;
  child.kill('SIGTERM');
  const exited = await Promise.race([child.exited.then(() => true), Bun.sleep(grace).then(() => false)]);
  if (!exited) child.kill('SIGKILL');
  await child.exited;
}

function stop(finalState = 'stopped') {
  if (stopping) return stopping;
  state = 'stopping';
  stopping = (async () => {
    try {
      const nest = children.get('nest');
      if (nest) await stopProcess(nest, 5000);
      pdfAbort.abort();
      if (pdfService) await pdfService.stop();
      else if (pdfStarting) await Promise.race([pdfStarting.catch(() => {}), Bun.sleep(8000)]);
      await Promise.all([...children.values()].map((child) => stopProcess(child)));
    } finally {
      try {
        if (socketDirectory) await rm(socketDirectory, { recursive: true, force: true });
      } finally {
        await databaseLock?.close();
        state = finalState;
        console.info(JSON.stringify({ event: 'bigcapital.services.stopped', state, pid: process.pid }));
      }
    }
  })();
  return stopping;
}

async function launch() {
  expect(process.platform === 'linux' && process.arch === 'x64' && process.getuid() !== 0,
    'Bigcapital desktop must launch as an ordinary Linux x86_64 user');
  expect(dataRoot && isAbsolute(dataRoot), 'Dopame did not set ACDE_APP_DATA');
  const manifest = await loadPayload();
  await privateDir(data);
  databaseLock = await open(join(data, 'supervisor.lock'), 'a+', 0o600);
  expect(libc.flock(databaseLock.fd, 2 | 4) === 0, 'Bigcapital data are already in use');
  const keys = await getSecrets();
  const dbState = await privateDir(join(data, 'mysql'));
  const redisState = await privateDir(join(data, 'redis'));
  const objects = await privateDir(join(data, 'objects'));
  const files = await privateDir(join(data, 'files'));
  const temporary = await privateDir(join(data, 'tmp'));
  const mysqlBase = inPayload(manifest.mysql.root);
  const mysqld = inPayload(manifest.mysql.server);
  const mysql = inPayload(manifest.mysql.client);
  const mysqlLibs = manifest.mysql.libraries ? inPayload(manifest.mysql.libraries) : join(mysqlBase, 'lib/x86_64-linux-gnu');
  const mysqlLoader = manifest.mysql.loader ? [inPayload(manifest.mysql.loader), '--library-path', mysqlLibs] : [];
  const redisServer = inPayload(manifest.redis.server);
  const redisCli = inPayload(manifest.redis.client);
  const redisLibraries = inPayload(manifest.redis.libraries);
  const redisLoader = manifest.mysql.loader
    ? [inPayload(manifest.mysql.loader), '--library-path', [redisLibraries, mysqlLibs].join(':')]
    : [];
  const mysqlEnv = { ...common, MYSQL_PWD: '', TMPDIR: temporary, LD_LIBRARY_PATH: mysqlLibs, MALLOC_ARENA_MAX: '2' };
  const mysqlArgs = ['--no-defaults', `--basedir=${mysqlBase}`, '--lower-case-table-names=1',
    '--innodb-buffer-pool-size=48M', '--innodb-redo-log-capacity=32M', '--secure-file-priv=NULL',
    '--performance-schema=OFF', '--table-open-cache=256', '--table-definition-cache=400',
    '--max-connections=32', '--thread-cache-size=4',
    '--default-authentication-plugin=mysql_native_password', '--skip-log-bin'];
  const socketRoot = process.env.ACDE_APP_SOCKETS;
  socketDirectory = await mkdtemp(join(socketRoot && Buffer.byteLength(socketRoot) < 72 ? socketRoot : tmpdir(), 'bigcapital-db-'));
  const mysqlSocket = join(socketDirectory, 'mysql.sock');
  expect(Buffer.byteLength(mysqlSocket) < 104, 'The private socket directory is too long');

  const catalog = join(dbState, 'catalog');
  const initialized = await access(join(catalog, 'mysql'), constants.R_OK).then(() => true, (error) => {
    if (error.code === 'ENOENT') return false;
    throw error;
  });
  coldStart = !initialized;
  if (!initialized) {
    startupPhase = 'Initializing the local MySQL database for the first time…';
    const staging = await mkdtemp(join(dbState, 'initializing-'));
    try {
      await command('mysql-initialize', [...mysqlLoader, mysqld, ...mysqlArgs, `--datadir=${staging}`, '--initialize-insecure'],
        { cwd: dbState, env: mysqlEnv, timeout: 2_700_000, idleTimeout: 600_000 });
      wasStopped();
      await rename(staging, catalog);
    } finally {
      await rm(staging, { recursive: true, force: true });
    }
  }

  startupPhase = 'Starting the database and local services…';
  const sqlPort = port();
  const redisPort = port();
  const nestPort = port();
  console.info(JSON.stringify({ event: 'bigcapital.loopback.selected', sqlPort, redisPort, nestPort }));
  wasStopped();
  const database = spawn('mysql', [...mysqlLoader, mysqld, ...mysqlArgs, `--datadir=${catalog}`, `--bind-address=${loopback}`,
    '--mysqlx=OFF', `--port=${sqlPort}`, `--socket=${mysqlSocket}`, `--pid-file=${join(socketDirectory, 'mysql.pid')}`,
    '--skip-name-resolve', '--default-time-zone=+00:00'], { cwd: dbState, env: mysqlEnv });
  const redisEnv = { ...common, TMPDIR: temporary, REDISCLI_AUTH: keys.redis,
    LD_LIBRARY_PATH: redisLibraries };
  const redisConfiguration = join(socketDirectory, 'redis.conf');
  await writeFile(redisConfiguration, `bind ${loopback}\nport ${redisPort}\nprotected-mode yes\nappendonly yes\nrequirepass ${keys.redis}\n`,
    { mode: 0o600, flag: 'wx' });
  const redis = spawn('redis', [...redisLoader, redisServer, redisConfiguration], { cwd: redisState, env: redisEnv });
  const dbRoot = [...mysqlLoader, mysql, '--no-defaults', '--user=root', `--socket=${mysqlSocket}`];
  const mysqlStarted = performance.now();
  let lastMysqlProbeError;
  const mysqlReady = poll('MySQL', database, async () => {
    const elapsed = Math.floor((performance.now() - mysqlStarted) / 1000);
    startupPhase = `Waiting for the local MySQL service… ${elapsed} s elapsed.`;
    try {
      const value = await command('mysql-probe', [...dbRoot, '-NBe', 'SELECT 1'],
        { env: mysqlEnv, timeout: 8000 });
      if (value.trim() === '1') {
        console.info(JSON.stringify({ event: 'bigcapital.mysql.ready', elapsedSeconds: elapsed }));
        return true;
      }
      lastMysqlProbeError = 'MySQL returned an unexpected readiness value.';
    } catch (error) {
      lastMysqlProbeError = String(error.message).slice(0, 600);
    }
    return false;
  }, 480_000, 1000).catch((error) => {
    console.error(JSON.stringify({ event: 'bigcapital.mysql.readiness_failed',
      elapsedSeconds: Math.floor((performance.now() - mysqlStarted) / 1000),
      reason: error.message, lastProbeError: lastMysqlProbeError }));
    throw error;
  });
  await Promise.all([
    mysqlReady,
    poll('Redis', redis, () => command('redis-probe', [...redisLoader, redisCli, '-h', loopback, '-p', String(redisPort), 'PING'],
      { env: redisEnv, timeout: 2000 }).then((line) => line.trim() === 'PONG')),
  ]);
  const provisioning = [
    'CREATE DATABASE IF NOT EXISTS `bigcapital_system` CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;',
    `CREATE USER IF NOT EXISTS 'bigcapital'@'${loopback}' IDENTIFIED WITH mysql_native_password BY '${keys.mysql}';`,
    `GRANT ALL PRIVILEGES ON \`bigcapital_system\`.* TO 'bigcapital'@'${loopback}';`,
    `GRANT ALL PRIVILEGES ON \`bigcapital\\_tenant\\_%\`.* TO 'bigcapital'@'${loopback}';`,
  ].join('\n');
  try {
    await command('mysql-provision', dbRoot, { env: mysqlEnv, input: provisioning });
  } catch (error) {
    throw new Error(String(error.message).replaceAll(keys.mysql, '[redacted]'));
  }

  const nest = inPayload(manifest.nest.root);
  nestOrigin = `http://${loopback}:${nestPort}`;
  const s3 = await startGarage({ binary: inPayload(manifest.garage.server), storage: objects, temporary: socketDirectory,
    keys, port, spawn, command, poll, env: { ...common, TMPDIR: temporary } });
  const pdfRoot = inPayload(manifest.pdf.root);
  const { startPdfService } = await import(pathToFileURL(inPayload(manifest.pdf.launcher)).href);
  pdfStarting = startPdfService({ directory: pdfRoot, stateDirectory: join(data, 'pdf'), port: 0,
    flavor: 'full', signal: pdfAbort.signal });
  pdfService = await pdfStarting;
  if (stopping) {
    await pdfService.stop();
    return;
  }
  void pdfService.exited.then((code) => {
    pdfExit = code;
    if (!stopping && state === 'ready') {
      bootError = `Gotenberg exited with status ${code}`;
      void stop('failed');
    }
  });
  wasStopped();
  const nestEnv = {
    ...common, ...s3,
    NODE_ENV: 'production', PORT: String(nestPort), BIGCAPITAL_BIND_HOST: loopback,
    BASE_URL: 'http://acde.local', BIGCAPITAL_WEB_DIST: webRoot,
    APP_JWT_SECRET: keys.jwt, DB_HOST: loopback, DB_PORT: String(sqlPort),
    DB_USER: 'bigcapital', DB_PASSWORD: keys.mysql, DB_CHARSET: 'utf8mb4',
    SYSTEM_DB_NAME: 'bigcapital_system', TENANT_DB_NAME_PERFIX: 'bigcapital_tenant_',
    REDIS_HOST: loopback, REDIS_PORT: String(redisPort), REDIS_PASSWORD: keys.redis,
    QUEUE_HOST: loopback, QUEUE_PORT: String(redisPort),
    GOTENBERG_URL: pdfService.url, GOTENBERG_DOCS_URL: `${nestOrigin}/public/`,
    SYSTEM_DB_MIGRATION_DIR: './dist/database/system/migrations',
    SYSTEM_DB_SEEDS_DIR: './dist/database/system/seeds',
    SIGNUP_EMAIL_CONFIRMATION: 'false', SIGNUP_DISABLED: 'false', CLICKHOUSE_ENABLED: 'false',
    AI_ASSISTANT_ENABLED: 'false', OPEN_EXCHANGE_RATE_APP_ID: '', BIGCAPITAL_DATA_DIR: files, TMPDIR: temporary,
  };
  const readMigrationCount = () => command('mysql-migration-count', [...dbRoot, '-NBe',
    'SELECT COUNT(*) FROM bigcapital_system.knex_migrations'], { env: mysqlEnv, timeout: 10_000 });
  startupPhase = 'Applying the accounting database migrations…';
  const migrations = await command('bigcapital-migrations',
    [process.execPath, '--smol', inPayload(manifest.nest.cli), 'system:migrate:latest'],
    { cwd: nest, env: nestEnv, timeout: 2_700_000,
      observeProgress: (terminate) => watchAccountingMigrations(readMigrationCount, terminate) });
  const applied = await readMigrationCount();
  expect(/^\d+$/.test(applied.trim()), 'MySQL migration ledger did not return a count');
  systemMigrations = Number(applied.trim());
  console.info(JSON.stringify({ event: 'bigcapital.migrations.completed', bytes: Buffer.byteLength(migrations),
    coldStart, systemMigrations, sha256: createHash('sha256').update(migrations).digest('hex') }));
  wasStopped();
  startupPhase = 'Opening the accounting application…';
  const server = spawn('nest', [process.execPath, '--smol', inPayload(manifest.nest.server)], { cwd: nest, env: nestEnv });
  await poll('Bigcapital Nest', server, async () =>
    (await fetch(nestOrigin + '/api/auth/meta', { signal: AbortSignal.timeout(1500) })).ok);
  expect(database.exitCode === null && redis.exitCode === null && pdfExit === undefined,
    'A native dependency exited during startup');
  state = 'ready';
  console.info(JSON.stringify({ event: 'bigcapital.services.ready', pid: process.pid, uid: process.getuid(),
    versions: manifest.versions, nest: nestPort, mysql: sqlPort, redis: redisPort, pdf: new URL(pdfService.url).port }));
}

process.once('SIGINT', () => void stop().finally(() => process.exit(0)));
process.once('SIGTERM', () => void stop().finally(() => process.exit(0)));

void launch().catch(async (error) => {
  if (stopping) return;
  bootError = String(error?.message || error);
  console.error('Bigcapital services could not start:', bootError);
  await stop('failed');
});

const hopHeaders = ['connection', 'keep-alive', 'proxy-authenticate', 'proxy-authorization', 'te',
  'trailers', 'transfer-encoding', 'upgrade'];
const nonPageRoute = /^\/(?:__bigcapital|api|assets|favicons|public|socket(?:\.io)?|swagger(?:-json|-yaml)?|vendor)(?:\/|$)/i;

function isAppDocument(request, pathname) {
  if (!['GET', 'HEAD'].includes(request.method) || nonPageRoute.test(pathname)) return false;
  // The mounted index is a document too. Other file requests belong to the static host or Nest.
  if (pathname === '/app/bigcapital/index.html') return true;
  // Password reset and payment links can carry opaque IDs in the last segment.
  const opaqueId = /^\/(?:auth\/reset_password|payment)\/[^/]+\/?$/i.test(pathname);
  if (/\.[^/]+\/?$/.test(pathname) && !opaqueId) return false;

  const destination = request.headers.get('sec-fetch-dest');
  if (destination && destination !== 'empty') return ['document', 'iframe', 'frame'].includes(destination);
  const accept = request.headers.get('accept');
  return !accept || accept.split(',').some((item) => /^(?:text\/(?:html|\*)|\*\/\*)(?:\s*;|$)/i.test(item.trim()));
}

async function proxy(request) {
  const incoming = new URL(request.url);
  if (incoming.pathname === '/__bigcapital/status' || incoming.pathname === '/api/desktop/status') {
    return Response.json({ state, instance, systemMigrations, coldStart,
      ...(state === 'starting' ? { phase: startupPhase } : {}),
      ...(bootError ? { detail: 'See the application backend log.' } : {}) },
      { status: state === 'ready' ? 200 : 503, headers: { 'cache-control': 'no-store' } });
  }
  // A WebView reload can arrive at a route such as /invoices while Dopame starts
  // a new backend. Serve the same entry that waits for readiness on a cold open.
  if (isAppDocument(request, incoming.pathname)) {
    return new Response(request.method === 'HEAD' ? null : Bun.file(join(webRoot, 'index.html')), {
      headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' },
    });
  }
  if (state !== 'ready') return new Response('Bigcapital services are not ready.', { status: 503 });
  const headers = new Headers(request.headers);
  hopHeaders.forEach((name) => headers.delete(name));
  headers.delete('host');
  try {
    const response = await fetch(nestOrigin + incoming.pathname + incoming.search, {
      method: request.method,
      headers,
      body: ['GET', 'HEAD'].includes(request.method) ? undefined : request.body,
      redirect: 'manual',
      signal: request.signal,
    });
    const replyHeaders = new Headers(response.headers);
    hopHeaders.forEach((name) => replyHeaders.delete(name));
    // Bun decodes compressed responses. Let the outer runtime determine its own transfer framing.
    replyHeaders.delete('content-encoding');
    replyHeaders.delete('content-length');
    const location = replyHeaders.get('location');
    if (location?.startsWith(nestOrigin + '/')) replyHeaders.set('location', location.slice(nestOrigin.length));
    return new Response(response.body, { status: response.status, headers: replyHeaders });
  } catch (error) {
    if (!request.signal.aborted) console.error('Bigcapital request to local Nest failed:', error.message);
    return new Response('Local Bigcapital service unavailable.', { status: 502 });
  }
}

Bun.serve({
  port: Number(process.env.PORT || 3000),
  // A rendered invoice may take longer than the default Bun socket idle window.
  idleTimeout: 90,
  fetch: proxy,
});
