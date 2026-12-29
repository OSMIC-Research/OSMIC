"""Test that damaged packages, manuscripts and environments are reported as failures. Usage: failures.py PACKAGE_ROOT

All damage is done to a temporary copy without version-control metadata. Standard library and the checks of this package only.
"""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path

package = Path(sys.argv[1]).resolve()
done = 0


def integrity(root, accept, text=''):
    global done
    run = subprocess.run([sys.executable, '-B', package / 'checks/integrity.py', root], capture_output=True, text=True)
    out = run.stdout + run.stderr
    assert (run.returncode == 0) == accept and text in out, (accept, text, out[-600:])
    done += 1


with tempfile.TemporaryDirectory() as t:
    t = Path(t).resolve()
    root = t / 'copy'
    shutil.copytree(package, root, ignore=lambda d, names: {'.git'} if Path(d) == package else set(), symlinks=True)
    integrity(root, True)
    first = next(p for p in sorted((root / 'results').iterdir()))
    old = first.read_bytes()
    first.write_bytes(old[:-1] + b'0')
    integrity(root, False, 'changed file')
    first.write_bytes(old.replace(b'\n', b'\r\n'))
    integrity(root, False, 'changed line endings')
    first.unlink()
    integrity(root, False, 'missing file')
    first.symlink_to(package / 'results' / first.name)
    integrity(root, False, 'symbolic link')
    first.unlink()
    first.write_bytes(old)
    for name in ('extra.txt', 'results/.hidden', 'code/bench/tests/__pycache__/x.pyc', 'code/.git', 'results/SHA256SUMS'):
        p = root / name
        made = not p.parent.exists()
        p.parent.mkdir(exist_ok=True)
        p.write_text('gitdir: elsewhere\n')
        integrity(root, False, 'unlisted file: ' + name)
        p.unlink()
        if made:
            p.parent.rmdir()
    (root / 'linked').symlink_to(root / 'results')
    integrity(root, False, 'symbolic link: linked')
    (root / 'linked').unlink()
    os.mkfifo(root / 'pipe')
    integrity(root, False, 'special file')
    (root / 'pipe').unlink()
    git = root / '.git'
    git.write_text('gitdir: ../main/.git/worktrees/copy\n')
    integrity(root, True)
    git.write_text('notes\n')
    integrity(root, False, 'not a repository')
    git.unlink()
    git.mkdir()
    integrity(root, False, 'not a repository')
    for name in ('objects', 'refs'):
        (git / name).mkdir()
    (git / 'HEAD').write_text('ref: refs/heads/main\n')
    (git / 'objects/aa').write_text('x')
    integrity(root, True)
    shutil.rmtree(git)
    git.symlink_to(t)
    integrity(root, False, 'not a repository')
    git.unlink()
    listing = root / 'SHA256SUMS'
    text = listing.read_text()
    for damage, reason in [(text + text.splitlines()[0] + '\n', 'malformed line'), ('', 'empty listing'), (text.replace('  ', ' ', 1), 'malformed line'), (text + '0' * 64 + '  ../outside\n', 'malformed line')]:
        listing.write_text(damage)
        integrity(root, False, reason)
    listing.write_text(text)
    integrity(root, True)

    # The comparison with a manuscript detects a wrong digit, a missing block and an undefined number.
    tables = {p.stem: p.read_text() for p in (package / 'paper/tables').glob('*.tex')}
    good = ''.join(f'%% BEGIN GENERATED {k}\n{v}%% END GENERATED {k}\n' for k, v in tables.items()) + '\\nOurMB{} and more\n'
    digit = tables['ratios'].splitlines()[0]
    cases = [(good, True), (good.replace(digit, digit.replace('2', '3', 1)), False), (good.replace('GENERATED rates', 'GENERATED other'), False), (good + '\\nUnknown{}\n', False)]
    for text, accept in cases:
        (t / 'main.tex').write_text(text)
        run = subprocess.run([sys.executable, '-B', package / 'paper/scripts/make_tables.py', package / 'results', package / 'protocols/published_rq1.csv', t / 'main.tex', '--check'], capture_output=True, text=True)
        assert (run.returncode == 0) == accept, run.stdout + run.stderr
        done += 1

    # A changed observation, a failing compiler and a missing interpreter end the checks with an error.
    frames = root / 'results/primary_frames.csv'
    frames.write_text(frames.read_text().replace(',55788,', ',55789,', 1))
    assert subprocess.run([sys.executable, '-B', root / 'code/check.py'], capture_output=True).returncode != 0
    environment = dict(os.environ, CXX='false')
    assert subprocess.run([sys.executable, '-B', package / 'code/toolchain.py', 'integers', t / 'program'], capture_output=True, env=environment).returncode != 0
    assert subprocess.run(['bash', package / 'check.sh'], capture_output=True, env=dict(os.environ, PYTHON=str(t / 'absent'))).returncode != 0
    assert subprocess.run(['bash', package / 'check.sh', '--unknown'], capture_output=True, env=dict(os.environ, PYTHON=sys.executable)).returncode != 0
    done += 4
print(f'PASS {done} cases of accepted and rejected input')
