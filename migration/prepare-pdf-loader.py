"""Freeze the minimal native PDF launcher changes for the Dopame application sandbox."""

import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import subprocess
import tarfile


HERE = Path(__file__).resolve().parent
LIBC_VERSION = '2.39-0ubuntu8.12'
LIBC_ROOT = Path('/usr/lib/x86_64-linux-gnu')
SIDECARS = ('libdl.so.2', 'libpthread.so.0', 'librt.so.1', 'libresolv.so.2', 'libutil.so.1', 'libnss_files.so.2')
LOADER = '/lib64/ld-linux-x86-64.so.2'


def digest(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()


def replace_once(content, old, new):
    if content.count(old) != 1:
        raise ValueError(f'Unexpected frozen PDF launcher content for {old}')
    return content.replace(old, new)


def patch_launcher(name, content):
    if name == 'start-pdf.ts':
        content = replace_once(content, '  const officeRoot =', f"  const portable = !existsSync('{LOADER}');\n  const officeRoot =")
        content = replace_once(content, '    CHROMIUM_BIN_PATH: chromium,',
                               "    CHROMIUM_BIN_PATH: required(join(base, 'runtime', 'run-chromium')),")
        content = replace_once(content, "  const chromium = required(join(base, 'chromium', 'chrome-linux', 'headless_shell'));\n",
                               "  required(join(base, 'chromium', 'chrome-linux', 'headless_shell'));\n")
        content = replace_once(content, "      QPDF_BIN_PATH: required(join(officeRoot, 'bin', 'qpdf')),",
                               "      QPDF_BIN_PATH: portable ? required(join(base, 'runtime', 'run-qpdf')) : required(join(officeRoot, 'bin', 'qpdf')),")
        return replace_once(content, "  const allow = ['file:///'", 
                            "  // Native helper shells must start with the host's own libraries.\n"
                            "  if (portable) {\n    delete env.LD_LIBRARY_PATH;\n    delete env.LD_PRELOAD;\n  }\n"
                            "  const allow = ['file:///'")
    if name == 'run-libreoffice':
        return replace_once(content, 'export LD_PRELOAD="$runtime/liblangtag-relocate.so${LD_PRELOAD:+:$LD_PRELOAD}"',
                            f'if [ ! -e {LOADER} ]; then\n'
                            '  BIGCAPITAL_NATIVE_PRELOAD="$runtime/liblangtag-relocate.so" \\\n'
                            '    exec "$runtime/run-native" "$runtime/../office/usr/lib/libreoffice/program/soffice.bin" "$@"\n'
                            'fi\nexport LD_PRELOAD="$runtime/liblangtag-relocate.so${LD_PRELOAD:+:$LD_PRELOAD}"')
    return replace_once(content, '  exec "$python" "$runtime/unoconverter" "$@"',
                        f'  if [ ! -e {LOADER} ]; then\n'
                        '    exec "$runtime/run-native" "$python" "$runtime/unoconverter" "$@"\n'
                        '  fi\n  exec "$python" "$runtime/unoconverter" "$@"')


def freeze(inputs, output):
    profile_file = inputs / 'distribution/rebuild/bonus-33.lock.json'
    profile = json.loads(profile_file.read_text(encoding='utf-8'))
    pdf = profile['inputs']['pdf']
    base = inputs / pdf['file']
    if digest(base) != pdf['sha256']:
        raise ValueError('The portable PDF archive changed')
    version = subprocess.check_output(['dpkg-query', '-W', '-f=${Version}', 'libc6:amd64'], text=True)
    if version != LIBC_VERSION:
        raise ValueError(f'Expected the same Ubuntu glibc as the bundled loader, found {version}')
    expected_glibc = {
        'libc.so.6': '755a371e86cc9f564ab54f66140747700fb0a103f698f659f2060f707897e09a',
        'ld-linux-x86-64.so.2': '5fc0940888e9d2e1a00e66d6b1a559c36364ee867683652e1074fa576952cc3f',
    }
    if any(digest(LIBC_ROOT / name) != sha for name, sha in expected_glibc.items()):
        raise ValueError('The glibc sidecar source differs from the already bundled glibc')
    files = {}
    with tarfile.open(base) as original:
        archive_root = PurePosixPath(profile['pdfArchiveRoot'] or '.')
        members = {PurePosixPath(item.name): item for item in original if item.isfile()}
        for name in ('start-pdf.ts', 'run-libreoffice', 'run-unoconverter'):
            path = archive_root / 'runtime' / name
            data = original.extractfile(members[path]).read().decode()
            files[f'runtime/{name}'] = (patch_launcher(name, data).encode(), 0o644 if name.endswith('.ts') else 0o755)
    for script in ('run-native', 'run-chromium', 'run-qpdf'):
        files[f'runtime/{script}'] = ((HERE / 'pdf-loader' / script).read_bytes(), 0o755)
    for name in SIDECARS:
        files[f'runtime/glibc-compat/{name}'] = ((LIBC_ROOT / name).read_bytes(), 0o644)
    files['chromium/chrome-linux/dopame-ld'] = ((LIBC_ROOT / 'ld-linux-x86-64.so.2').read_bytes(), 0o755)
    manifest = inputs / profile['inputs']['packageManifest']['file']
    chromium_path = PurePosixPath('backend/payload/pdf/chromium/chrome-linux/headless_shell')
    entries = {PurePosixPath(name): checksum for checksum, name in
               (line.split('  ', 1) for line in manifest.read_text().splitlines())}
    metadata = {'sha256': entries[chromium_path], 'oldInterpreter': LOADER, 'newInterpreter': './dopame-ld'}
    files['runtime/chromium-interpreter.json'] = (json.dumps(metadata, sort_keys=True).encode() + b'\n', 0o644)
    notice = Path('/usr/share/doc/libc6/copyright').read_bytes()
    files['runtime/glibc-compat/COPYRIGHT'] = (notice, 0o644)
    with output.open('xb') as file, gzip.GzipFile(filename='', mode='wb', fileobj=file, mtime=0) as compressed:
        with tarfile.open(fileobj=compressed, mode='w') as tar:
            for name, (data, mode) in sorted(files.items()):
                info = tarfile.TarInfo(name)
                info.mode, info.size, info.mtime = mode, len(data), 0
                tar.addfile(info, io.BytesIO(data))
    return {'archive': str(output), 'sha256': digest(output), 'basePdfSha256': pdf['sha256'],
            'glibc': LIBC_VERSION, 'loaderAndLibc': expected_glibc,
            'files': {name: hashlib.sha256(data).hexdigest() for name, (data, _) in sorted(files.items())}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    print(json.dumps(freeze(args.inputs, args.output), indent=2))
