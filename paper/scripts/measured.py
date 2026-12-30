"""Compute every named number of the paper from the recorded observations. values(RESULTS_DIR, PUBLISHED_CSV) returns name -> text."""
import json, math, sys
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'code/bench'))
from compare import effect, exact_sign, holm  # noqa: E402  (frozen statistics)

M = ['cr', 'cs', 'ds']
ARMS = ['v2_plain', 'v2_elite', 'v2_hard', 'v2_atom', 'v2_c0_mix', 'd0_v2_mix']
OURS = 'v2_mix'


def fixed(x, digits=2):
    """Decimal rounding with halves away from zero, digit groups separated by commas."""
    d = Decimal(repr(float(x))).quantize(Decimal(1).scaleb(-digits), ROUND_HALF_UP)
    return f'{d:,}'


def whole(n):
    assert int(n) == n
    return f'{int(n):,}'


class Data:
    def __init__(self, results, published):
        self.results = Path(results)
        self.pub = pd.read_csv(published, float_precision='round_trip').set_index('dataset')
        self.recorded_order = list(self.table('reference').dataset)
        runs = self.table('replications')
        self.runs, self.ref_runs = runs, self.table('reference_runs')
        self.ours = self.medians(runs)
        self.order = list(self.ours.sort_values('input').index)
        self.ours = self.ours.loc[self.order]
        self.ln = self.medians(self.ref_runs[self.ref_runs['mode'] == 'LN']).loc[self.order]
        self.lnp = self.medians(self.ref_runs[self.ref_runs['mode'] == 'LNP']).loc[self.order]
        self.pub = self.pub.loc[self.order]
        ablation = self.table('ablation_observations')
        self.arm = {k: self.medians(g).loc[self.order] for k, g in ablation.groupby('mode')}
        self.frames = self.table('primary_frames')
        self.xt_frames = self.table('external_frames')

    def table(self, name):
        return pd.read_csv(self.results / (name + '.csv'), float_precision='round_trip')

    @staticmethod
    def medians(runs):
        d = runs.copy()
        d['cr'], d['cs'], d['ds'] = d.input / d.archive, d.input / 2**20 / d.encode_ext_s, d.restored / 2**20 / d.decode_ext_s
        g = d.groupby('dataset')
        assert g.archive.nunique().eq(1).all()
        out = g[M].median().join(g[['input', 'archive', 'lines', 'chunks', 'restored', 'byte_match', 'token_match']].first())
        return out.join(g.size().rename('repeats'))


def probability(p):
    return fixed(p, 4) if p >= 0.001 else fixed(p, 6).rstrip('0')


