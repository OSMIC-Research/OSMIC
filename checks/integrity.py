"""Compare every regular file of the package with SHA256SUMS. Usage: integrity.py [PACKAGE_ROOT]

The only exception is version-control metadata at the package root: a .git directory with HEAD, objects and refs, or the .git file of a
linked worktree. Symbolic links, special files, unlisted files, missing files and changed files are errors. Standard library only.
"""
import hashlib, os, re, stat, sys
from pathlib import Path

NAME = 'SHA256SUMS'


def git_metadata(path):
    info = path.lstat()
    if stat.S_ISDIR(info.st_mode):
        return all((path / n).exists() for n in ('HEAD', 'objects', 'refs')) and (path / 'HEAD').is_file()
    if stat.S_ISREG(info.st_mode) and info.st_size < 4096:
        return re.fullmatch(rb'gitdir: [^\r\n]+\r?\n?', path.read_bytes()) is not None
    return False


def survey(root):
    """Relative names of all regular files. The root .git entry is removed before the walk descends."""
    found, errors = set(), []
    for folder, dirs, files in os.walk(root, followlinks=False):
        here = Path(folder)
        if here == root:
            for group in (dirs, files):
                if '.git' in group:
                    if git_metadata(root / '.git'):
                        group.remove('.git')
                    else:
                        errors.append('not a repository: .git')
        for name in [*dirs, *files]:
            path = here / name
            label, mode = path.relative_to(root).as_posix(), path.lstat().st_mode
            if stat.S_ISLNK(mode):
                errors.append('symbolic link: ' + label)
            elif stat.S_ISREG(mode):
                found.add(label)
            elif not stat.S_ISDIR(mode):
                errors.append('special file: ' + label)
    return found, errors


def verify(root):
    root = Path(root).resolve()
    listing = root / NAME
    if listing.is_symlink() or not listing.is_file():
        return 0, [NAME + ' is missing or redirected']
    data, expected, errors = listing.read_bytes(), {}, []
    for line in data.decode('utf-8').splitlines():
        match = re.fullmatch(r'([0-9a-f]{64})  ([^\0]+)', line)
        parts = Path(match[2]).parts if match else ()
        if not match or match[2].startswith('/') or '..' in parts or match[2] != Path(match[2]).as_posix() or match[2] in expected or match[2] == NAME:
            errors.append('malformed line: ' + line[:80])
            continue
        expected[match[2]] = match[1]
    found, problems = survey(root)
    errors += problems
    errors += ['unlisted file: ' + n for n in sorted(found - {NAME} - set(expected))]
    errors += ['missing file: ' + n for n in sorted(set(expected) - found)]
    for name in sorted(found & set(expected)):
        content = (root / name).read_bytes()
        if hashlib.sha256(content).hexdigest() != expected[name]:
            converted = b'\r\n' in content and hashlib.sha256(content.replace(b'\r\n', b'\n')).hexdigest() == expected[name]
            errors.append(('changed line endings, clone with core.autocrlf=false: ' if converted else 'changed file: ') + name)
    if not expected:
        errors.insert(0, 'empty listing')
    return len(expected), errors


if __name__ == '__main__':
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
    count, errors = verify(root)
    if errors:
        sys.exit('\n'.join(['FAIL integrity', *errors[:40]]))
    print(f'PASS {count} files match {NAME} ({hashlib.sha256((root / NAME).read_bytes()).hexdigest()})')
