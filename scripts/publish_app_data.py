#!/usr/bin/env python3
"""Upload a verified data candidate using the operator's GitHub CLI account.

All work is local except GitHub Release asset upload. This creates no Actions
workflow, LFS objects, billing settings or repository-visibility changes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

REPO = 'livemoon-space/lunar-composition-study'

def run(*args, **kwargs):
    return subprocess.run(args, check=True, **kwargs)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('--publish', action='store_true', help='Publish the release within the current repository visibility; otherwise create a draft')
    args = parser.parse_args()
    candidate = args.candidate.resolve()
    descriptor_file = candidate/'CompositionDownload.json'
    descriptor = json.loads(descriptor_file.read_bytes())
    tag = descriptor['version']
    pack = candidate/(tag+'.lmcomp')
    if descriptor['url'] != f'https://github.com/{REPO}/releases/download/{tag}/{pack.name}':
        raise ValueError('Unexpected release destination')
    with pack.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    if pack.stat().st_size != descriptor['bytes'] or digest != descriptor['sha256']:
        raise ValueError('Pack integrity mismatch')
    expected = f'{digest}  {pack.name}\n{hashlib.sha256(descriptor_file.read_bytes()).hexdigest()}  CompositionDownload.json\n'
    if (candidate/'SHA256SUMS').read_text() != expected:
        raise ValueError('Checksum asset is inconsistent')
    root = Path(__file__).resolve().parents[1]
    run('git', '-C', str(root), 'rev-parse', '--verify', 'refs/tags/'+tag, stdout=subprocess.DEVNULL)
    # Fail before mutation if the active CLI credential cannot access this repo.
    run('gh', 'repo', 'view', REPO, '--json', 'nameWithOwner', stdout=subprocess.DEVNULL)
    previous = subprocess.run(['gh', 'release', 'view', tag, '--repo', REPO], capture_output=True)
    if previous.returncode == 0:
        raise ValueError('Release already exists; refusing to overwrite pinned assets')
    command = ['gh', 'release', 'create', tag, str(pack), str(descriptor_file), str(candidate/'SHA256SUMS'),
        '--repo', REPO, '--verify-tag', '--title', 'FeO/TiO2 app data '+tag,
        '--notes-file', str(root/'docs/APP_DATA_RELEASE_NOTES.md')]
    if not args.publish:
        command.append('--draft')
    run(*command)

if __name__ == '__main__':
    main()
