"""Regenerate the table bodies and named numbers of the paper from the recorded observations.

make_tables.py RESULTS_DIR PUBLISHED_CSV --out DIR             write DIR/<name>.tex and DIR/numbers.tex
make_tables.py RESULTS_DIR PUBLISHED_CSV MAIN_TEX --check      compare them with the generated blocks of an external main.tex

A generated block lies between the lines '%% BEGIN GENERATED name' and '%% END GENERATED name'.
"""
import argparse, re, sys
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from measured import ARMS, M, OURS, Data, exact_sign, fixed, holm, latex, whole  # noqa: E402


def body(rows):
    return ''.join((r if isinstance(r, str) else ' & '.join(map(str, r)) + r' \\') + '\n' for r in rows)


def ratios(d):
    """Compression ratio of every source. Bold marks the largest ratio in a row at full precision."""
    cols = ['zip_cr', 'reducer_cr', 'shrink_cr', 'denum_cr', 'ln_cr']
    rows, table = [], {k: [d.pub.loc[k, c] for c in cols] + [d.ln.cr[k], d.ours.cr[k]] for k in d.order}
    for k, row in table.items():
        best = np.nanmax(row)
        cells = ['n/a' if np.isnan(z) else r'\textbf{' + fixed(z) + '}' if z == best else fixed(z) for z in row]
        rows.append([k, fixed(d.ours.input[k] / 1e6, 1), *cells])
    a = np.array(list(table.values()))
    means = np.nanmean(a, axis=0)
    cells = [fixed(m) for m in means]
    cells[0] += r'\rlap{$^{a}$}'
    cells[-1] = r'\textbf{' + cells[-1] + '}'
    assert means.argmax() == 6
    return body([*rows, r'\midrule', ['Mean', '', *cells]])


def rates(d):
    """Encoding and decoding rates of every source."""
    rows = []
    for k in d.order:
        p = d.pub.loc[k]
        enc = [fixed(p[c], 1) for c in ['reducer_cs', 'shrink_cs', 'denum_cs', 'ln_cs']]
        ours = fixed(d.ours.cs[k], 1)
        if not d.ours.cs[k] > p.ln_cs + 0.0005:
            enc[3] = r'\textbf{' + enc[3] + '}'
        else:
            ours = r'\textbf{' + ours + '}'
        assert d.ours.cs[k] > max(p.reducer_cs, p.shrink_cs, p.denum_cs, d.ln.cs[k])
        dec = []
        for c in ['reducer', 'shrink', 'denum', 'ln']:
            z, f = p[c + '_ds'], p[c + '_fidelity']
            assert np.isnan(z) == (f == 'N/R') and f in ('PASS', 'FAIL', 'N/R')
            dec.append('N/R' if np.isnan(z) else fixed(z, 1) + (r'\rlap{$^{\dagger}$}' if f == 'FAIL' else ''))
        assert d.ours.ds[k] > np.nanmax([p.reducer_ds, p.shrink_ds, p.denum_ds, p.ln_ds, d.ln.ds[k]])
        rows.append([k, *enc, fixed(d.ln.cs[k], 1), ours, *dec, fixed(d.ln.ds[k], 1), r'\textbf{' + fixed(d.ours.ds[k], 1) + '}'])
    p = d.pub
    mean = [fixed(p[c].mean(), 1) for c in ['reducer_cs', 'shrink_cs', 'denum_cs', 'ln_cs']] + [fixed(d.ln.cs.mean(), 1), r'\textbf{' + fixed(d.ours.cs.mean(), 1) + '}']
    mean += [fixed(p.reducer_ds.mean(), 1), fixed(p.shrink_ds.mean(), 1) + r'\rlap{$^{b}$}', fixed(p.denum_ds.mean(), 1), fixed(p.ln_ds.mean(), 1), fixed(d.ln.ds.mean(), 1), r'\textbf{' + fixed(d.ours.ds.mean(), 1) + '}']
    return body([*rows, r'\midrule', ['Mean', *mean]])


