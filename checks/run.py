"""Run the offline checks in parallel and report every failure. Usage: run.py [--all]"""
import csv, json, os, random, subprocess, sys, tempfile, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'checks'), str(ROOT / 'code')]
import integrity, toolchain

TESTS, BENCH = ROOT / 'checks', ROOT / 'code/bench/tests'
METHODS = json.loads((ROOT / 'protocols/profile.json').read_text())['tests']


def execute(*command, **options):
    run = subprocess.run([str(c) for c in command], capture_output=True, text=True, timeout=1200, **options)
    if run.returncode:
        raise RuntimeError(f"exit {run.returncode}: {(run.stdout + run.stderr)[-3000:]}")
    return run.stdout


def python(script, *arguments):
    return execute(sys.executable, '-B', script, *arguments)


def last(text):
    return text.strip().splitlines()[-1]


def fixture(folder, records=20000):
    """Generated records with interleaved jobs, two layouts, a clock and hexadecimal words."""
    rng, state = random.Random(11), {7000 + 13 * i: i * i for i in range(9)}
    path = folder / 'Generated/Generated.log'
    path.parent.mkdir(parents=True)
    with path.open('w') as f:
        for i in range(records):
            job = rng.choice(list(state))
            state[job] += rng.choice([1, 1, 1, 2, 9])
            clock = f'{i // 1800 % 24:02}:{i // 30 % 60:02}:{i * 2 % 60:02}'
            f.write(f'{clock} job {job} step {state[job]} took {rng.randrange(90)} ms\n' if rng.random() < .8 else f'{clock} worker {rng.randrange(4)} commit {rng.getrandbits(48):012x} job {job}\n')
    return path


def grid(program):
    """The generated channels are recomputed and compared as numbers with the recorded table."""
    rows = list(csv.reader(execute(program).splitlines()))
    with (ROOT / 'results/lab_grid.csv').open(newline='') as f:
        old = list(csv.reader(f))
    assert rows[0] == old[0] and len(rows) == len(old) == 271
    for a, b in zip(rows[1:], old[1:]):
        for u, w in zip(map(float, a), map(float, b), strict=True):
            assert abs(u - w) <= 1e-9 * max(1, abs(w)), (a, b)
    return 'PASS 270 generated channels equal the recorded table'


def receivers(program, log):
    """Both searches restore the same bytes. The label re-encoding and the evaluation counter accept the same frames."""
    with tempfile.TemporaryDirectory(dir=log.parents[1]) as t:
        frames = Path(t) / 'archive/Generated/frames'
        frames.parent.mkdir(parents=True)
        execute(program['study'], 'enc', 'v2_mix', 2, 100000, log, frames)
        for name in ('study', 'envelope'):
            execute(program[name], 'one', frames / 'chunk_0.ilc', Path(t) / name)
            assert (Path(t) / name).read_bytes() == log.read_bytes(), name
        cells = execute(program['credit_audit'], Path(t) / 'archive', log.parents[1], 'Generated', 1).strip().split(',')
        assert len(cells) == 24 and 0 < int(cells[-3]) <= int(cells[-2]) <= int(cells[-1]) and int(cells[4]) > 0
        counts = list(map(int, execute(program['inverse_probes'], frames / 'chunk_0.ilc', log).strip().split(',')))
        assert counts[5] > 0 and counts[7] < counts[9] and counts[11] <= 4 and counts[13] <= 60
    return f'PASS both searches, two label codes and {counts[5]:,} counted searches on generated records'


def main():
    everything = sys.argv[1:] == ['--all']
    if sys.argv[1:] and not everything:
        sys.exit('usage: check.sh [--all]')
    if sys.version_info < (3, 11) or not __debug__:
        sys.exit('Python 3.11 or later without optimization is required')
    count, errors = integrity.verify(ROOT)
    if errors:
        sys.exit('\n'.join(['FAIL integrity', *errors[:40]]))
    print(f'PASS integrity: {count} files', flush=True)
    start, failed = time.monotonic(), []
    with tempfile.TemporaryDirectory(prefix='osmic-check-') as t:
        t = Path(t).resolve()
        if ROOT == t or ROOT in t.parents:
            sys.exit('the temporary directory lies inside the package')
        for name in ('bin', 'cache', 'data'):
            (t / name).mkdir()
        os.environ['MPLCONFIGDIR'] = str(t / 'cache')
        log = fixture(t / 'data')
        names = ['study', 'integers', 'density', 'libraries', 'mechanism', 'worked_example'] + (['envelope', 'mixture_experiment', 'credit_audit', 'inverse_probes'] if everything else [])
        with ThreadPoolExecutor(max(2, min(4, os.cpu_count() or 2))) as pool:
            built = {n: pool.submit(toolchain.build, n, t / 'bin' / n) for n in names}
            if everything:
                for n in ('study', 'mechanism'):
                    built[n + '_sanitized'] = pool.submit(toolchain.build, n, t / 'bin' / (n + '_sanitized'), True)
            program = {}
            for n, f in built.items():
                try:
                    program[n] = f.result()
                except Exception as e:
                    failed.append(f'compile {n}')
                    print(f'FAIL compile {n}: {e}', flush=True)
            jobs = {'analysis': lambda: last(python(ROOT / 'code/check.py')), 'statistics': lambda: python(BENCH / 'score_test.py').strip()}
            if not failed:
                for n in ('integers', 'density', 'libraries', 'mechanism'):
                    jobs[n] = lambda n=n: last(execute(program[n]))

                def example():
                    assert json.loads(execute(program['worked_example'])) == json.loads((ROOT / 'results/worked_example.json').read_text())
                    return 'PASS worked example equals the recorded one'
                jobs['worked example'] = example
                for m in (METHODS if everything else METHODS[:1]):
                    jobs['round trip ' + m] = lambda m=m: last(python(BENCH / 'roundtrip.py', program['study'], m))
                if everything:
                    for m in ('v2_mix', 'v2_plain'):
                        jobs['block boundaries ' + m] = lambda m=m: last(python(BENCH / 'boundaries.py', program['study'], m))
                    jobs['generated channels'] = lambda: grid(program['mixture_experiment'])
                    jobs['receivers'] = lambda: receivers(program, log)
                    jobs['sanitized round trip'] = lambda: last(python(BENCH / 'roundtrip.py', program['study_sanitized'], 'v2_mix'))
                    jobs['sanitized mechanism'] = lambda: last(execute(program['mechanism_sanitized']))
            if everything:
                jobs['paths'] = lambda: last(python(TESTS / 'path_safety.py', ROOT))
                jobs['failures'] = lambda: last(python(TESTS / 'failures.py', ROOT))

                def output():
                    text = execute('bash', ROOT / 'reproduce.sh', t / 'output', env=dict(os.environ, PYTHON=sys.executable))
                    assert len(list((t / 'output/figures').glob('*.svg'))) == 5
                    return last(text).split(' in ')[0]
                jobs['regeneration'] = output
            running = {n: pool.submit(f) for n, f in jobs.items()}
            for n, f in running.items():
                try:
                    print(f'{f.result()}  [{n}]', flush=True)
                except Exception as e:
                    failed.append(n)
                    print(f'FAIL {n}: {type(e).__name__} {e}', flush=True)
    if failed:
        sys.exit(f"FAIL {len(failed)} of {len(built) + len(jobs)} steps: {', '.join(failed)}")
    print(f'PASS all {len(built)} programs and {len(jobs)} checks in {time.monotonic() - start:.0f} s')


if __name__ == '__main__':
    main()
