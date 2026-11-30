#!/usr/bin/env python3
"""Build immutable numerical app-data release assets locally, without network use.

No Actions runner, Git LFS, source mosaic, rendered palette or app source is used.
The pack contains the original verified numerical files and their attribution.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
import zlib

MAGIC = b'LMCOMP1\n'
NATIVE = 'a166412ebbf2b5abe111d372892cd18eaeee9cfedab53336e72e83a0bfc4d3f6'
STUDY = '6cff5d7f13cfa52d24636d76952b5c44c33e6ae0e88db30ece14fef9f4896ed4'
REPOSITORY = 'https://github.com/livemoon-space/lunar-composition-study'

def sha(data):
    return hashlib.sha256(data).hexdigest()

def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':')) + '\n').encode()

def source_files(native, study, notices):
    result = {}
    def add(path, name, size=None, digest=None):
        if path.is_symlink() or not path.is_file():
            raise ValueError('Missing or symbolic-link source: ' + str(path))
        data = path.read_bytes()
        if size is not None and (len(data) != size or sha(data) != digest):
            raise ValueError('Source integrity mismatch: ' + name)
        result[name] = data
        return data
    n = add(native/'manifest.json', 'AtlasAbundanceNative/manifest.json')
    s = add(study/'manifest.json', 'AtlasAbundance/manifest.json')
    if sha(n) != NATIVE or sha(s) != STUDY:
        raise ValueError('The app readers have not approved these source manifests')
    for name, record in json.loads(n)['files'].items():
        if not re.fullmatch(r'[0-3]/[0-9]+-[0-9]+\.zlib', name):
            raise ValueError('Unexpected native path')
        add(native/name, 'AtlasAbundanceNative/'+name, record['bytes'], record['SHA256'])
    expected = {'abundance.f32', 'quality.u8', 'regional-error.f32'}
    records = json.loads(s)['files']
    if {record['file'] for record in records.values()} != expected:
        raise ValueError('Unexpected study payloads')
    for record in records.values():
        add(study/record['file'], 'AtlasAbundance/'+record['file'], record['bytes'], record['SHA256'])
    add(notices, 'THIRD_PARTY_NOTICES.md')
    return result

def build(native, study, notices, output, version):
    if not re.fullmatch(r'composition-v[1-9][0-9]*', version):
        raise ValueError('Use an immutable composition-vN release tag')
    output.mkdir(parents=True, exist_ok=True)
    pack = output/(version+'.lmcomp')
    descriptor_path = output/'CompositionDownload.json'
    if pack.exists() or descriptor_path.exists():
        raise ValueError('Refusing to overwrite an existing release candidate')
    files = source_files(native, study, notices)
    entries, stored = [], []
    for name, data in sorted(files.items()):
        compressor = zlib.compressobj(6, zlib.DEFLATED, -15)
        compressed = data if name.endswith('.zlib') else compressor.compress(data)+compressor.flush()
        use_deflate = len(compressed) < len(data)-32
        payload = compressed if use_deflate else data
        entries.append(dict(path=name, bytes=len(data), storedBytes=len(payload),
            sha256=sha(data), encoding='deflate' if use_deflate else 'copy'))
        stored.append(payload)
    header = encode(dict(schemaVersion=1, productID='livemoon.composition', version=version, files=entries))
    if len(header) > 1024*1024:
        raise ValueError('Pack inventory exceeds its bound')
    with pack.open('xb') as target:
        target.write(MAGIC+struct.pack('<I', len(header))+header)
        for data in stored:
            target.write(data)
    # Independent decode verifies paths, lengths and every original byte.
    verify(pack, files)
    with pack.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    descriptor = dict(schemaVersion=1, productID='livemoon.composition', version=version,
        url=f'{REPOSITORY}/releases/download/{version}/{pack.name}',
        bytes=pack.stat().st_size, sha256=digest, installedBytes=sum(map(len, files.values()))+len(header),
        inventorySHA256=sha(header),
        fileCount=len(entries), nativeManifestSHA256=NATIVE, studyManifestSHA256=STUDY)
    descriptor_path.write_bytes(encode(descriptor))
    (output/'SHA256SUMS').write_text(f'{digest}  {pack.name}\n{sha(descriptor_path.read_bytes())}  CompositionDownload.json\n')
    return descriptor

def verify(pack, originals):
    with pack.open('rb') as source:
        if source.read(8) != MAGIC:
            raise ValueError('Invalid pack header')
        length = struct.unpack('<I', source.read(4))[0]
        if not 0 < length <= 1024*1024:
            raise ValueError('Invalid inventory size')
        header = json.loads(source.read(length))
        names = [entry['path'] for entry in header['files']]
        if len(names) != len(set(names)) or set(names) != set(originals):
            raise ValueError('Duplicate or incomplete inventory')
        for entry in header['files']:
            payload = source.read(entry['storedBytes'])
            if len(payload) != entry['storedBytes']:
                raise ValueError('Truncated pack')
            data = zlib.decompress(payload, -15) if entry['encoding'] == 'deflate' else payload
            if data != originals[entry['path']] or len(data) != entry['bytes'] or sha(data) != entry['sha256']:
                raise ValueError('Pack round-trip mismatch')
        if source.read(1):
            raise ValueError('Unexpected trailing pack content')

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native', type=Path, required=True)
    parser.add_argument('--study', type=Path, required=True)
    parser.add_argument('--notices', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--version', default='composition-v2')
    args = parser.parse_args()
    print(json.dumps(build(args.native, args.study, args.notices, args.output, args.version), indent=2))
