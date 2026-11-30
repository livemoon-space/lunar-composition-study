"""Research extraction must preserve verified bytes and reject escaping paths."""
import hashlib
import json
from pathlib import Path
import struct
import tempfile
import unittest
import zlib

from unpack_app_data import unpack


class AppDataChecks(unittest.TestCase):
    def fixture(self, root, path='AtlasAbundance/abundance.f32', compressed=None):
        files = {'AtlasAbundanceNative/manifest.json': b'{}', 'AtlasAbundance/manifest.json': b'{}', path: b'1234'}
        entries, payloads = [], []
        for name, raw in files.items():
            stored = raw if compressed is None or name != path else compressed
            entries.append(dict(path=name, bytes=len(raw), storedBytes=len(stored),
                                sha256=hashlib.sha256(raw).hexdigest(),
                                encoding='copy' if stored == raw else 'deflate'))
            payloads.append(stored)
        header = json.dumps(dict(schemaVersion=1, productID='livemoon.composition', version='composition-v2', files=entries)).encode()
        data = b'LMCOMP1\n'+struct.pack('<I', len(header))+header+b''.join(payloads)
        pack = root/'fixture.lmcomp'; pack.write_bytes(data)
        descriptor = root/'descriptor.json'
        descriptor.write_text(json.dumps(dict(schemaVersion=1, productID='livemoon.composition', version='composition-v2',
            bytes=len(data), installedBytes=sum(map(len, files.values()))+len(header), fileCount=len(files),
            sha256=hashlib.sha256(data).hexdigest(), inventorySHA256=hashlib.sha256(header).hexdigest(),
            nativeManifestSHA256=hashlib.sha256(b'{}').hexdigest(), studyManifestSHA256=hashlib.sha256(b'{}').hexdigest())))
        return pack, descriptor

    def test_extracts_exact_bytes_and_refuses_existing_destination(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); pack, descriptor = self.fixture(root)
            output = root/'extracted'
            unpack(pack, descriptor, output)
            self.assertEqual((output/'AtlasAbundance/abundance.f32').read_bytes(), b'1234')
            with self.assertRaises(ValueError): unpack(pack, descriptor, output)

    def test_corruption_never_activates_an_extracted_product(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); pack, descriptor = self.fixture(root)
            pack.write_bytes(pack.read_bytes()[:-1]+b'X')
            with self.assertRaises(ValueError): unpack(pack, descriptor, root/'extracted')
            self.assertFalse((root/'extracted').exists())

    def test_rejects_escaping_inventory_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); pack, descriptor = self.fixture(root, '../escape')
            with self.assertRaises(ValueError): unpack(pack, descriptor, root/'extracted')
            self.assertFalse((root/'extracted').exists())
            self.assertFalse((root/'escape').exists())

    def test_deflate_is_bounded_and_must_end_at_the_declared_payload(self):
        for raw in (b'1234', b'x'*10000):
            for suffix in (b'', b'extra'):
                compressor = zlib.compressobj(wbits=-15)
                compressed = compressor.compress(raw)+compressor.flush()+suffix
                with tempfile.TemporaryDirectory() as temporary:
                    root = Path(temporary); pack, descriptor = self.fixture(root, compressed=compressed)
                    if raw == b'1234' and not suffix:
                        unpack(pack, descriptor, root/'extracted')
                    else:
                        with self.assertRaises(ValueError): unpack(pack, descriptor, root/'extracted')
                        self.assertFalse((root/'extracted').exists())


if __name__ == '__main__':
    unittest.main()
