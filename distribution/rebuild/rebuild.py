#!/usr/bin/env python3
"""Rebuild the Bigcapital Dopame archive from its corresponding source and locked inputs."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shlex
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
from urllib.parse import urlparse
import zlib


HERE = Path(__file__).resolve().parent
MODULE_METADATA = 'node_modules/.modules.yaml'
SERVER_ENTRY = ('dist/main.js', 'dist/cli.js')
SHARED_PACKAGES = {
    'utils': 'bigcapital-utils', 'pdf-templates': 'pdf-templates',
    'email-components': 'email-components', 'sdk-ts': 'sdk-ts',
}


class RebuildError(Exception):
    pass


def require(condition, reason):
    if not condition:
        raise RebuildError(reason)


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def relative(path):
    result = PurePosixPath(path)
    require(path and result.parts and not result.is_absolute() and '..' not in result.parts,
            f'Unsafe relative handoff path: {path!r}')
    return result


def locked_path(root, name):
    path = root / relative(name)
    require(path.resolve().is_relative_to(root), f'Handoff path leaves the input directory: {name}')
    return path


def check_file(path, expected, label):
    require(path.is_file(), f'{label}: missing {path}')
    if 'bytes' in expected:
        actual_size = path.stat().st_size
        require(actual_size == expected['bytes'],
                f'{label}: length mismatch for {path}; expected {expected["bytes"]}, got {actual_size}')
    actual = sha256(path)
    require(actual == expected['sha256'],
            f'{label}: SHA-256 mismatch for {path}; expected {expected["sha256"]}, got {actual}')
    return path


def download(artifact, target):
    url = artifact['download']
    require(urlparse(url).scheme == 'https', f'Expected a read-only HTTPS source: {url}')
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(prefix='.fetch-', dir=target.parent, delete=False) as temporary:
        staged = Path(temporary.name)
    try:
        subprocess.run(['curl', '--fail', '--silent', '--show-error', '--location', '--proto', '=https',
                        '--proto-redir', '=https', '--retry', '2', '--connect-timeout', '15',
                        '--speed-limit', '1024', '--speed-time', '30',
                        '--output', str(staged), '--', url], check=True)
        check_file(staged, artifact, f'Download {url}')
        require(not target.exists(), f'Refusing to replace an existing input: {target}')
        staged.rename(target)
    finally:
        staged.unlink(missing_ok=True)


def check_inputs(root, profile, *, acquire=False):
    available = {}
    issues = []
    for name, artifact in profile['inputs'].items():
        try:
            path = locked_path(root, artifact['file'])
            if not path.exists() and acquire and artifact.get('download'):
                download(artifact, path)
            available[name] = check_file(path, artifact, name)
        except (OSError, RebuildError, subprocess.CalledProcessError) as error:
            repair = artifact.get('download') or artifact.get('provenance', 'Obtain the matching release file.')
            issues.append(f'{error}\n  Input source: {repair}')
    require(not issues, '\n'.join(issues))
    return available


def check_sdk(root, profile):
    require(root is not None, 'Provide --acdev-root for the independently obtained official acdev distribution.')
    for path, expected in profile['acdev']['files'].items():
        check_file(locked_path(root, path), {'sha256': expected}, f'acdev {profile["acdev"]["version"]}')
    entry = root / 'bin/acdev'
    require(os.access(entry, os.X_OK), f'acdev cannot execute: {entry}')
    return entry


def check_operator_space():
    directory = os.environ.get('BIGCAPITAL_BUILD_SPACE_PATH')
    minimum = os.environ.get('BIGCAPITAL_BUILD_MIN_FREE_BYTES')
    if directory is None and minimum is None:
        return
    require(directory and minimum, 'Specify both operator disk floor settings.')
    volume = os.statvfs(directory)
    free = volume.f_bavail * volume.f_frsize
    require(free >= int(minimum), f'Build stopped at a phase boundary: {directory} has {free} bytes, floor {minimum}.')


def extract(archive, target, first_directory=None):
    check_operator_space()
    target.mkdir()
    with tarfile.open(archive, 'r:*') as stream:
        for item in stream:
            original = PurePosixPath(item.name)
            if item.isdir() and (not original.parts or original.parts == (first_directory,)):
                continue
            path = relative(item.name)
            if first_directory:
                require(path.parts[0] == first_directory, f'Unexpected root in {archive}: {item.name}')
                item = item.replace(name=PurePosixPath(*path.parts[1:]).as_posix())
                if item.islnk():
                    source = relative(item.linkname)
                    require(source.parts[0] == first_directory and len(source.parts) > 1,
                            f'Hard link leaves input tree in {archive}: {item.linkname}')
                    item = item.replace(linkname=PurePosixPath(*source.parts[1:]).as_posix())
            stream.extract(item, target, filter='data', set_attrs=True)


def require_versions(work, profile, resume_deploy=False):
    require(sys.platform == 'linux' and platform.machine() == 'x86_64', 'Build requires Linux x86_64.')
    require(sys.version_info >= (3, 12), 'Build requires Python 3.12 or later with tar extraction filters.')
    require(os.geteuid() != 0, 'Run the build as a regular developer account.')
    missing = [name for name in ('bash', 'cp', 'ldd', 'sha256sum') if shutil.which(name) is None]
    require(not missing, 'Install standard Linux build commands: ' + ', '.join(missing))
    if resume_deploy:
        require(work.is_dir() and (work / 'logs/pnpm-deploy.log').is_file()
                and not (work / 'release').exists(), 'Resume requires an existing failed deployment before packaging.')
    else:
        require(work.parent.is_dir() and not work.exists(), f'Use a new work path under an existing directory: {work}')
    versions = {'python': platform.python_version(), 'zlib': zlib.ZLIB_RUNTIME_VERSION,
                'libc': ' '.join(platform.libc_ver())}
    exact_host = profile['reference']['host']
    if any(versions[key] != expected for key, expected in exact_host.items()):
        print(f'Build host versions differ from the reference: {versions}. Byte comparison will still run.', file=sys.stderr)
    return versions


def run(command, cwd, env, log):
    check_operator_space()
    print(f'{log.stem} · {shlex.join(map(str, command))}', flush=True)
    with log.open('w', encoding='utf-8') as output:
        output.write(f'$ {shlex.join(map(str, command))}\n')
        output.flush()
        result = subprocess.run(command, cwd=cwd, env=env, stdout=output, stderr=subprocess.STDOUT)
    require(result.returncode == 0, f'{log.stem} exited {result.returncode}; see {log}')


def tool_environment(work, inputs, profile, resume_deploy=False):
    tools = work / 'tools'
    exports = tools / 'bin'
    if not resume_deploy:
        tools.mkdir()
        for name in ('node', 'npm', 'pnpm', 'bun'):
            extract(inputs[name], tools / name, 'package')
        exports.mkdir()
        for name, entry in {'node': '../node/bin/node', 'npm': '../npm/bin/npm-cli.js',
                            'pnpm': '../pnpm/bin/pnpm.cjs', 'bun': '../bun/bin/bun'}.items():
            (exports / name).symlink_to(entry)
        for dirname in ('home', 'tmp', 'xdg-cache', 'xdg-config'):
            (work / dirname).mkdir()
    env = {key: os.environ[key] for key in ('HTTPS_PROXY', 'HTTP_PROXY', 'NO_PROXY', 'https_proxy',
                                            'http_proxy', 'no_proxy', 'SSL_CERT_FILE', 'SSL_CERT_DIR')
           if key in os.environ}
    env.update(PATH=f'{exports}:/usr/bin:/bin', HOME=str(work / 'home'), TMPDIR=str(work / 'tmp'),
               XDG_CACHE_HOME=str(work / 'xdg-cache'), XDG_CONFIG_HOME=str(work / 'xdg-config'),
               LC_ALL='C.UTF-8', TZ='UTC', CI='true', HUSKY='0', NX_DAEMON='false',
               VITE_REACT_QUERY_DEVTOOLS='false', NODE_OPTIONS='--max-old-space-size=3072',
               npm_config_registry='https://registry.npmjs.org/', npm_config_verify_store_integrity='true')
    for name, expected in profile['toolVersions'].items():
        actual = subprocess.check_output([name, '--version'], env=env, text=True).strip()
        require(actual == expected, f'{name}: expected version {expected}, got {actual}')
    return env


def check_source(tree, profile):
    check_file(tree / 'pnpm-lock.yaml', {'sha256': profile['pnpmLockSha256']}, 'Pinned workspace lock')
    forbidden = [tree / 'node_modules', tree / 'packages/server/dist', tree / 'packages/webapp/dist']
    forbidden.extend(tree / 'shared' / package / 'dist' for package in SHARED_PACKAGES.values())
    require(not any(path.exists() for path in forbidden), 'Corresponding source included generated application inputs.')


def restore_pnpm_store(archive, store, cache_home):
    extract(archive, store)
    metadata = store / 'metadata-v1.3'
    require(metadata.is_dir() and (store / 'v3/files').is_dir(),
            'Offline pnpm archive must contain both the content store and frozen deployment metadata.')
    pnpm_cache = cache_home / 'pnpm'
    pnpm_cache.mkdir()
    metadata.rename(pnpm_cache / metadata.name)


def restore_offline_metadata(cache_home, inputs, profile):
    metadata = (cache_home / 'pnpm/metadata-v1.3').resolve(strict=True)
    for filename, input_name in profile.get('offlineRegistryMetadata', {}).items():
        target = locked_path(metadata, filename)
        supplied = inputs[input_name]
        if target.exists():
            require(sha256(target) == sha256(supplied), f'Offline metadata conflicts with the approved cache: {filename}')
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(supplied, target)
    if 'offlineMetadataClosure' in inputs:
        with tarfile.open(inputs['offlineMetadataClosure'], 'r:gz') as archive:
            for entry in archive:
                target = locked_path(metadata, entry.name)
                require(entry.isfile() and target.suffix == '.json' and entry.name.startswith('registry.npmjs.org/'),
                        'Expected a registered offline package metadata file.')
                if not target.exists():
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.extractfile(entry) as source, target.open('xb') as destination:
                        shutil.copyfileobj(source, destination)


def offline_environment(env):
    proxies = {name: 'http://127.0.0.1:9' for name in ('HTTP_PROXY', 'HTTPS_PROXY', 'ALL_PROXY',
                                                       'http_proxy', 'https_proxy', 'all_proxy')}
    return {**env, **proxies, 'NO_PROXY': '', 'no_proxy': '', 'npm_config_fetch_retries': '0'}


def build_application(work, inputs, profile, env, offline, logs):
    server = work / 'server-source'
    web = work / 'web-source'
    store = work / 'pnpm-store'
    if offline:
        cache_home = Path(env['XDG_CACHE_HOME'])
        restore_pnpm_store(inputs['offlineStore'], store, cache_home)
        restore_offline_metadata(cache_home, inputs, profile)
    dependency_flags = ['--frozen-lockfile', '--ignore-scripts', '--store-dir', str(store),
                        '--offline' if offline else '--prefer-offline']
    for tree, target in ((server, 'server'), (web, 'webapp')):
        extract(inputs['source'], tree, 'bigcapital-source')
        check_source(tree, profile)
        run(['pnpm', '--filter', f'@bigcapital/{target}...', 'install', *dependency_flags,
             '--network-concurrency', '12', '--package-import-method', 'hardlink'], tree, env, logs / f'{target}-install.log')

    shared_filters = [flag for name in SHARED_PACKAGES for flag in ('--filter', f'@bigcapital/{name}')]
    run(['pnpm', *shared_filters, '--workspace-concurrency=2', 'run', 'build'],
        server, env, logs / 'shared-build.log')
    run(['pnpm', '--filter', '@bigcapital/server', 'run', 'build'], server, env, logs / 'nest-build.log')
    for package in SHARED_PACKAGES.values():
        shutil.copytree(server / 'shared' / package / 'dist', web / 'shared' / package / 'dist')
    web_output = work / 'vite-output'
    run(['node', 'node_modules/vite/bin/vite.js', 'build', '--base', '/app/bigcapital/', '--outDir', str(web_output)],
        web / 'packages/webapp', env, logs / 'vite-build.log')
    if 'productionRuntimeTemplate' in inputs:
        runtime = work / 'production-runtime'
        extract(inputs['productionRuntimeTemplate'], runtime)
        closure_lock = runtime / 'node_modules/.pnpm/lock.yaml'
        check_file(closure_lock, {'sha256': profile['reference']['productionLockSha256']},
                   'Frozen production dependency lock')
        require(not (runtime / 'dist').exists(), 'Production template must omit the compiled application.')
        for name in SHARED_PACKAGES:
            package = (runtime / 'node_modules/@bigcapital' / name).resolve(strict=True)
            require(not (package / 'dist').exists(), f'Production template must omit the compiled {name} workspace.')
        stage_runtime(server, runtime)
        write_json(logs / 'production-runtime-template.json',
                   {'lockSha256': sha256(closure_lock), 'compiledFromSource': list(SHARED_PACKAGES) + ['server']})
    else:
        runtime = deploy_runtime(work, server, dependency_flags, env, logs / 'pnpm-deploy.log')
    return runtime, web_output


def deploy_runtime(work, server, dependency_flags, env, log):
    runtime = work / 'production-runtime'
    run(['pnpm', '--filter', '@bigcapital/server', 'deploy', '--prod', *dependency_flags,
         '--package-import-method', 'hardlink', '--network-concurrency', '2', str(runtime)], server, env, log)
    stage_runtime(server, runtime)
    return runtime


def resume_offline_deploy(work, inputs, profile, env, logs):
    server = work / 'server-source'
    web_output = work / 'vite-output'
    check_file(server / 'pnpm-lock.yaml', {'sha256': profile['pnpmLockSha256']}, 'Pinned workspace lock')
    existing_nest = {name: sha256(server / 'packages/server' / name) for name in SERVER_ENTRY}
    require(existing_nest == profile['reference']['nest'], 'Resumed Nest entries differ from the frozen reference.')
    require(files_manifest(web_output) == load_manifest(inputs['viteManifest']),
            'Resumed Vite output differs from the frozen reference.')
    restore_offline_metadata(Path(env['XDG_CACHE_HOME']), inputs, profile)
    attempt = 1
    while (logs / f'pnpm-deploy-retry-{attempt}.log').exists():
        attempt += 1
    runtime = work / 'production-runtime'
    if runtime.exists():
        runtime.rename(work / f'production-runtime-failed-{attempt}')
    dependency_flags = ['--frozen-lockfile', '--ignore-scripts', '--store-dir', str(work / 'pnpm-store'), '--offline']
    runtime = deploy_runtime(work, server, dependency_flags, env, logs / f'pnpm-deploy-retry-{attempt}.log')
    return runtime, web_output


def stage_runtime(tree, runtime):
    server = tree / 'packages/server'
    for child in ('dist', 'public', 'static'):
        if (server / child).is_dir():
            shutil.copytree(server / child, runtime / child, dirs_exist_ok=True, symlinks=True)
    shutil.copyfile(tree / 'LICENSE', runtime / 'LICENSE.upstream')
    for name, package in SHARED_PACKAGES.items():
        closure = (runtime / 'node_modules/@bigcapital' / name).resolve(strict=True)
        require(closure.is_relative_to(runtime), f'Workspace dependency escapes the production closure: {name}')
        shutil.copytree(tree / 'shared' / package / 'dist', closure / 'dist', dirs_exist_ok=True, symlinks=True)
    own_alias = runtime / 'node_modules/.pnpm/node_modules/@bigcapital/server'
    if own_alias.is_symlink() and own_alias.resolve() == server:
        own_alias.unlink()
        own_alias.symlink_to(os.path.relpath(runtime, own_alias.parent))
    for dirname, directories, files in os.walk(runtime, followlinks=False):
        for name in directories + files:
            path = Path(dirname) / name
            if path.is_symlink():
                require(not os.path.isabs(os.readlink(path)) and path.resolve().is_relative_to(runtime)
                        and path.exists(), f'Non-portable pnpm deployment link: {path}')
    metadata = runtime / MODULE_METADATA
    normal, count = re.subn(r'^storeDir: .+$', 'storeDir: .pnpm', metadata.read_text(encoding='utf-8'), flags=re.M)
    require(count == 1, f'Unexpected pnpm store metadata format: {metadata}')
    metadata.write_text(normal, encoding='utf-8')
    for entry in SERVER_ENTRY:
        require(sha256(server / entry) == sha256(runtime / entry), f'Staged Nest result differs: {entry}')


def synchronize_package_readme(package_readme, repository_readme):
    headings = (
        '## 安装和打开',
        '### 1. 注册并建组织',
        '## 关窗、重启和卸载',
        '## 已知兼容性问题',
    )

    def section(text, heading):
        pattern = rf'^{re.escape(heading)}\n.*?(?=^#{{1,{heading.index(" ")}}} |\Z)'
        matches = list(re.finditer(pattern, text, re.MULTILINE | re.DOTALL))
        require(len(matches) == 1, f'Expected one README section: {heading}')
        return matches[0]

    source = repository_readme.read_text(encoding='utf-8')
    package = package_readme.read_text(encoding='utf-8')
    for heading in headings:
        original = section(package, heading)
        canonical = section(source, heading).group().rstrip() + '\n\n'
        package = package[:original.start()] + canonical + package[original.end():]
    package_readme.write_text(package.rstrip() + '\n', encoding='utf-8')


def build_package(work, inputs, profile, env, acdev, runtime, web, logs):
    recipe = work / 'recipe'
    native = work / 'native'
    mysql = work / 'mysql'
    pdf = work / 'pdf'
    extract(inputs['recipe'], recipe)
    synchronize_package_readme(recipe / 'desktop-line/PACKAGE-README.md',
                              HERE.parents[1] / 'README.md')
    extract(inputs['native'], native)
    extract(inputs['mysql'], mysql)
    extract(inputs['pdf'], pdf, profile['pdfArchiveRoot'])
    if 'pdfCompatOverlay' in inputs:
        apply_pdf_compatibility(inputs['pdfCompatOverlay'], work, pdf)
    if 'pdfDocs' in inputs:
        overlay = work / 'pdf-documentation'
        extract(inputs['pdfDocs'], overlay)
        run([sys.executable, '-B', str(HERE / 'pdf-doc-closure.py'), 'apply',
             '--overlay', str(overlay / 'overlay'), '--pdf-runtime', str(pdf)],
            work, env, logs / 'pdf-doc-closure.log')
    if 'pdfLauncherOverride' in inputs:
        shutil.copyfile(inputs['pdfLauncherOverride'], pdf / 'runtime/start-pdf.ts')
    check_file(native / 'redis/redis-server', {'sha256': profile['redis']['server']}, 'Redis ELF')
    check_file(native / 'redis/redis-cli', {'sha256': profile['redis']['client']}, 'Redis client ELF')
    for library, expected in profile['redis']['libraries'].items():
        check_file(native / 'redis/lib' / relative(library), {'sha256': expected}, 'Redis native closure')

    tools = work / 'assembly-tools'
    tools.mkdir()
    resolve_redis = tools / 'ldd'
    resolve_redis.write_text('#!/bin/sh\nset -eu\nLD_LIBRARY_PATH=' + shlex.quote(str(native / 'redis/lib'))
                             + ' exec /usr/bin/ldd "$@"\n', encoding='utf-8')
    resolve_redis.chmod(0o755)
    assembly_env = {**env, 'PATH': f'{tools}:{env["PATH"]}'}
    if profile['acdev']['version'] == '0.1.3':
        assembly_env['TMPDIR'] = '/tmp'
    source = work / profile['sourceArchiveName']
    require(source.parent == work, 'The source archive name must be a basename.')
    shutil.copyfile(inputs['source'], source)
    assembler = recipe / 'desktop-line/assemble.py'
    release = work / 'release'
    versions = read_json(recipe / 'versions.json')
    versions['nest'] = 'Bigcapital server 0.0.1 / ' + sha256(runtime / 'dist/main.js')
    versions['vite'] = 'Bigcapital webapp 0.10.2 / ' + sha256(web / 'index.html')
    version_path = work / 'versions.json'
    write_json(version_path, versions)
    run([str(acdev), '--version'], recipe, assembly_env, logs / 'acdev-version.log')
    require(any(line.strip() == profile['acdev']['version'] for line in
                (logs / 'acdev-version.log').read_text(encoding='utf-8').splitlines()), 'Wrong Developer SDK version.')
    command = [sys.executable, '-B', str(assembler), '--acdev', str(acdev),
               '--server-runtime', str(runtime), '--server-relative', '.', '--web-dist', str(web),
               '--mysql-root', str(mysql / 'usr'), '--mysql-libraries', str(mysql / 'runtime-libs'),
               '--redis-server', str(native / 'redis/redis-server'), '--redis-cli', str(native / 'redis/redis-cli'),
               '--garage-bin', str(native / 'garage/garage'), '--pdf-runtime', str(pdf),
               '--source', str(source), '--versions', str(version_path), '--out', str(release),
               '--notices', str(recipe / 'desktop-line/DEPENDENCIES.host.md'), '--licenses', str(native / 'licenses')]
    if profile.get('actions'):
        command.extend(('--actions', str(locked_path(recipe, profile['actions']))))
    run(command, recipe, assembly_env, logs / 'assemble.log')
    receipt = read_json(release / 'build-receipt.json')
    source_receipt = receipt['source']
    require(source_receipt['correspondingSourceFile'] == source.name,
            'Assembly recorded a source filename that differs from the locked input.')
    adjacent_source = release / source.name
    if not adjacent_source.is_file():
        adjacent_source.hardlink_to(release / 'corresponding-source.tar.gz')
    check_file(adjacent_source, {'sha256': source_receipt['correspondingSourceSha256']},
               'Corresponding source beside the release archive')
    require(receipt['redisLibrarySha256'] == profile['redis']['libraries'],
            'Assembly resolved a Redis library from outside the approved native closure.')
    return release


def apply_pdf_compatibility(archive, work, pdf):
    overlay = work / 'pdf-compatibility'
    extract(archive, overlay)
    manifest = pdf / 'runtime/SHA256SUMS'
    entries = {}
    for line in manifest.read_text(encoding='utf-8').splitlines():
        checksum, name = line.split('  ', 1)
        entries['./' + relative(name).as_posix()] = checksum
    for source in sorted(overlay.rglob('*')):
        require(not source.is_symlink(), f'Unexpected PDF compatibility link: {source}')
        if source.is_dir():
            continue
        path = source.relative_to(overlay)
        require(path.parts[0] == 'runtime' or path.as_posix() == 'chromium/chrome-linux/dopame-ld',
                f'Unexpected PDF compatibility file: {path}')
        destination = locked_path(pdf, path.as_posix())
        destination.parent.mkdir(parents=True, exist_ok=True)
        stage = destination.with_name(destination.name + '.overlay-new')
        require(not stage.exists(), f'An incomplete PDF overlay was found: {stage}')
        shutil.copy2(source, stage)
        stage.replace(destination)
        entries['./' + path.as_posix()] = sha256(destination)
    interpreter = overlay / 'runtime/chromium-interpreter.json'
    if interpreter.is_file():
        chromium = pdf / 'chromium/chrome-linux/headless_shell'
        patch_pdf_chromium(chromium, read_json(interpreter))
        entries['./chromium/chrome-linux/headless_shell'] = sha256(chromium)
    stage = manifest.with_name(manifest.name + '.overlay-new')
    with stage.open('x', encoding='utf-8') as stream:
        stream.writelines(f'{checksum}  {name}\n' for name, checksum in sorted(entries.items()))
    stage.replace(manifest)


def patch_pdf_chromium(program, profile):
    check_file(program, {'sha256': profile['sha256']}, 'Original Chromium ELF')
    stage = program.with_name(program.name + '.interpreter-new')
    require(not stage.exists(), f'An incomplete Chromium interpreter change was found: {stage}')
    shutil.copy2(program, stage)
    old, new = profile['oldInterpreter'].encode(), profile['newInterpreter'].encode()
    with stage.open('r+b') as stream:
        header = stream.read(64)
        require(header[:6] == b'\x7fELF\x02\x01' and struct.unpack_from('<H', header, 18)[0] == 62,
                'Only the frozen x86_64 ELF may receive the local interpreter')
        table = struct.unpack_from('<Q', header, 32)[0]
        size, count = struct.unpack_from('<HH', header, 54)
        require(size == 56 and 0 < count <= 256, 'Unexpected Chromium ELF program table')
        interpreters = []
        for index in range(count):
            stream.seek(table + index * size)
            row = stream.read(size)
            if struct.unpack_from('<I', row)[0] == 3:
                interpreters.append((struct.unpack_from('<Q', row, 8)[0], struct.unpack_from('<Q', row, 32)[0]))
        require(len(interpreters) == 1, 'Expected one Chromium interpreter entry')
        offset, length = interpreters[0]
        require(len(new) < length <= 128, 'The relative interpreter must fit the frozen ELF field')
        stream.seek(offset)
        require(stream.read(length).rstrip(b'\0') == old, 'The original Chromium interpreter changed')
        stream.seek(offset)
        stream.write(new.ljust(length, b'\0'))
    stage.replace(program)


def files_manifest(root):
    return {path.relative_to(root).as_posix(): sha256(path) for path in sorted(root.rglob('*')) if path.is_file()}


def load_manifest(file):
    result = {}
    for line in file.read_text(encoding='utf-8').splitlines():
        digest, name = line.split('  ', 1)
        normalized = relative(name).as_posix()
        require(normalized not in result and re.fullmatch(r'[0-9a-f]{64}', digest), f'Invalid reference entry: {line}')
        result[normalized] = digest
    return result


def compare_files(expected, actual):
    return {'missing': sorted(expected.keys() - actual.keys()), 'added': sorted(actual.keys() - expected.keys()),
            'changed': sorted(name for name in expected.keys() & actual.keys() if expected[name] != actual[name])}


def compare(work, profile, inputs, runtime, web, release, versions):
    expected = profile['reference']
    nest = compare_files(expected['nest'], {name: sha256(runtime / name) for name in SERVER_ENTRY})
    vite = compare_files(load_manifest(inputs['viteManifest']), files_manifest(web))
    package = release / expected['archiveName']
    digest = sha256(package)
    archive_equal = digest == expected['archiveSha256']
    sealed = release / 'bigcapital'
    package_files = compare_files(load_manifest(inputs['packageManifest']), load_manifest(sealed / 'CONTENTS.sha256'))
    production_lock = sha256(runtime / 'node_modules/.pnpm/lock.yaml')
    old_lock = expected.get('productionLockSha256')
    lock_matches = old_lock is None or old_lock == production_lock
    identical = archive_equal and lock_matches and not any(nest.values()) and not any(vite.values()) and not any(package_files.values())
    report = {'status': 'BYTE_IDENTICAL' if identical else 'DIFFERENT', 'profile': profile['profile'],
              'host': versions, 'archive': package.name, 'archiveBytes': package.stat().st_size,
              'expectedSha256': expected['archiveSha256'], 'actualSha256': digest, 'nestFiles': nest,
              'viteFiles': vite, 'applicationManifestFiles': package_files, 'archiveByteIdentical': archive_equal,
              'productionDependencyLock': {'expectedSha256': old_lock, 'actualSha256': production_lock,
                                           'matches': None if old_lock is None else lock_matches}}
    write_json(work / 'rebuild-report.json', report)
    print(json.dumps({key: value for key, value in report.items() if key not in
                      ('nestFiles', 'viteFiles', 'applicationManifestFiles')}, indent=2))
    return identical


def discard_compiled_worktrees(work, logs):
    trees = [work / name for name in ('web-source', 'server-source', 'pnpm-store')]
    require(all(tree.is_dir() and not tree.is_symlink() and tree.resolve().parent == work for tree in trees),
            f'Expected isolated source and cache directories under {work}')
    free_before = shutil.disk_usage(work).free
    for tree in trees:
        shutil.rmtree(tree)
    write_json(logs / 'assembly-disk-space.json',
               {'freeBeforeBytes': free_before, 'freeAfterBytes': shutil.disk_usage(work).free})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('verify', 'fetch', 'build'))
    parser.add_argument('--lock', type=Path, default=HERE / 'bonus-16.lock.json')
    parser.add_argument('--inputs', type=Path, required=True, help='Directory with the release input filenames')
    parser.add_argument('--acdev-root', type=Path, help='Official installed acdev version directory from the lock')
    parser.add_argument('--work', type=Path, help='New output workspace for an isolated real build')
    parser.add_argument('--offline', action='store_true', help='Use the additionally locked offline pnpm store archive')
    parser.add_argument('--resume-deploy', action='store_true', help='Retry offline deployment after verified web and Nest builds')
    parser.add_argument('--compact-work', action='store_true',
                        help='Reclaim disposable worktrees after compilation before packaging')
    args = parser.parse_args()
    require(not args.resume_deploy or (args.command == 'build' and args.offline),
            'Resuming requires build --offline and the same failed work directory.')
    profile = read_json(args.lock)
    require(profile['schemaVersion'] == 1, 'Unsupported rebuild input manifest version.')
    if not args.offline:
        profile['inputs'].pop('offlineStore', None)
    else:
        require('offlineStore' in profile['inputs'], 'The selected manifest does not publish an offline pnpm store.')
    inputs = check_inputs(args.inputs.resolve(), profile, acquire=args.command == 'fetch')
    if args.command != 'build':
        if args.acdev_root:
            check_sdk(args.acdev_root.resolve(), profile)
        print(f'PASS · verified {len(inputs)} locked release inputs for {profile["profile"]}')
        return 0
    require(args.work is not None, 'Build requires --work pointing to a new output workspace.')
    work = args.work.resolve()
    versions = require_versions(work, profile, args.resume_deploy)
    acdev = check_sdk(args.acdev_root.resolve() if args.acdev_root else None, profile)
    check_operator_space()
    os.umask(0o022)
    logs = work / 'logs'
    if not args.resume_deploy:
        work.mkdir(mode=0o700)
        logs.mkdir()
    env = tool_environment(work, inputs, profile, args.resume_deploy)
    if args.offline:
        env = offline_environment(env)
    if args.resume_deploy:
        runtime, web = resume_offline_deploy(work, inputs, profile, env, logs)
    else:
        runtime, web = build_application(work, inputs, profile, env, args.offline, logs)
    if args.compact_work:
        discard_compiled_worktrees(work, logs)
    release = build_package(work, inputs, profile, env, acdev, runtime, web, logs)
    return 0 if compare(work, profile, inputs, runtime, web, release, versions) else 3


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (RebuildError, KeyError, OSError, tarfile.TarError, subprocess.SubprocessError, ValueError) as error:
        print(f'Rebuild stopped · {error}', file=sys.stderr)
        sys.exit(2)
