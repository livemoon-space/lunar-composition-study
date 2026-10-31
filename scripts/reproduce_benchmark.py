#!/usr/bin/env python3
"""Expand compact, hash-verified study inputs and rerun the archived benchmark."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from audit_abundance_fusion import run

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', type=Path, default=ROOT/'work/benchmark')
    args = parser.parse_args()
    meta = json.loads((ROOT/'data/study-metadata.json').read_text())
    with np.load(ROOT/'data/study.npz') as archive:
        for key, folder, name in [('clementine', 'abundance-assets', 'abundance.f32'),
                                  ('kaguya', 'kaguya-abundance-assets', 'abundance.f32'),
                                  ('wac', 'wac-titanium-reference', 'tio2.f32')]:
            destination = args.work/'inputs'/folder
            destination.mkdir(parents=True, exist_ok=True)
            content = archive[key].astype('<f4').tobytes()
            if hashlib.sha256(content).hexdigest() != meta[key]['payloadSHA256']:
                raise ValueError('Input checksum mismatch: '+key)
            (destination/name).write_bytes(content)
            (destination/'manifest.json').write_text(json.dumps(meta[key], indent=2)+'\n')
    run(args.work/'inputs', args.work/'results')


if __name__ == '__main__':
    main()
