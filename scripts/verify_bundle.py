#!/usr/bin/env python3
"""Check the curated inventory, numerical archive and exported-map fixtures."""
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from build_maps import MISSING, colourise

ROOT = Path(__file__).resolve().parents[1]


def sha(content):
    return hashlib.sha256(content).hexdigest()


def distributed_files():
    return {p.relative_to(ROOT).as_posix(): p for p in ROOT.rglob('*')
            if p.is_file() and not any(part in ('.git', 'work', '.venv', '__pycache__') for part in p.relative_to(ROOT).parts)
            and p.name != 'bundle-manifest.json'}


def main():
    manifest = json.loads((ROOT/'bundle-manifest.json').read_text())
    files = distributed_files()
    if set(files) != set(manifest['files']):
        raise ValueError('File inventory mismatch')
    for name, path in files.items():
        if path.name.lower() == 'agents.md' or path.name.lower().startswith('source_use'):
            raise ValueError('Excluded publication file: '+name)
        data = path.read_bytes(); expected = manifest['files'][name]
        if len(data) != expected['bytes'] or sha(data) != expected['SHA256']:
            raise ValueError('File integrity mismatch: '+name)

    metadata = json.loads((ROOT/'data/study-metadata.json').read_text())
    with np.load(ROOT/'data/study.npz') as study:
        for key, channels in [('clementine', 2), ('kaguya', 2), ('wac', 1)]:
            a = study[key]
            assert a.shape == (720, 1440, channels)
            assert sha(a.astype('<f4').tobytes()) == metadata[key]['payloadSHA256']
        for key in ('clementine', 'kaguya'):
            source, filled, q = study[key], study[key+'_filled'], study[key+'_quality']
            error = study[key+'_regional_error']
            assert filled.shape == q.shape == error.shape == (720, 1440, 2)
            assert np.isin(q, [0, 1, 2, 3]).all()
            observed = source >= 0
            assert np.array_equal(filled[observed], source[observed])
            assert np.array_equal(q == 1, observed)
            assert np.array_equal(filled >= 0, (q == 1) | (q == 2))
            assert (q == 2).sum((0, 1)).tolist() == metadata[key+'_fusion']['predictedChannelCounts']
            for array, record, dtype in [(filled, 'field', '<f4'), (q, 'quality', 'u1'), (error, 'regionalError', '<f4')]:
                assert sha(array.astype(dtype).tobytes()) == metadata[key+'_fusion']['files'][record]['SHA256']

        # Independent coordinate/value fixtures predate these map exports.
        # Fine original values must map to the expected palette colour. Where a
        # fixture is absent, independently select a supported coarse prediction.
        fixtures = json.loads((ROOT/'results/sampling-fixtures.json').read_text())
        expected_values = []
        for item in fixtures:
            vals = np.array([MISSING if v is None or v < 0 else int(np.floor(v*100+.5)) for v in item['values']], dtype=np.uint16)
            lat = 90-(item['y']+.5)*180/6144
            yy = min(719, int((90-lat)*4)); xx = min(1439, int((item['x']+.5)*1440/12288))
            for ch in range(2):
                if vals[ch] == MISSING and abs(lat) < 65 and study['clementine_quality'][yy, xx, ch] == 2:
                    vals[ch] = int(np.floor(np.float32(study['clementine_filled'][yy, xx, ch])*np.float32(100)+np.float32(.5)))
            expected_values.append(vals)
        values = np.array(expected_values)
        for mode in ('feo', 'tio2', 'bivariate'):
            colours = colourise(values, np.ones_like(values), mode)
            with Image.open(ROOT/f'maps/{mode}-equirectangular.png') as img:
                assert img.size == (12288, 6144) and img.mode == 'RGB'
                actual = np.array([img.getpixel((f['x'], f['y'])) for f in fixtures])
                np.testing.assert_equal(actual, colours)
                assert img.getpixel((0, 0)) == (218, 222, 222)

    native_hash = sha((ROOT/'data/native-manifest.json').read_bytes())
    audit = json.loads((ROOT/'results/native-validation.json').read_text())
    maps = json.loads((ROOT/'maps/map-metadata.json').read_text())
    assert native_hash == audit['manifestSHA256'] == maps['nativeManifestSHA256']
    assert maps['generatorSHA256'] == sha((ROOT/'scripts/build_maps.py').read_bytes())
    archived = json.loads((ROOT/'results/fusion-validation.json').read_text())
    assert archived['generatorSHA256'] == sha((ROOT/'scripts/audit_abundance_fusion.py').read_bytes())
    assert archived['candidateFile']['SHA256'] == sha((ROOT/'results/fusion-gap-predictions.npz').read_bytes())
    for name in ('FeO', 'TiO2', 'joint'):
        assert abs(sum(maps['coverage'][name])-1) < 1e-10
    print(f'Verified {len(files)} files, all sparse inputs and reconstruction payloads, and 128 fixtures in each of three current maps.')


if __name__ == '__main__':
    main()
