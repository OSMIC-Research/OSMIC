"""Recompute the study from its recorded observations. No log file and no network access is needed. Usage: check.py"""
import hashlib, itertools, json, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path[:0] = [str(HERE), str(ROOT / 'paper/scripts')]
import numpy as np
import pandas as pd
import credit_audit, inverse_probes, inverse_timing, mixture_experiment
import make_tables
from bench.compare import effect, exact_sign, holm, plan, sensitivities

CFG = json.loads((ROOT / 'protocols/profile.json').read_text())
M, OURS = ['cr', 'cs', 'ds'], CFG['method']


def read(name):
    return pd.read_csv(ROOT / 'results' / (name + '.csv'), float_precision='round_trip')


def same(a, b):
    np.testing.assert_allclose(a, b, rtol=2e-13, atol=1e-14)


def runs(a, count, exact=True):
    assert len(a) == count and np.isfinite(a[M].to_numpy()).all()
    assert (a[['input', 'archive', 'restored', 'encode_ext_s', 'decode_ext_s']] > 0).all().all()
    assert (a.chunks == np.ceil(a.lines / 100000)).all() and a.token_match.eq(True).all()
    if exact:
        assert a.byte_match.eq(True).all() and (a.restored == a.input).all()
    same(a.cr, a.input / a.archive)
    same(a.cs, a.input / (2**20 * a.encode_ext_s))
    same(a.ds, a.restored / (2**20 * a.decode_ext_s))


def medians(a, table, count, repeated=True, exact=True):
    """The summary table holds the median of three runs up to 192 MiB and the single run above."""
    assert a.dataset.nunique() == len(table) == 16 and not a.duplicated(['dataset', 'replicate']).any()
    runs(a, count, exact)
    for name, u in a.groupby('dataset'):
        s, n = table.loc[name], 3 if repeated and u.input.iloc[0] <= 192 * 2**20 else 1
        assert len(u) == n == s.repeats and sorted(u.replicate) == list(range(1, n + 1)) and u.input_id.nunique() == 1
        assert all((u[f] == s[f]).all() for f in ['archive', 'lines', 'chunks', 'restored'])
        for m in M:
            same([s[m], s[m + '_lo'], s[m + '_hi']], [u[m].median(), u[m].min(), u[m].max()])


def contrasts(actual, expected):
    for k in expected:
        if k in ('worst', 'endpoint'):
            assert list(actual[k]) == list(expected[k])
        else:
            same(actual[k], expected[k])


