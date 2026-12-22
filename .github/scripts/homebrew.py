#!/usr/bin/env python3
"""Commit verified release checksums directly to the Homebrew tap."""
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import urllib.error
import urllib.request

from release import CONFIG, metadata, recovery_tag, verify_write

TAP = 'https://api.github.com/repos/steipete/homebrew-tap/contents/'
CASK_URL = f'https://github.com/{CONFIG["repository"]}/releases/download/v#{{version}}/{CONFIG["app"]}-#{{version}}.zip'
SOURCE_URL = f'https://github.com/{CONFIG["repository"]}/archive/refs/tags/v'
MAX_ATTEMPTS = 3


def api(path, data=None):
    request = urllib.request.Request(
        TAP + path + ('?ref=main' if data is None else ''),
        headers={'Authorization': 'Bearer ' + os.environ['GH_TOKEN'],
                 'Accept': 'application/vnd.github+json', 'Content-Type': 'application/json'},
        data=json.dumps(data).encode() if data is not None else None,
        method='PUT' if data is not None else 'GET')
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def field(source, key, pattern):
    match = re.search(rf'^  {key} "{pattern}"$', source, re.M)
    declarations = re.findall(rf'^[ \t]*{key}\b.*$', source, re.M)
    if not match or len(declarations) != 1:
        raise ValueError(f'Unexpected Homebrew {key} layout')
    return match


def rewrite(source, version, digest, *, formula):
    if formula:
        if re.search(r'^[ \t]*version\b', source, re.M):
            raise ValueError('Unexpected formula version layout: expected version inferred from URL')
        old = field(source, 'url', re.escape(SOURCE_URL) + r'(\d+\.\d+\.\d+)\.tar\.gz')
        replacement = f'  url "{SOURCE_URL}{version}.tar.gz"'
    else:
        field(source, 'url', re.escape(CASK_URL))
        old = field(source, 'version', r'(\d+\.\d+\.\d+)')
        replacement = f'  version "{version}"'
    if tuple(map(int, old[1].split('.'))) > tuple(map(int, version.split('.'))):
        raise ValueError(f'Refusing to downgrade from {old[1]} to {version}')
    source = old.re.sub(replacement, source)
    checksum = field(source, 'sha256', r'[0-9a-f]{64}')
    return checksum.re.sub(f'  sha256 "{digest}"', source)


def main():
    if os.environ.get('DRY_RUN') != 'false':
        raise ValueError('No tap writes in dry runs')
    version = recovery_tag()[1:] if 'HOMEBREW_RECOVERY_TAG' in os.environ else metadata()[0]
    app = CONFIG['app']
    archive = Path('release-assets', f'{app}-{version}.zip')
    cask_digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    with urllib.request.urlopen(f'{SOURCE_URL}{version}.tar.gz', timeout=120) as download:
        formula_digest = hashlib.sha256(download.read()).hexdigest()
    files = {f'Casks/{app.lower()}.rb': cask_digest, f'Formula/{app.lower()}.rb': formula_digest}
    for attempt in range(MAX_ATTEMPTS):
        # Validate both files before either commit. A conflict can leave one already current.
        updates = []
        for path, digest in files.items():
            current = api(path)
            source = base64.b64decode(current['content']).decode()
            updated = rewrite(source, version, digest, formula=path.startswith('Formula/'))
            if updated != source:
                updates.append((path, current['sha'], updated))
        for path, sha, updated in updates:
            try:
                api(path, {'message': f'chore: update {path} to {version}',
                           'sha': sha, 'branch': 'main',
                           'content': base64.b64encode(updated.encode()).decode()})
            except urllib.error.HTTPError as error:
                error.close()
                if error.code != 409 or attempt == MAX_ATTEMPTS - 1:
                    raise
                break
            verify_write(lambda: api(path), sha, updated.encode(), path)
        else:
            return


if __name__ == '__main__':
    main()