def systems(d):
    """Measurements on complete inputs on one host."""
    denum = d.table('Denum4_summary').set_index('dataset').loc[d.order]
    items = [(r'LogNexus~\cite{artifact}', d.ln, '3/1'), (r'LogNexus-P, 16 cores', d.lnp, '1'), (r'Denum~\cite{denum}', denum, '1')]
    items += [(label, d.table(k + '_summary').set_index('dataset').loc[d.order], '3/1')
              for label, k in [(r'gzip 6~\cite{gzip}', 'gzip6'), ('LZ4', 'lz4'), (r'Zstandard 3~\cite{zstd}', 'zstd3'), ('Zstandard 19', 'zstd19'), ('XZ 6', 'xz6')]]
    items += [('XZ filter of \\name{}', d.arm['matched'], '1'), (r'\name{}', d.ours, '3/1')]
    rows = []
    for label, t, runs in items:
        encode_only = t is denum
        if 'repeats' in t:
            assert runs == '/'.join(str(n) for n in sorted(set(t.repeats), reverse=True)), label
        assert encode_only == bool(t.ds.isna().any())
        exact = 'n.m.' if encode_only else f'{int((t.byte_match == True).sum())}/16'  # noqa: E712
        wins = [str(int((d.ours[m] > t[m]).sum())) if not (encode_only and m == 'ds') else 'n.m.' for m in M]
        ours = t is d.ours
        cells = [label, runs, fixed(t.archive.sum() / 1e6), exact, fixed(t.cr.mean()), fixed(t.cs.mean(), 1), 'n.m.' if encode_only else fixed(t.ds.mean(), 1), *([''] * 3 if ours else wins)]
        if label.startswith('gzip') or ours:
            rows.append(r'\midrule')
        rows.append(cells)
    return body(rows)


def checks(d):
    """Ratios to LogNexus. Wins count pairs. The geometric mean runs over the named units, with the median ratio of a unit that has several pairs."""
    main = d.ours[M] / d.ln[M]
    rows = [['Complete inputs, medians of runs', 16, '16 sources', *sum(([int((main[m] > 1).sum()), fixed(np.exp(np.log(main[m]).mean()))] for m in M), [])]]
    for label, name, drop, unit in [('Short inputs, shuffled order', 'short', None, 'source'), ('Interior windows, shuffled order', 'timing', None, 'source'), ('Hadoop without added newlines', 'join', None, 'source'),
                                    ('Cray XT, recorded prefixes', 'external', None, 'prefix'), ('Cray XT, distinct prefixes', 'external', 'XT04', 'prefix')]:
        q = d.table(name + '_pairs')
        q = q[q.dataset != drop]
        n = q.dataset.nunique()
        row = [label, len(q), f"{n} {unit}{('' if n == 1 else 's') if unit == 'source' else 'es'}"]
        for m in M:
            z = q[m + '_ratio'].groupby(q.dataset).median()
            row += [int((q[m + '_ratio'] > 1).sum()), fixed(np.exp(np.log(z).mean()))]
        rows.append(row)
    return body(rows)


def controls(d):
    """Complete archives of six variants. Holm covers their six sign tests on compression ratio."""
    labels = ['Ordinary packing only', 'One centre per channel', 'All credit to largest cause', 'No profiles', 'No context counts', 'Key in column order']
    counts = []
    for k in ARMS:
        a = d.arm[k].archive
        counts.append((int((d.ours.archive < a).sum()), int((d.ours.archive == a).sum()), int((d.ours.archive > a).sum())))
    p = holm([exact_sign(w, w + l) for w, _, l in counts])
    rows = []
    for k, label, (w, t, l), q in zip(ARMS, labels, counts, p):
        a = d.arm[k]
        rows.append([label, fixed(a.archive.sum() / 1e6), fixed(100 * (1 - d.ours.archive.sum() / a.archive.sum())), f'{w}/{t}/{l}',
                     fixed(np.exp(np.log(a.archive / d.ours.archive).mean()), 3), r'$<$0.001' if q < .001 else fixed(q, 3), fixed(a.cs.mean(), 1), fixed(a.ds.mean(), 1)])
    return body([*rows, r'\midrule', [r'\name{}', fixed(d.ours.archive.sum() / 1e6), '', '', '', '', fixed(d.ours.cs.mean(), 1), fixed(d.ours.ds.mean(), 1)]])


