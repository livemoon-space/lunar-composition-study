#!/usr/bin/env python3
"""Verify and extract a pinned numerical composition pack for offline research.

The descriptor comes from this repository or the signed app. Extraction changes
no numerical values and needs no app code, account credential or network access.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import tempfile
import zlib

ROOT = Path(__file__).resolve().parents[1]
FIXED = {'AtlasAbundanceNative/manifest.json', 'AtlasAbundance/manifest.json',
         'AtlasAbundance/abundance.f32', 'AtlasAbundance/quality.u8',
         'AtlasAbundance/regional-error.f32', 'THIRD_PARTY_NOTICES.md'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def unpack(pack, descriptor_file, output):
    if output.exists() or output.is_symlink():
        raise ValueError('Refusing to overwrite an existing destination')
    if descriptor_file.stat().st_size > 8192:
        raise ValueError('Oversized descriptor')
    descriptor = json.loads(descriptor_file.read_bytes())
    if (descriptor['schemaVersion'] != 1 or descriptor['productID'] != 'livemoon.composition'
            or not re.fullmatch(r'composition-v[1-9][0-9]*', descriptor['version'])
            or not 0 < descriptor['bytes'] <= 250_000_000
            or not 0 < descriptor['installedBytes'] <= 300_000_000
            or not 0 < descriptor['fileCount'] <= 2000
            or pack.stat().st_size != descriptor['bytes']):
        raise ValueError('Invalid descriptor or pack size')
    with pack.open('rb') as stream:
        if hashlib.file_digest(stream, 'sha256').hexdigest() != descriptor['sha256']:
            raise ValueError('Pack checksum mismatch')
        stream.seek(0)
        if stream.read(8) != b'LMCOMP1\n':
            raise ValueError('Invalid pack header')
        size = struct.unpack('<I', stream.read(4))[0]
        if not 0 < size <= 1024*1024:
            raise ValueError('Invalid inventory size')
        inventory = stream.read(size)
        if len(inventory) != size or sha(inventory) != descriptor['inventorySHA256']:
            raise ValueError('Inventory checksum mismatch')
        header = json.loads(inventory)
        entries = header['files']
        if (header['schemaVersion'] != 1 or header['productID'] != descriptor['productID']
                or header['version'] != descriptor['version']
                or len(entries) != descriptor['fileCount']
                or len({entry['path'] for entry in entries}) != len(entries)):
            raise ValueError('Invalid inventory')
        for entry in entries:
            allowed = entry['path'] in FIXED or re.fullmatch(r'AtlasAbundanceNative/[0-3]/[0-9]+-[0-9]+\.zlib', entry['path'])
            if (not allowed or not 0 < entry['bytes'] <= 8*1024*1024
                    or not 0 < entry['storedBytes'] <= 8*1024*1024
                    or entry['encoding'] not in ('copy', 'deflate')):
                raise ValueError('Invalid file entry')
        if (sum(entry['storedBytes'] for entry in entries)+12+size != descriptor['bytes']
                or sum(entry['bytes'] for entry in entries)+size != descriptor['installedBytes']):
            raise ValueError('Inconsistent inventory sizes')
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix='.composition-', dir=output.parent) as temporary:
            staging = Path(temporary)
            for entry in entries:
                stored = stream.read(entry['storedBytes'])
                if len(stored) != entry['storedBytes']:
                    raise ValueError('Truncated payload')
                if entry['encoding'] == 'deflate':
                    decoder = zlib.decompressobj(-15)
                    raw = decoder.decompress(stored, entry['bytes']+1)
                    if not decoder.eof or decoder.unused_data or decoder.unconsumed_tail:
                        raise ValueError('Invalid compressed payload')
                else:
                    raw = stored
                if len(raw) != entry['bytes'] or sha(raw) != entry['sha256']:
                    raise ValueError('File checksum mismatch: '+entry['path'])
                target = staging/entry['path']
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open('xb') as destination:
                    destination.write(raw)
            if stream.read(1):
                raise ValueError('Unexpected trailing bytes')
            for folder, key in (('AtlasAbundanceNative', 'nativeManifestSHA256'), ('AtlasAbundance', 'studyManifestSHA256')):
                if sha((staging/folder/'manifest.json').read_bytes()) != descriptor[key]:
                    raise ValueError('Source manifest checksum mismatch')
            (staging/'inventory.json').write_bytes(inventory)
            staging.rename(output)
    return descriptor


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('pack', type=Path)
    parser.add_argument('--descriptor', type=Path, default=ROOT/'data/app-download.json')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    result = unpack(args.pack, args.descriptor, args.output)
    print(f"Verified and extracted {result['version']}: {result['fileCount']} files, {result['installedBytes']} bytes")
