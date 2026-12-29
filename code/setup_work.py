"""Create a private work directory for a full replay and stage the pinned third-party sources in it.

Usage: setup_work.py WORK [--all-controls] [--mirror DIR] [--metadata DIR]
WORK is a new or empty directory outside this package, or a directory that this script prepared before. Every location and every existing
file is examined before the first write. Downloaded code is checked against its size and SHA-256 digest and is not executed.
"""
import argparse, hashlib, json, os, re, sys
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]
MARKER, MARK = 'STUDY_WORKSPACE', b'Independent log compression replay workspace\n'
FOLDERS = 'source catalog tmp cache external env env/bin inputs logs records replay evidence archive'.split()


def refuse(reason):
    sys.exit('setup refused: ' + reason)


def location(given):
    if not str(given).strip():
        refuse('the work directory needs a name')
    if given.is_symlink() and not given.exists():
        refuse(f'{given} is a broken link')
    root = given.resolve()
    if root == PACKAGE or PACKAGE in root.parents:
        refuse(f'{root} lies inside the package')
    if root in (Path(root.anchor), Path.home().resolve()) or root in PACKAGE.parents:
        refuse(f'{root} is not a dedicated work directory')
    if root.exists():
        if not root.is_dir():
            refuse(f'{root} is not a directory')
        marker = root / MARKER
        if any(root.iterdir()) and (marker.is_symlink() or not marker.is_file() or marker.read_bytes() != MARK):
            refuse(f'{root} is occupied')
    elif not next(p for p in root.parents if p.exists()).is_dir():
        refuse(f'{root} has a file among its parents')
    return root


def inspect(root, name, content=None):
    """Reject a redirected or unexpected entry at root/name and at every directory above it."""
    parts = Path(name).parts
    if not parts or Path(name).is_absolute() or '..' in parts:
        refuse(f'unsafe name {name}')
    path = root
    for i, part in enumerate(parts):
        path = path / part
        if path.is_symlink():
            refuse(f'{path} is a symbolic link')
        if path.exists():
            last = i + 1 == len(parts)
            if last and content is not None:
                if not path.is_file() or path.read_bytes() != content:
                    refuse(f'{path} differs from the pinned content')
            elif not path.is_dir():
                refuse(f'{path} is not a directory')
    return path


def fetch(url):
    import requests
    with requests.get(url, timeout=(20, 90)) as response:
        response.raise_for_status()
        return response.content


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('work', type=Path)
    parser.add_argument('--metadata', type=Path, default=PACKAGE / 'protocols/upstream')
    parser.add_argument('--mirror', type=Path, help='directory with one folder per third-party system')
    parser.add_argument('--all-controls', action='store_true')
    a = parser.parse_args()
    root = location(a.work)
    plan = {MARKER: MARK}
    for name in ('loghub-record', 'cray-sources'):
        if (a.metadata / (name + '.json')).is_file():
            plan[f'catalog/{name}.json'] = (a.metadata / (name + '.json')).read_bytes()
    manifest = json.loads((a.metadata / 'upstream_sources.json').read_text())
    groups = [g for g in (('lognexus', 'denum', 'loglite') if a.all_controls else ('lognexus',)) if g in manifest]
    wanted = {}
    for group in groups:
        spec = manifest[group]
        match = re.fullmatch(r'https://github\.com/([A-Za-z0-9._/-]+)\.git', spec['repo'])
        if not match or not re.fullmatch('[0-9a-f]{40}', spec['commit']):
            refuse('malformed source pin ' + group)
        for item in spec['files']:
            wanted[f"external/{group}/{item['name']}"] = (group, item, f"https://raw.githubusercontent.com/{match[1]}/{spec['commit']}/{item['name']}")
    for name in FOLDERS:
        inspect(root, name)
    for name, content in plan.items():
        inspect(root, name, content)
    for name, (group, item, url) in wanted.items():
        path = inspect(root, str(Path(name).parent)) / Path(name).name
        if path.is_symlink():
            refuse(f'{path} is a symbolic link')
        content = path.read_bytes() if path.exists() else (a.mirror / group / item['name']).read_bytes() if a.mirror else fetch(url)
        if len(content) != item['size'] or hashlib.sha256(content).hexdigest() != item['sha256']:
            refuse('content differs from the pin of ' + name)
        plan[name] = content
    os.umask(0o077)
    root.mkdir(parents=True, exist_ok=True)
    for name in FOLDERS:
        (root / name).mkdir(parents=True, exist_ok=True)
    for name, content in plan.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            with path.open('xb') as f:
                f.write(content)
    print(f'ready {root}, {len(wanted)} pinned source files verified for {", ".join(groups)}')


if __name__ == '__main__':
    main()
