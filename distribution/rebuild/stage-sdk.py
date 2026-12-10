#!/usr/bin/env python3
"""Verify the official Dopame CLI build tool in a separate private directory."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile

from rebuild import HERE, RebuildError, check_file, check_sdk, download, extract, read_json, require, sha256, write_json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock', required=True, type=lambda value: Path(value).resolve())
    parser.add_argument('--work', required=True, type=lambda value: Path(value).resolve())
    parser.add_argument('--cache', type=lambda value: Path(value).resolve(), help='Private cache of the two official originals')
    args = parser.parse_args()
    profile = read_json(args.lock)
    publication = check_file(HERE / 'sdk-release-checksums.json', profile['inputs']['sdkPublication'], 'SDK publication')
    version = profile['acdev']['version']
    source = read_json(publication)[version]
    require(shutil.which('zstd'), 'Install zstd to unpack the exact official native runtime.')
    args.work.mkdir(mode=0o700)
    data = args.cache or args.work / 'downloads'
    base = source['upstreamManifest'].rsplit('/', 1)[0] + '/'
    cli = f'acdev-{version}.tar.gz'
    native = 'acdevrt-x86_64-unknown-linux-gnu.tar.zst'
    for filename in (cli, native):
        location = data / filename
        record = {'download': base + filename, 'sha256': source['files'][filename]}
        if not location.exists() and not args.cache:
            try:
                download(record, location)
            except subprocess.CalledProcessError:
                backup_manifest = source.get('backupManifest')
                if not backup_manifest:
                    raise
                backup = backup_manifest.rsplit('/', 1)[0] + '/' + filename
                print(f'Primary SDK download failed. Using the official backup for {filename}.', file=sys.stderr)
                download({**record, 'download': backup}, location)
        check_file(location, record, f'Dopame SDK {version}')
    sdk = args.work / f'acdev-{version}'
    extract(data / cli, sdk, f'acdev-{version}')
    libexec = sdk / 'libexec'
    libexec.mkdir(exist_ok=True)
    binary = libexec / 'acdev'
    with subprocess.Popen(['zstd', '-dc', str(data / native)], stdout=subprocess.PIPE) as decompressor:
        with tarfile.open(fileobj=decompressor.stdout, mode='r|') as archive:
            for member in archive:
                if member.name.removeprefix('./') == 'acdev':
                    require(member.isfile(), 'The official runtime acdev member must be a regular file.')
                    with archive.extractfile(member) as archive_file, binary.open('xb') as output:
                        shutil.copyfileobj(archive_file, output)
        while decompressor.stdout.read(1024 * 1024):
            pass
        require(decompressor.wait() == 0, 'Failed to decompress the official acdev runtime.')
    binary.chmod(0o755)
    check_sdk(sdk, profile)
    write_json(args.work / 'receipt.json', {'status': 'PASS', 'version': version,
        'files': {filename: sha256(data / filename) for filename in (cli, native)},
        'scope': 'Official SDK build tool obtained separately, no SDK assets belong to the app distribution'})
    print(sdk)


if __name__ == '__main__':
    try:
        main()
    except (RebuildError, KeyError, OSError, tarfile.TarError, subprocess.SubprocessError) as error:
        print(f'SDK staging stopped · {error}\nOfficial archives can also be supplied through --cache.', file=sys.stderr)
        sys.exit(2)
