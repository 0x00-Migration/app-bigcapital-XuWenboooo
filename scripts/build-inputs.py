"""Transport the frozen build inputs without Git objects above the file-size limit."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile


CHUNK_SIZE = 8 * 1024 * 1024


def path_in(root, name):
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError(f'Input path outside the build root: {name}')
    return path


def verify(path, entry):
    with path.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    if path.stat().st_size != entry['bytes'] or digest != entry['sha256']:
        raise ValueError(f'Frozen input does not match the build lock: {path}')


def part_paths(root, entry):
    folder = path_in(root, Path('build-input-parts') / entry['file'])
    part_count = (entry['bytes'] + CHUNK_SIZE - 1) // CHUNK_SIZE
    return [folder / f'{index:02d}' for index in range(part_count)]


def stage(source, checkout, entry):
    original = path_in(source, entry['file'])
    verify(original, entry)
    if entry['bytes'] <= CHUNK_SIZE:
        destination = path_in(checkout, entry['file'])
        if not destination.exists():
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original, destination)
        verify(destination, entry)
        return
    with original.open('rb') as stream:
        for part in part_paths(checkout, entry):
            data = stream.read(CHUNK_SIZE)
            part.parent.mkdir(parents=True, exist_ok=True)
            if part.exists():
                if part.read_bytes() != data:
                    raise ValueError(f'Existing Git transport part differs: {part}')
            else:
                with part.open('xb') as output:
                    output.write(data)


def hydrate(checkout, entry, *, consume_parts=False):
    destination = path_in(checkout, entry['file'])
    if destination.exists() or entry['bytes'] <= CHUNK_SIZE:
        verify(destination, entry)
    else:
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as output:
            scratch = Path(output.name)
            try:
                for part in part_paths(checkout, entry):
                    with part.open('rb') as source:
                        shutil.copyfileobj(source, output)
                output.close()
                verify(scratch, entry)
                scratch.replace(destination)
            finally:
                scratch.unlink(missing_ok=True)
    if consume_parts and entry['bytes'] > CHUNK_SIZE:
        # Only delete the checkout copies after the reconstructed file has passed its lock.
        for part in part_paths(checkout, entry):
            part.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('checkout', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--stage-from', type=Path, help='Verified complete factory inputs')
    mode.add_argument('--consume-parts', action='store_true',
                      help='Drop duplicate chunks in a disposable checkout after verification')
    args = parser.parse_args()
    checkout = args.checkout.resolve(strict=True)
    lock = checkout / 'distribution/rebuild/faq-actions-46.lock.json'
    entries = json.loads(lock.read_text(encoding='utf-8'))['inputs']
    source = args.stage_from.resolve(strict=True) if args.stage_from else None
    for name, entry in entries.items():
        if source:
            stage(source, checkout, entry)
        else:
            hydrate(checkout, entry, consume_parts=args.consume_parts)
        print(f'{name} {entry["bytes"]} {entry["sha256"]}', flush=True)


if __name__ == '__main__':
    main()