def local(d):
    """Further variants on the 16 central blocks and the five distinct Cray XT prefixes."""
    items = [('Fixed mixture weights', 'v2_uniform'), ('Equal credit to contributing causes', 'v2_equal'), ('Flat profiles', 'f0_v2_mix'), ('No spike-only alternative', 'a0_v2_mix'), ('No left field', 'v2_s2_mix'),
             ('Tail reference among centres only', 't0_v2_mix'), ('Pilot of 768 values', 'v2_fast'), ('Pilot of 4,096 values', 'v2_full'), ('One centre by residual length', 'v2_winner')]
    rows = []
    a = d.table('centers').pivot(index='dataset', columns='mode', values='archive')
    b = d.table('transfer_controls').pivot(index='dataset', columns='mode', values='archive').drop('XT04')
    for label, k in items:
        row = [label]
        for t, digits in ((a, 2), (b, 3)):
            diff = t[k] - t[OURS]
            share = fixed(100 * (1 - t[OURS].sum() / t[k].sum()), digits)
            assert float(share) != 0
            row += [f'{int(diff.sum()):+,}'.replace('-', r'$-$').replace('+', r'$+$'), share.replace('-', r'$-$'),
                    f'{int((diff > 0).sum())}/{int((diff == 0).sum())}/{int((diff < 0).sum())}']
        rows.append(row)
    return body(rows)


def labels(d):
    """Cost of naming a centre or a cause at unchanged model states."""
    rows = []
    for title, t in [('Loghub', d.frames), ('Cray XT', d.xt_frames[d.xt_frames.dataset != 'XT04'])]:
        s = t.drop(columns='frame').groupby('dataset').sum()
        z = s.sum()
        for name, col, bits, hit, tape in [('Centre', 'grouped', 'group_bits', 'several', 'group_tape'), ('Cause', 'fine', 'fine_bits', 'overlap', 'fine_tape')]:
            w = f'{int((s[col] > s.full).sum())}/{int((s[col] == s.full).sum())}/{int((s[col] < s.full).sum())}'
            rows.append([title, name, whole(z[hit]), whole(round(z[bits] / 8)), whole(z[tape] - z.original_tape), whole(z[col] - z.full), fixed(100 * (z[col] / z.full - 1), 3), w])
    return body(rows)


TABLES = dict(ratios=ratios, rates=rates, systems=systems, checks=checks, controls=controls, local=local, labels=labels)


def blocks(results, published):
    d = Data(results, published)
    return {**{k: f(d) for k, f in TABLES.items()}, 'numbers': latex(results, published)}


def compare(expected, main_tex):
    text, errors = Path(main_tex).read_text(encoding='utf-8'), []
    found = dict(re.findall(r'^%% BEGIN GENERATED (\w+)\n(.*?)^%% END GENERATED \1$', text, re.S | re.M))
    for name in sorted(set(expected) | set(found)):
        if name not in found:
            errors.append(f'{name}: no such block in {main_tex}')
        elif name not in expected:
            errors.append(f'{name}: unknown block')
        elif found[name] != expected[name]:
            a, b = found[name].splitlines(), expected[name].splitlines()
            errors += [f'{name}: {u!r} is not {w!r}' for u, w in zip(a, b) if u != w][:4] or [f'{name}: {len(a)} lines, expected {len(b)}']
    for name in sorted(set(re.findall(r'\\n[A-Z][A-Za-z]*', re.sub(r'^%% BEGIN GENERATED.*?^%% END GENERATED \w+$', '', text, flags=re.S | re.M)))):
        if f'\\newcommand{{{name}}}' not in expected['numbers']:
            errors.append(f'{name}: undefined number')
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('results', type=Path)
    parser.add_argument('published', type=Path)
    parser.add_argument('main_tex', type=Path, nargs='?')
    parser.add_argument('--check', action='store_true')
    parser.add_argument('--out', type=Path)
    a = parser.parse_args()
    if a.check != (a.main_tex is not None) or a.check == (a.out is not None):
        parser.error('give either MAIN_TEX with --check or --out DIR')
    made = blocks(a.results, a.published)
    if a.check:
        errors = compare(made, a.main_tex)
        if errors:
            sys.exit('\n'.join(['FAIL ' + str(a.main_tex), *errors]))
        print(f'PASS {len(made) - 1} tables and {made["numbers"].count("newcommand")} named numbers of {a.main_tex} match the observations')
        return
    a.out.mkdir(parents=True, exist_ok=True)
    for name, text in made.items():
        with (a.out / (name + '.tex')).open('x', encoding='utf-8') as f:
            f.write(text)
    print(f'wrote {len(made)} files to {a.out}')


if __name__ == '__main__':
    if not __debug__:
        sys.exit('run without Python optimization')
    main()
