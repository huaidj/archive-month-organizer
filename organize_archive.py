"""Preview or copy MHTML archives and their sidecars into month folders."""

from __future__ import annotations

import argparse
import email.policy
import html
import json
import os
import quopri
import re
import shutil
import stat
from dataclasses import dataclass
from datetime import date
from email.parser import BytesParser
from pathlib import Path

PROBE_BYTES = 1_048_576
PUBLISH_TIME = re.compile(
    r'''<[^>]+\b(?:id|class)\s*=\s*["'][^"']*\bpublish_time\b[^"']*["'][^>]*>([^<]{1,160})''',
    re.IGNORECASE,
)
DATE = re.compile(r'(\d{4})(?:年|[-/.])(\d{1,2})(?:月|[-/.])(\d{1,2})(?=日|[Tt]|\b)')
ARCHIVE_TYPES = {'.mht', '.mhtml'}


@dataclass(frozen=True)
class Copy:
    source: Path
    month: str

    def describe(self) -> dict[str, str]:
        return {'source': self.source.name, 'destination': f'{self.month}/{self.source.name}'}


def html_documents(raw: bytes):
    message = BytesParser(policy=email.policy.default).parsebytes(raw)
    found = False
    for part in message.walk():
        if part.get_content_type() != 'text/html':
            continue
        payload = part.get_payload(decode=True)
        if payload is None:
            continue
        found = True
        try:
            yield payload.decode(part.get_content_charset() or 'utf-8', errors='replace')
        except LookupError:
            yield payload.decode('utf-8', errors='replace')
    if not found:
        yield quopri.decodestring(raw).decode('utf-8', errors='replace')


def publish_month(path: Path) -> str:
    with path.open('rb') as stream:
        raw = stream.read(PROBE_BYTES)
    for document in html_documents(raw):
        for candidate in PUBLISH_TIME.finditer(document):
            match = DATE.search(html.unescape(candidate.group(1)))
            if match is None:
                continue
            try:
                stamp = date(*(int(part) for part in match.groups()))
            except ValueError:
                continue
            return f'{stamp.year:04d}-{stamp.month:02d}'
    return 'unknown-date'


def regular_file(path: Path) -> bool:
    info = path.lstat()
    reparse = getattr(info, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    return stat.S_ISREG(info.st_mode) and not reparse


def plan(source: Path) -> tuple[int, list[Copy]]:
    archives = {}
    sidecars = {}
    for path in sorted(source.iterdir(), key=lambda item: (item.name.casefold(), item.name)):
        if not regular_file(path):
            continue
        suffix = path.suffix.casefold()
        if suffix in ARCHIVE_TYPES:
            key = path.stem.casefold()
            if key in archives:
                raise ValueError(f'Ambiguous archive stem: {path.stem}')
            archives[key] = path
        elif suffix == '.pdf' or path.name.casefold().endswith('.url.txt'):
            kind = '.pdf' if suffix == '.pdf' else '.url.txt'
            key = (path.name[:-len(kind)].casefold(), kind)
            if key in sidecars:
                raise ValueError(f'Ambiguous sidecar name: {path.name}')
            sidecars[key] = path

    operations = []
    for stem, archive in archives.items():
        month = publish_month(archive)
        operations.append(Copy(archive, month))
        for kind in ('.pdf', '.url.txt'):
            sidecar = sidecars.get((stem, kind))
            if sidecar is not None:
                operations.append(Copy(sidecar, month))
    return len(archives), operations


def apply(target: Path, operations: list[Copy], report: dict) -> None:
    target.mkdir()
    for op in operations:
        if not regular_file(op.source):
            raise ValueError(f'Source is no longer an ordinary file: {op.source.name}')
        folder = target / op.month
        folder.mkdir(exist_ok=True)
        with op.source.open('rb') as src, (folder / op.source.name).open('xb') as dst:
            shutil.copyfileobj(src, dst, length=PROBE_BYTES)
    with (target / 'index.json').open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2, ensure_ascii=False)
        stream.write('\n')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='Directory containing archives and sidecars')
    parser.add_argument('destination', type=Path, help='New directory under an existing parent')
    parser.add_argument('--apply', action='store_true', help='Copy files. Preview is the default.')
    args = parser.parse_args()

    try:
        source = args.source.resolve(strict=True)
        if not source.is_dir():
            raise ValueError('Source must be a directory')
        if args.destination.name in {'', '.', '..'}:
            raise ValueError('Provide a new destination directory name')
        target = args.destination.parent.resolve(strict=True) / args.destination.name
        if os.path.lexists(target):
            raise ValueError('Destination already exists. Choose a new directory.')
        count, operations = plan(source)
        if not operations:
            raise ValueError('No .mht or .mhtml archives found')
        report = {'archives': count, 'files': len(operations), 'copied': args.apply,
                  'operations': [op.describe() for op in operations]}
        if args.apply:
            apply(target, operations, report)
        print(json.dumps(report, indent=2, ensure_ascii=False))
    except (OSError, ValueError) as error:
        parser.exit(1, f'Error: {error}\n')


if __name__ == '__main__':
    main()
