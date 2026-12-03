#!/usr/bin/env python3
"""Recover the exact Ubuntu documentation targets referenced by the portable PDF renderer."""

import argparse
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import tarfile

from rebuild import check_file, download, sha256, write_json


UBUNTU = 'https://archive.ubuntu.com/ubuntu/pool/main/'
DOC = PurePosixPath('office/usr/share/doc')
PACKAGES = {
    'fonts-dejavu-mono': ('2.37-8', 'fonts-dejavu',
        'f/fonts-dejavu/fonts-dejavu-mono_2.37-8_all.deb', 502232,
        '8a599d6553307db7ecb795d2f0e5a301e03234afc75c7358b0ba43466454c89a'),
    'libboost-thread1.83.0': ('1.83.0-2.1ubuntu3.3', 'boost1.83',
        'b/boost1.83/libboost-thread1.83.0_1.83.0-2.1ubuntu3.3_amd64.deb', 276062,
        '5503b8fee5f652254ec92d0a8f585da6e55de9f951d6ac1407e99888e64d6c21'),
    'gcc-14-base': ('14.2.0-4ubuntu2~24.04.1', 'gcc-14',
        'g/gcc-14/gcc-14-base_14.2.0-4ubuntu2~24.04.1_amd64.deb', 51014,
        'b95c172411a7fdae70307cf33a9f5320ba5e056b556454543dd5b679d5ce1c4f'),
    'libharfbuzz0b': ('8.3.0-2build2', 'harfbuzz',
        'h/harfbuzz/libharfbuzz0b_8.3.0-2build2_amd64.deb', 468874,
        'd6f7eea2244f98aa0463a056680d4629476bf624767ede301560e24add686b5c'),
    'libreoffice-style-colibre': ('4:24.2.7-0ubuntu0.24.04.7', 'libreoffice',
        'libr/libreoffice/libreoffice-style-colibre_24.2.7-0ubuntu0.24.04.7_all.deb', 7276784,
        '6ee17715ce327706979c603282e3c4638092a8bc548ad992d6ef6028b8678dc8'),
}
BINDINGS = {
    **{f'fonts-dejavu-core/{name}': f'fonts-dejavu-mono/{name}' for name in
       ('AUTHORS', 'BUGS', 'README.md', 'changelog.Debian.gz', 'langcover.txt.gz', 'status.txt.gz', 'unicover.txt.gz')},
    'libboost-locale1.83.0/changelog.Debian.gz': 'libboost-thread1.83.0/changelog.Debian.gz',
    'libgomp1': 'gcc-14-base',
    'libharfbuzz-icu0/changelog.Debian.gz': 'libharfbuzz0b/changelog.Debian.gz',
    'libreoffice-common/changelog.Debian.gz': 'libreoffice-style-colibre/changelog.Debian.gz',
}


def selected_docs(package):
    return {name.split('/', 1)[1] for name in BINDINGS.values() if name.startswith(f'{package}/')} | {'copyright'}


def extract_documentation(archive, package, destination):
    required = selected_docs(package)
    names = set()
    with subprocess.Popen(['dpkg-deb', '--fsys-tarfile', str(archive)], stdout=subprocess.PIPE) as process:
        with tarfile.open(fileobj=process.stdout, mode='r|') as disk:
            for member in disk:
                path = PurePosixPath(member.name)
                if path.parts[:4] != ('usr', 'share', 'doc', package) or len(path.parts) != 5:
                    continue
                name = path.name
                if name not in required and package != 'gcc-14-base':
                    continue
                if not member.isfile() or name in names:
                    raise ValueError(f'Documentation is not a unique regular file: {path}')
                with (destination / name).open('xb') as output, disk.extractfile(member) as source:
                    shutil.copyfileobj(source, output)
                names.add(name)
        if process.wait() != 0:
            raise ValueError(f'Cannot read Ubuntu payload: {archive}')
    if not required.issubset(names):
        raise ValueError(f'{package} is missing {sorted(required - names)} in {archive}')
    return sorted(names)


def stage(out, cache, allow_download):
    out.mkdir()
    overlay = out / 'overlay'
    records = {}
    for package, (version, source, pool, size, digest) in PACKAGES.items():
        archive = cache / PurePosixPath(pool).name
        artifact = {'download': UBUNTU + pool, 'bytes': size, 'sha256': digest}
        if not archive.exists() and allow_download:
            download(artifact, archive)
        check_file(archive, artifact, package)
        actual = subprocess.check_output(['dpkg-deb', '-f', str(archive), 'Version'], text=True).strip()
        if version != actual:
            raise ValueError(f'{archive}: expected version {version}, got {actual}')
        docs = overlay / DOC / package
        docs.mkdir(parents=True)
        names = extract_documentation(archive, package, docs)
        records[package] = {**artifact, 'version': version, 'source': source,
                            'files': {name: sha256(docs / name) for name in names}}
    receipt = {'status': 'PASS', 'scope': 'Canonical Ubuntu doc-only overlay',
               'packages': records, 'binding': BINDINGS}
    write_json(out / 'pdf-doc-closure.json', receipt)
    print(json.dumps(receipt, indent=2))


def apply(overlay, target):
    resolved = target.resolve(strict=True)
    for link, expected in BINDINGS.items():
        path = resolved / DOC / link
        linked = resolved / DOC / expected
        found = overlay / DOC / expected
        if not path.is_symlink() or path.resolve() != linked or not found.exists():
            raise ValueError(f'Unexpected PDF documentation binding: {path} -> {linked}')
    copy = []
    for src in sorted((overlay / DOC).rglob('*')):
        if not src.is_file() or src.is_symlink():
            continue
        dest = resolved / src.relative_to(overlay)
        if dest.exists():
            if dest.is_symlink() or sha256(dest) != sha256(src):
                raise ValueError(f'Documentation would overwrite different content: {dest}')
        else:
            copy.append((src, dest))
    for src, dest in copy:
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
    unclosed = [link for link in BINDINGS if not (resolved / DOC / link).exists()]
    if unclosed:
        raise ValueError(f'Unclosed document links: {unclosed}')
    print(f'PASS · {len(BINDINGS)} original links resolve; {len(copy)} stock documentation files added')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    capture = commands.add_parser('stage')
    capture.add_argument('--cache', type=Path, required=True)
    capture.add_argument('--out', type=Path, required=True)
    capture.add_argument('--download', action='store_true')
    install = commands.add_parser('apply')
    install.add_argument('--overlay', type=Path, required=True)
    install.add_argument('--pdf-runtime', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'stage':
        stage(args.out, args.cache, args.download)
    else:
        apply(args.overlay, args.pdf_runtime)


if __name__ == '__main__':
    main()