def primary():
    ref = read('reference').set_index('dataset')
    ours = read('primary').set_index('dataset').loc[ref.index]
    inputs = pd.read_csv(ROOT / 'protocols/inputs.csv').set_index('dataset').loc[ref.index]
    assert ours.input_id.equals(inputs.sha256) and ref.bytes.equals(inputs['size']) and ours.input.equals(inputs['size'])
    assert ref.lines.equals(ours.lines) and ref.chunks.equals(ours.chunks) and int(ref.chunks.sum()) == 3797
    medians(read('replications'), ours, 38)
    a = read('reference_runs')
    assert len(a) == 54
    medians(a[a['mode'] == 'LN'], ref, 38, exact=False)
    parallel = a[a['mode'] == 'LNP'].set_index('dataset').loc[ref.index]
    runs(parallel, 16, False)
    assert all(r.input_id == inputs.loc[r.dataset, 'sha256'] for r in a.itertuples())
    pub = pd.read_csv(ROOT / 'protocols/published_rq1.csv', float_precision='round_trip').set_index('dataset').loc[ref.index]
    x, y, t = ours[M].to_numpy(), ref[M].to_numpy(), pub[['ln_' + m for m in M]].to_numpy()
    z, gate = plan(x, y, t), json.loads((ROOT / 'results/judgement.json').read_text())
    for k, u in z.items():
        same(u, gate[k])
    assert (gate['wins'], gate['joint_wins'], gate['joint_per_metric']) == (46, 45, [14, 15, 16])
    e = read('endpoints').set_index(['dataset', 'metric'])
    assert len(e) == 48 and e.index.is_unique
    for (i, k), (j, m) in itertools.product(enumerate(ref.index), enumerate(M)):
        r = e.loc[(k, m)]
        same([r.candidate, r.replay, r.published, r.fold], [x[i, j], y[i, j], t[i, j], x[i, j] / y[i, j]])
        host, printed = x[i, j] > y[i, j], x[i, j] * 10000 > round(1000 * t[i, j]) * 10 + 5
        assert (r.host_win, r.print_win, r.joint) == (host, printed, host and printed)
    contrasts(read('paired'), effect(x, y, ref.index))
    u, v = sensitivities(x, y, list(ref.index)), read('exclusions')
    assert (u[['endpoint', 'excluded']] == v[['endpoint', 'excluded']]).all().all()
    same(u[['datasets', 'wins', 'new', 'old', 'gmr']], v[['datasets', 'wins', 'new', 'old', 'gmr']])
    f = read('multiplicity')
    assert len(f) == CFG['family'] == 27 and f['rank'].tolist() == list(range(1, 28)) and f.p_sign.is_monotonic_increasing
    same(f.p_holm, holm(f.p_sign))
    for m, p in zip(M, read('paired').p_sign):
        same(f.p_sign[f.reported == 'OSMIC ' + m.upper()], [p])
    print('PASS 48 cells, 92 complete runs, paired statistics and the family of 27 tests')
    return ours, ref


