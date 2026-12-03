import { writeFile } from 'node:fs/promises';
import { join } from 'node:path';

const host = '127.0.0.1';
const bucket = 'bigcapital';
const quote = (value) => JSON.stringify(String(value));

export async function startGarage({ binary, storage, temporary, keys, port, spawn, command, poll, env }) {
  const rpcPort = port();
  const s3Port = port();
  const adminPort = port();
  const config = join(temporary, 'garage.toml');
  await writeFile(config, [
    `metadata_dir = ${quote(join(storage, 'meta'))}`,
    `data_dir = ${quote(join(storage, 'data'))}`,
    'db_engine = "sqlite"',
    'block_size = 1048576',
    'replication_factor = 1',
    `rpc_bind_addr = "${host}:${rpcPort}"`,
    `rpc_public_addr = "${host}:${rpcPort}"`,
    `rpc_secret = ${quote(keys.garageRpc)}`,
    '[s3_api]',
    's3_region = "garage"',
    `api_bind_addr = "${host}:${s3Port}"`,
    '[admin]',
    `api_bind_addr = "${host}:${adminPort}"`,
    `admin_token = ${quote(keys.garageAdmin)}`,
    '',
  ].join('\n'), { mode: 0o600, flag: 'wx' });
  const base = [binary, '-c', config];
  const service = spawn('garage', [...base, 'server'], { cwd: storage, env });
  const local = (...argv) => command('garage-command', [...base, ...argv], { cwd: storage, env, timeout: 15_000 });
  await poll('Garage RPC', service, () => local('status').then(Boolean));
  const status = await local('status');
  if (status.includes('NO ROLE ASSIGNED')) {
    const id = status.match(/^\s*([a-f0-9]{8,64})[^\n]*NO ROLE ASSIGNED/m)?.[1];
    if (!id) throw new Error('Garage did not report its local node ID');
    await local('layout', 'assign', id, '-z', 'local', '-c', '1G');
    await local('layout', 'apply', '--version', '1');
    await poll('Garage single-node layout', service, () => local('status').then((value) => !value.includes('NO ROLE ASSIGNED')));
  }

  if (!/^GK[a-f0-9]{24}$/i.test(keys.garageAccess) || !/^[a-f0-9]{64}$/i.test(keys.garageSecret)) {
    throw new Error('Garage S3 credentials are malformed');
  }
  if (!await local('key', 'info', keys.garageAccess).then(() => true, () => false)) {
    try {
      await local('key', 'import', '--yes', '-n', bucket, keys.garageAccess, keys.garageSecret);
    } catch (error) {
      throw new Error(String(error.message).replaceAll(keys.garageSecret, '[redacted]'));
    }
  }
  if (!await local('bucket', 'info', bucket).then(() => true, () => false)) await local('bucket', 'create', bucket);
  await local('bucket', 'allow', '--read', '--write', '--owner', bucket, '--key', bucket);
  return {
    S3_REGION: 'garage', S3_BUCKET: bucket, S3_FORCE_PATH_STYLE: 'true',
    S3_ENDPOINT: `http://${host}:${s3Port}`,
    S3_ACCESS_KEY_ID: keys.garageAccess, S3_SECRET_ACCESS_KEY: keys.garageSecret,
    AWS_EC2_METADATA_DISABLED: 'true',
  };
}