def values(results, published):
    d = Data(results, published)
    v, ours, ln, pub = {}, d.ours, d.ln, d.pub
    x, y = ours[M].to_numpy(), ln[M].to_numpy()
    names = d.recorded_order                      # the resampling indices refer to this order
    e = effect(ours.loc[names, M], ln.loc[names, M], names).set_index('endpoint')
    mb = lambda n: fixed(n / 1e6)
    saving = lambda a, b: fixed(100 * (1 - a / b))
    # Inputs and complete archives
    v['InputGB'] = fixed(ours.input.sum() / 1e9)
    v['Records'], v['Blocks'], v['CheckedBlocks'] = whole(ours.lines.sum()), whole(ours.chunks.sum()), whole(d.runs.chunks.sum())
    v['OurMB'], v['LnMB'], v['PlainMB'] = mb(ours.archive.sum()), mb(ln.archive.sum()), mb(d.arm['v2_plain'].archive.sum())
    v['SaveLn'], v['SavePlain'] = saving(ours.archive.sum(), ln.archive.sum()), saving(ours.archive.sum(), d.arm['v2_plain'].archive.sum())
    v['FrontSave'] = saving(d.arm['v2_plain'].archive.sum(), ln.archive.sum())
    v['OurCorpusCR'], v['LnCorpusCR'] = fixed(ours.input.sum() / ours.archive.sum()), fixed(ours.input.sum() / ln.archive.sum())
    for m in M:
        tag = m.upper()
        v['Our' + tag], v['Ln' + tag] = fixed(ours[m].mean()), fixed(ln[m].mean())
        v['Gm' + tag] = fixed(e.loc[m, 'ratio'], 2 if m != 'cr' else 3)
        v['Ci' + tag] = f"[{fixed(e.loc[m, 'low'], 2 if m != 'cr' else 3)}, {fixed(e.loc[m, 'high'], 2 if m != 'cr' else 3)}]"
        v['Wins' + tag] = whole(e.loc[m, 'wins'])
        v['Sign' + tag] = probability(e.loc[m, 'p_sign'])
        v['HolmThree' + tag] = probability(e.loc[m, 'p_holm'])
    printed = pub[['ln_' + m for m in M]].to_numpy()
    win = x > y
    joint = win & (x > np.round(printed + 0.0005, 4))
    v['WinHost'], v['WinJoint'] = whole(win.sum()), whole(joint.sum())
    v['GmAll'] = fixed(np.exp(np.log(x / y).mean()))
    family = d.table('multiplicity')
    adjusted = holm(family.p_sign)
    assert len(family) == 27 and np.allclose(adjusted, family.p_holm, rtol=1e-12)
    for m in M:
        row = family.index[family.reported == 'OSMIC ' + m.upper()]
        assert len(row) == 1 and math.isclose(family.p_sign[row[0]], e.loc[m, 'p_sign'], rel_tol=1e-12)
        v['HolmAll' + m.upper()] = probability(adjusted[row[0]])
    # Largest inputs
    big = ['Windows', 'Thunderbird']
    gain = ln.archive - ours.archive
    v['BigInput'] = fixed(100 * ours.input[big].sum() / ours.input.sum())
    v['ThunderShare'] = fixed(100 * gain['Thunderbird'] / gain.sum(), 1)
    v['SaveNoThunder'] = saving(ours.archive.drop('Thunderbird').sum(), ln.archive.drop('Thunderbird').sum())
    v['SaveNoBig'] = saving(ours.archive.drop(big).sum(), ln.archive.drop(big).sum())
    v['WinsNoBig'] = whole((gain.drop(big) > 0).sum())
    # Two steps from the reference to the full codec
    plain = d.arm['v2_plain'].archive
    v['PlainWins'] = whole((plain < ln.archive).sum())
    for name, tag in [('OpenStack', 'Os'), ('Zookeeper', 'Zk'), ('HDFS', 'Hd'), ('OpenSSH', 'Sh')]:
        v[tag + 'Ln'], v[tag + 'Plain'], v[tag + 'Our'] = whole(ln.archive[name]), whole(plain[name]), whole(ours.archive[name])
        v[tag + 'Gain'] = whole(plain[name] - ours.archive[name])
        v[tag + 'Front'] = whole(abs(plain[name] - ln.archive[name]))
        v[tag + 'Recovered'] = fixed(100 * (plain[name] - ours.archive[name]) / abs(plain[name] - ln.archive[name]), 0)
    v['OsLoss'], v['ZkLoss'] = (fixed(100 * (ours.archive[k] / ln.archive[k] - 1), 1) for k in ['OpenStack', 'Zookeeper'])
    s = d.frames.drop(columns='frame').groupby('dataset').sum().loc[d.order]
    tape = 100 * s.original_tape / s.full
    v['OsTape'] = fixed(tape['OpenStack'], 1)
    rest = tape.drop('OpenStack')
    v['TapeLow'], v['TapeHigh'] = fixed(rest.min(), 1), fixed(rest.max(), 1)
    v['OsCS'], v['OsLnCS'], v['OsPubCS'] = fixed(ours.cs['OpenStack']), fixed(ln.cs['OpenStack']), fixed(pub.ln_cs['OpenStack'])
    v['HostCS'], v['HostDS'] = fixed(100 * ln.cs.mean() / pub.ln_cs.mean(), 0), fixed(100 * ln.ds.mean() / pub.ln_ds.mean(), 0)
    v['ReplayDrift'] = fixed(100 * (ln.cr / pub.ln_cr - 1).abs().max())
    # Published ratios
    cols = dict(Zip='zip_cr', Reducer='reducer_cr', Shrink='shrink_cr', Denum='denum_cr')
    for tag, c in cols.items():
        ok = pub[c].notna()
        v['Beat' + tag] = f"{int((ours.cr[ok] > pub[c][ok]).sum())} of {int(ok.sum())}"
    v['PubZipCS'], v['PubLnpCS'] = fixed(pub.zip_cs.mean()), fixed(pub.lnp_cs.mean())
    v['BeatLnp'] = f'{int((ours.cs > pub.lnp_cs).sum())} of 16'
    v['SingleCR'], v['SingleCS'], v['SingleWindows'] = fixed(pub.ln_single_cr.mean()), fixed(pub.ln_single_cs.mean()), fixed(pub.ln_single_cr['Windows'], 0)
    # Fidelity of the reference
    f = d.table('physical_rows')
    v['Tokens'] = whole(d.ref_runs[(d.ref_runs['mode'] == 'LN') & (d.ref_runs.replicate == 1)].tokens.sum())
    v['FilledRows'], v['ExactRows'], v['ExactSpan'] = whole(f.pairs.sum()), whole(f.exact_line.sum()), whole(f.exact_span.sum())
    v['ExactRowShare'], v['ExactSpanShare'] = fixed(100 * f.exact_line.sum() / f.pairs.sum(), 1), fixed(100 * f.exact_span.sum() / f.pairs.sum(), 1)
    # Resources
    r, q = d.runs, d.ref_runs[d.ref_runs['mode'] == 'LN']
    cpu = lambda t, k: fixed((t[k + '_usr_s'] + t[k + '_sys_s']).sum(), 0)
    v['OurEncCPU'], v['OurDecCPU'], v['LnEncCPU'], v['LnDecCPU'] = cpu(r, 'encode'), cpu(r, 'decode'), cpu(q, 'encode'), cpu(q, 'decode')
    peak = lambda t, k: fixed(t[k + '_rss_kib'].max() / 1024, 0)
    v['OurEncRSS'], v['OurDecRSS'], v['LnEncRSS'], v['LnDecRSS'] = peak(r, 'encode'), peak(r, 'decode'), peak(q, 'encode'), peak(q, 'decode')
    drop = d.table('exclusions')
    for m in M:
        z = drop[(drop.endpoint == m) & (drop.excluded != 'none')].gmr
        assert len(z) == 7
        v['DropLow' + m.upper()], v['DropHigh' + m.upper()] = fixed(z.min()), fixed(z.max())
    # Matched generic backend and Zstandard
    same = d.arm['matched']
    v['SameSave'] = saving(ours.archive.sum(), same.archive.sum())
    v['SameDS'] = whole((ours.ds > same.ds).sum())
    # LogLite on the central blocks
    lite, centre = d.table('lite_center'), d.table('centers')
    v['CentreMB'] = mb(centre[centre['mode'] == OURS].input.sum())
    v['CentreOur'] = whole(centre[centre['mode'] == OURS].archive.sum())
    for tag, k in [('LiteB', 'LogLite-B'), ('Liteb', 'LogLite-b'), ('LiteZ', 'LogLite-BZ'), ('LiteX', 'LogLite-BL')]:
        v[tag] = whole(lite[lite.method == k].archive.sum())
    exact = lambda k: lite[(lite.method == k) & lite.byte_match.eq(True)]
    tokens = lite[lite.token_match.eq(True)].groupby('method').size()
    assert tokens.to_dict() == {'LogLite-B': 16, 'LogLite-BL': 16, 'LogLite-BZ': 16, 'LogLite-b': 15} and lite.archive.notna().all()
    assert lite[lite.status.str.contains('exit')][['dataset', 'method']].values.tolist() == [['Mac', 'LogLite-b']]
    assert set(exact('LogLite-B').dataset) == set(exact('LogLite-BL').dataset) == set(exact('LogLite-BZ').dataset)
    assert set(lite.dataset) - set(exact('LogLite-B').dataset) == {'Apache'}
    v['LiteBExact'], v['LitebExact'] = whole(len(exact('LogLite-B'))), {4: 'four'}[len(exact('LogLite-b'))]
    # Fast general compressors, in aggregate and on single sources
    fast = {k: d.table(k + '_summary').set_index('dataset').archive.loc[d.order] for k in ['gzip6', 'lz4', 'zstd3']}
    factor = [t.sum() / ours.archive.sum() for t in fast.values()]
    v['FastLow'], v['FastHigh'] = fixed(min(factor)), fixed(max(factor))
    least = pd.concat({k: t / ours.archive for k, t in fast.items()})
    assert least.idxmin() == ('zstd3', 'OpenStack')
    v['FastSource'] = fixed(least.min())
    # Whole-file controls
    raw = []
    for k in ARMS:
        a = d.arm[k]
        raw.append(exact_sign(int((ours.archive < a.archive).sum()), int((ours.archive != a.archive).sum())))
    p_arm = dict(zip(ARMS, holm(raw)))
    names = dict(v2_plain='Plain', v2_elite='Single', v2_hard='Hard', v2_atom='Point', v2_c0_mix='Global', d0_v2_mix='Column')
    for k in ARMS:
        delta = d.arm[k].archive - ours.archive
        v[names[k] + 'Gain'] = whole(delta.sum())
        v[names[k] + 'Thunder'] = whole(delta['Thunderbird'])
        v[names[k] + 'P'] = probability(p_arm[k])
    single = d.arm['v2_elite'].archive.drop('Thunderbird').sum()
    v['SingleSaved'] = saving(ours.archive.sum(), d.arm['v2_elite'].archive.sum())
    v['SingleNoThunder'] = saving(ours.archive.drop('Thunderbird').sum(), single)
    behind = (ours.archive - d.arm['v2_elite'].archive).clip(lower=0)
    assert (behind > 0).sum() == 7 and behind.idxmax() == 'HDFS'
    v['SingleBehind'], v['SingleBehindMax'] = whole(behind.sum()), whole(behind.max())
    v['HardLow'] = whole((d.arm['v2_hard'].archive - ours.archive).min())
    v['PointWindows'] = whole(abs(d.arm['v2_atom'].archive - ours.archive)['Windows'])
    v['GlobalOs'] = whole(abs(d.arm['v2_c0_mix'].archive - ours.archive)['OpenStack'])
    v['ColumnSpark'] = whole(abs(d.arm['d0_v2_mix'].archive - ours.archive)['Spark'])
    v['PlainFaster'] = whole(((d.arm['v2_plain'].cs > ours.cs) & (d.arm['v2_plain'].ds > ours.ds)).sum())
    v['PlainCS'], v['PlainDS'], v['SingleCSRate'] = fixed(d.arm['v2_plain'].cs.mean(), 1), fixed(d.arm['v2_plain'].ds.mean(), 1), fixed(d.arm['v2_elite'].cs.mean(), 1)
    # Routing of numeric values
    t = s.sum()
    covered = t.modelled - t.escaped
    v['Values'], v['Modelled'], v['Escaped'], v['Covered'] = whole(t['values']), whole(t.modelled), whole(t.escaped), whole(covered)
    v['Channels'], v['ActiveChannels'], v['WideChannels'] = whole(t.channels), whole(t.active), whole(t.wide)
    v['ModelledShare'], v['EscapedShare'], v['CoveredShare'] = fixed(100 * t.modelled / t['values'], 1), fixed(100 * t.escaped / t.modelled, 1), fixed(100 * covered / t['values'], 1)
    v['NearOnly'], v['NearShare'] = whole(t.near_only), fixed(100 * t.near_only / covered, 1)
    v['ManyCauses'], v['ManyCentres'] = fixed(100 * t.overlap / covered, 1), fixed(100 * t.several / covered, 1)
    many = 100 * s.several / (s.modelled - s.escaped)
    v['ManyLow'], v['ManyHigh'] = fixed(many.min(), 1), fixed(many.max(), 1)
    v['IdleBlocks'] = whole((d.frames.active == 0).sum())
    # Labels at the same state
    v['CauseBytes'], v['CentreBytes'] = whole(t.fine - t.full), whole(t.grouped - t.full)
    v['CauseMB'], v['CentreLabelMB'] = mb(t.fine - t.full), mb(t.grouped - t.full)
    v['CausePct'], v['CentrePct'] = fixed(100 * (t.fine / t.full - 1), 1), fixed(100 * (t.grouped / t.full - 1))
    v['CauseBits'], v['CentreBits'] = fixed(t.fine_bits / covered, 3), fixed(t.group_bits / covered, 3)
    v['PooledShare'] = fixed(100 * (t.fine - t.grouped) / (t.fine - t.full), 1)
    v['CausePerIdeal'], v['CentrePerIdeal'] = fixed(8 * (t.fine - t.full) / t.fine_bits), fixed(8 * (t.grouped - t.full) / t.group_bits)
    grow = 100 * (s.fine / s.full - 1)
    v['CauseLow'], v['CauseLowName'], v['CauseHigh'], v['CauseHighName'] = fixed(grow.min(), 1), grow.idxmin(), fixed(grow.max(), 1), grow.idxmax()
    group = 100 * (s.grouped / s.full - 1)
    v['CentreHigh'], v['CentreHighName'] = fixed(group.max(), 1), group.idxmax()
    b = d.frames
    for tag, c in [('Cause', 'fine'), ('Centre', 'grouped')]:
        v[tag + 'Up'], v[tag + 'Same'], v[tag + 'Down'] = whole((b[c] > b.full).sum()), whole((b[c] == b.full).sum()), whole((b[c] < b.full).sum())
    v['LabelP'] = probability(holm([exact_sign(16, 16)] * 2)[0])
    # Generated channels
    g = d.table('lab_grid')
    assert len(g) == 270
    step = g.groupby('spacing')[['full', 'grouped', 'fine']].sum()
    v['LabZero'], v['LabOne'], v['LabFour'] = whole(step.fine[0] - step.full[0]), whole(step.grouped[1] - step.full[1]), whole(step.grouped[4] - step.full[4])
    v['CoderExcess'] = fixed(100 * (8 * (g.full - g.tail_bytes).sum() / g.ideal.sum() - 1))
    # Search work and time
    c = d.table('probe_counts').set_index('dataset').loc[d.order]
    for tag, k in [('Wide', 'envelope'), ('Mid', 'middle'), ('Pivot', 'bracket')]:
        v['Probe' + tag], v['Mean' + tag] = whole(c[k].sum()), fixed(c[k].sum() / c.covered.sum())
    v['LeftShare'] = fixed(100 * c.bracket.sum() / c.envelope.sum(), 1)
    v['ProbeValues'], v['ProbeCovered'], v['ProbeEscaped'] = whole(c['values'].sum()), whole(c.covered.sum()), whole(c.escapes.sum())
    v['BracketShare'] = fixed(100 * (c.envelope - c.middle).sum() / (c.envelope - c.bracket).sum(), 1)
    v['FirstHit'] = fixed(100 * c.first_hit.sum() / c.covered.sum(), 1)
    o = d.table('inverse_observations')
    pair = o[o.pair > 0].pivot(index=['dataset', 'pair'], columns='engine', values='elapsed_ns')
    ratio, saved = pair['envelope'] / pair['pivot'], (pair['envelope'] - pair['pivot']).groupby('dataset').median()
    median = ratio.groupby('dataset').median()
    draw = np.random.default_rng(268317).integers(0, 16, size=(32768, 16))
    low, high = np.exp(np.quantile(np.log(median.to_numpy())[draw].mean(axis=1), [.025, .975]))
    v['Speedup'], v['SpeedupCI'] = fixed(np.exp(np.log(median).mean())), f'[{fixed(low)}, {fixed(high)}]'
    v['SpeedupWins'], v['SpeedupP'] = whole((median > 1).sum()), probability(exact_sign(int((median > 1).sum()), int((median != 1).sum())))
    v['SpeedupHigh'], v['SpeedupHighName'], v['SpeedupLow'], v['SpeedupLowName'] = fixed(median.max()), median.idxmax(), fixed(median.min(), 3), median.idxmin()
    first = o[o.pair > 0].pivot(index=['dataset', 'pair'], columns='engine', values='position')['pivot'].eq(1)
    by = np.exp(np.log(ratio).groupby(first).mean())
    v['PivotFirst'], v['PivotSecond'] = fixed(by[True], 4), fixed(by[False], 4)
    removed = (c.envelope - c.bracket).loc[saved.index]
    assert o['match'].all()
    v['TimedOutputs'] = whole(len(o))
    v['PairSpread'] = fixed(100 * (ratio / ratio.groupby('dataset').transform('median') - 1).abs().max(), 1)
    cost = (saved / removed).drop('BGL')
    v['ProbeNsLow'], v['ProbeNsHigh'] = fixed(cost.min(), 1), fixed(cost.max(), 1)
    v['HpcFirst'], v['HpcPivot'], v['HpcMid'] = fixed(100 * c.first_hit['HPC'] / c.covered['HPC'], 1), fixed(c.bracket['HPC'] / c.covered['HPC']), fixed(c.middle['HPC'] / c.covered['HPC'])
    v['BglCovered'], v['BglValues'] = whole(c.covered['BGL']), whole(c['values']['BGL'])
    v['OsCovered'], v['OsValues'] = whole(c.covered['OpenStack']), whole(c['values']['OpenStack'])
    rank = lambda z: pd.Series(z).rank().to_numpy()
    assert (rank(removed.to_numpy()) == rank(saved.to_numpy())).all()     # equal orders of the 16 sources
    # Supplementary collection
    ex = d.table('external_observations').pivot(index='dataset', columns='mode', values='archive')
    v['XtOur'], v['XtLn'] = whole(ex[OURS].drop('XT04').sum()), whole(ex['LN'].drop('XT04').sum())
    v['XtSave'], v['XtSaveSix'] = saving(ex[OURS].drop('XT04').sum(), ex['LN'].drop('XT04').sum()), saving(ex[OURS].sum(), ex['LN'].sum())
    xc = d.table('transfer_controls').pivot(index='dataset', columns='mode', values='archive')
    five = xc.drop('XT04')
    v['XtPlainMore'], v['XtWinnerLess'] = whole(five['v2_plain'].sum() - five[OURS].sum()), whole(five[OURS].sum() - five['v2_winner'].sum())
    xs = d.xt_frames[d.xt_frames.dataset != 'XT04'].sum(numeric_only=True)
    v['XtModelled'], v['XtValues'] = whole(xs.modelled), whole(xs['values'])
    v['XtCentre'] = whole(xs.grouped - xs.full)
    # Order-balanced comparisons
    for tag, k in [('Short', 'short_pairs'), ('Inner', 'timing_pairs')]:
        q = d.table(k)
        side = {a: np.exp(np.log(z.cs_ratio).mean()) for a, z in q.groupby('first')}
        v[tag + 'RefFirst'], v[tag + 'OurFirst'] = fixed(side['LN']), fixed(side['trial'])
    v['CentreFullWins'] = whole((centre.pivot(index='dataset', columns='mode', values='archive').eval('v2_full < v2_mix')).sum())
    # Worked example of the overview, recorded by checks/worked_example.cpp
    w = json.loads((d.results / 'worked_example.json').read_text())['job_log']
    parts = np.array([r[3:19] for r in w['support'] if r[0] == w['value']][0]).reshape(2, 8).sum(axis=0)
    v['ExTotal'], v['ExMass'], v['ExStart'], v['ExRank'] = whole(w['total']), whole(w['mass']), whole(w['start']), whole(w['rank'])
    v['ExBits'] = fixed(math.log2(w['total'] / w['mass']))
    v['ExNear'], v['ExNext'], v['ExThird'] = whole(parts[5]), whole(parts[7]), whole(parts[2])
    assert parts[5] + parts[7] + parts[2] == w['mass'] and w['credit'][13] == 27 and w['credit'][15] == 5 and sum(w['credit']) == 32
    v['ExLabel'] = fixed(math.log2(w['mass'] / max(max(r[3:19]) for r in w['support'] if r[0] == w['value'])))
    v['ExWindow'] = fixed(100 * sum(r[2] for r in w['support'] if 22 <= r[0] <= 31) / w['total'], 1)
    return v


# Values that this module computes for comparison and the paper does not print.
UNPRINTED = set('''BeatDenum CauseDown CentreBits CentreHighName ColumnP ColumnThunder CoveredShare Escaped ExStart ExactRows ExactSpan GlobalThunder
HardP HdFront HdGain HdRecovered HolmAllDS HolmThreeCR HolmThreeCS HolmThreeDS LabFour LabOne LabZero LnCS LnDS NearOnly OsGain OsLn
OsLoss OsOur OsPlain PlainFaster PlainP PlainThunder ProbeEscaped ProbeMid ProbePivot ReplayDrift ShFront ShGain
ShRecovered SignDS WideChannels WinsCS WinsDS XtCentre XtSaveSix ZkGain ZkLn ZkLoss ZkOur ZkPlain'''.split())


def latex(results, published):
    return ''.join(f'\\newcommand{{\\n{k}}}{{{t}}}\n' for k, t in values(results, published).items() if k not in UNPRINTED)


if __name__ == '__main__':
    for k, t in values(*sys.argv[1:3]).items():
        print(k, t)