def comparisons(ours, ref):
    b, raw = read('ablation_metrics'), read('ablation_observations')
    for k in [*CFG['arms'], CFG['matched']]:
        arm = k in CFG['arms']
        z = b[b['mode'] == k].set_index('dataset').loc[ours.index]
        medians(raw[raw['mode'] == k], z, 38 if arm else 16, arm)
        assert z.input_id.equals(ours.input_id)
        s = read('ablation_savings').set_index('mode').loc[k]
        assert s['bytes'] == z.archive.sum() and s.difference == s['bytes'] - ours.archive.sum() and s.exact == 16
        h = read('ablation_contrasts')
        contrasts(h[h.removed == k], effect(ours[M], z[M], ours.index))
    for stage, n in [('short', 11), ('timing', 15), ('join', 1), ('external', 6)]:
        a, q = read(stage + '_observations'), read(stage + '_pairs').set_index('id')
        assert q.index.is_unique and a.groupby('id').size().eq(2).all() and len(q) == n
        for name, tag in [('LN', '_reference'), (OURS, '_test')]:
            v = a[a['mode'] == name].set_index('id').loc[q.index]
            runs(v, n, name != 'LN')
            assert v.input.equals(q.input) and v.dataset.equals(q.dataset) and v['first'].equals(q['first'])
            same(v[M], q[[m + tag for m in M]])
        for m in M:
            same(q[m + '_ratio'], q[m + '_test'] / q[m + '_reference'])
    for k in ['zstd3', 'zstd19', 'xz6', 'gzip6', 'lz4', 'Denum4']:
        w = read(k + '_summary').set_index('dataset').loc[ours.index]
        assert w.input_id.equals(ours.input_id) and w.input.equals(ours.input)
        same(w.cr, w.input / w.archive)
        assert w.ds.isna().all() and w.byte_match.isna().all() if k == 'Denum4' else w.byte_match.eq(True).all() and w.restored.equals(ours.input)
    lite = read('lite_center')
    assert len(lite) == 64 and not lite.duplicated(['dataset', 'method']).any()
    assert all(r.chunk == (ours.loc[r.dataset, 'chunks'] - 1) // 2 for r in lite.itertuples())
    f = read('physical_rows').set_index('dataset').loc[ours.index]
    assert (f.rows - f.blank == f.pairs).all() and f.pairs.equals(f.token_rows) and (f.exact_span <= f.exact_line).all()
    assert f.bytes.equals(ours.input) and f.out_bytes.equals(ref.restored)
    for k, modes, n in [('centers', CFG['center'], 16), ('transfer_controls', CFG['extarms'], 6)]:
        b = read(k)
        assert set(b['mode']) == set(modes) and len(b) == n * len(modes) and not b.duplicated(['dataset', 'mode']).any()
        assert b.groupby('dataset').input_id.nunique().eq(1).all()
        runs(b, len(b))
    print('PASS controls, paired runs, generic compressors and restored rows')


def mechanism(ours):
    logs = pd.read_csv(ROOT / 'protocols/XT_inputs.csv').set_index('dataset')
    assert len(logs) == 6 and logs.sha256.nunique() == 5 and logs.duplicate.equals(logs.sha256.duplicated()) and logs.duplicate.sum() == 1
    raw = read('external_observations')
    assert all((r.input, r.lines) == tuple(logs.loc[r.dataset, ['size', 'lines']]) for r in raw.itertuples())
    frames = {}
    for stage, reference in [('primary', ours), ('external', raw[raw['mode'] == OURS].set_index('dataset'))]:
        a = read(stage + '_frames')
        credit_audit.verify(a)
        for name, r in a.groupby('dataset'):
            assert r.frame.tolist() == list(range(reference.loc[name, 'chunks']))
        b, src = a.drop(columns='frame').groupby('dataset').sum(), read(stage + '_by_source').set_index('dataset').sort_index()
        same(b.to_numpy(), src.to_numpy())
        assert src.full.equals(reference.loc[b.index, 'archive']) and src.input.equals(reference.loc[b.index, 'input'])
        same(credit_audit.effects(b, stage).iloc[:, 1:], read(stage + '_effects').iloc[:, 1:])
        frames[stage] = a.set_index(['dataset', 'frame'])
        if stage == 'external':
            assert b.loc['XT03'].equals(b.loc['XT04'])
            same(credit_audit.effects(b.drop('XT04'), stage).iloc[:, 1:], read('external_distinct').iloc[:, 1:])
    mixture_experiment.verify(read('lab_grid'))
    c, d = read('probe_counts'), read('inverse_observations')
    inverse_probes.check(c)
    for o in c.itertuples():
        q = frames['primary'].loc[(o.dataset, o.frame)]
        assert o.frame == (ours.loc[o.dataset, 'chunks'] - 1) // 2 and (o.active, o.wide, o.escapes) == (q.active, q.wide, q.escaped)
        assert o.covered == q.modelled - q.escaped and o.values == q['values']
    g, s = inverse_timing.verify(d)
    same(g.iloc[:, 1:], read('inverse_by_source').iloc[:, 1:])
    same(s, read('inverse_summary'))
    print('PASS labels on 3,803 blocks, 270 generated channels, search counts and 96 timed pairs')


def main():
    if not __debug__:
        sys.exit('run without Python optimization')
    pins = json.loads((ROOT / 'protocols/frozen.json').read_text())
    for name, digest in pins['source'].items():
        if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != digest:
            sys.exit('FAIL the frozen source changed: ' + name)
    print(f"PASS {len(pins['source'])} frozen source files")
    ours, ref = primary()
    comparisons(ours, ref)
    mechanism(ours)
    made = make_tables.blocks(ROOT / 'results', ROOT / 'protocols/published_rq1.csv')
    shipped = {p.stem: p.read_text(encoding='utf-8') for p in (ROOT / 'paper/tables').glob('*.tex')}
    if made != shipped:
        sys.exit('FAIL regenerated table bodies differ: ' + ' '.join(k for k in sorted({*made, *shipped}) if made.get(k) != shipped.get(k)))
    print(f'PASS {len(made)} generated files of paper/tables')


if __name__ == '__main__':
    main()
