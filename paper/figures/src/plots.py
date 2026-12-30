"""The three result figures, drawn from the recorded observations."""
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, NullFormatter

from style import BLUE, GREEN, INK, ORANGE, SOFT, legend, mark, panel, plt, save, WIDTH

DOT = dict(marker='o', color=BLUE, mfc=BLUE, mec=INK, mew=.4, ms=4.8)
SQUARE = dict(marker='s', color=ORANGE, mfc=ORANGE, mec=INK, mew=.4, ms=4.4)
TRIANGLE = dict(marker='^', color=GREEN, mfc=GREEN, mec=INK, mew=.4, ms=5.2)
PLAIN = FuncFormatter(lambda v, _: f'{v:g}'.replace('-', '\N{MINUS SIGN}'))
EVEN = dict(color=SOFT, lw=.8, ls=(0, (4, 2)))


def sources(ax, names, angle=42):
    ax.set_xticks(range(len(names)), names, rotation=angle, ha='right', rotation_mode='anchor')
    ax.set_xlim(-.6, len(names) - .4)


def steps(d, out, pdf):
    """Archive size after the front end and after prediction, relative to the reference archive."""
    height = 152
    fig = plt.figure(figsize=(WIDTH / 72, height / 72))
    ax = panel(fig, height, 32, 42, 360, height - 55.5)
    plain, ours = d.arm['v2_plain'].archive / d.ln.archive, d.ours.archive / d.ln.archive
    names = list(ours.sort_values().index)
    x = np.arange(len(names))
    ax.axhline(1, zorder=1, **EVEN)
    for i, k in enumerate(names):
        ax.plot([i - .17, i + .17], [plain[k], ours[k]], color=INK, lw=.7, zorder=2)
    ax.plot(x - .17, plain[names], ls='none', zorder=3, **SQUARE)
    ax.plot(x + .17, ours[names], ls='none', zorder=4, **DOT)
    for k, shift, side in [('HDFS', (1, -11), 'center'), ('OpenSSH', (1, -11), 'center'), ('Zookeeper', (4.5, -3), 'left'), ('OpenStack', (-3, -11), 'center')]:
        ax.annotate(f'{ours[k]:.3f}', (names.index(k) + .17, ours[k]), xytext=shift, textcoords='offset points', ha=side)
    sources(ax, names)
    ax.set_ylabel('size relative to LogNexus')
    ax.set_ylim(.6, 1.52)
    assert (plain > ours).all() and set(ours[ours > 1].index) == {'OpenStack', 'Zookeeper'}
    ax.set_yticks([.6, .8, 1, 1.2, 1.4], ['0.6', '0.8', '1', '1.2', '1.4'])
    legend(ax, [Line2D([], [], ls='none', **SQUARE), Line2D([], [], ls='none', **DOT), Line2D([], [], **EVEN)], ['packing only', 'OSMIC', 'same size as LogNexus'], 3)
    save(fig, out, 'steps', pdf)


def labels(d, out, pdf):
    """Archive growth when each covered value also names a centre or a cause."""
    height = 167
    fig = plt.figure(figsize=(WIDTH / 72, height / 72))
    ax = panel(fig, height, 36, 60, 233, height - 74)
    s = d.frames.drop(columns='frame').groupby('dataset').sum()
    cause, centre = 100 * (s.fine / s.full - 1), 100 * (s.grouped / s.full - 1)
    names = list(cause.sort_values(ascending=False).index)
    x = np.arange(len(names))
    ax.vlines(x, centre[names], cause[names], color='#c3c8ce', lw=.8, zorder=1)
    ax.plot(x, cause[names], ls='none', zorder=3, **SQUARE)
    ax.plot(x, centre[names], ls='none', zorder=3, **DOT)
    # The two endpoints remain legible on a logarithmic axis.
    bottom = centre.idxmin()
    ax.annotate(f'{centre[bottom]:.3f}', (names.index(bottom), centre[bottom]),
                xytext=(-5, -1.8), textcoords='offset points', ha='right', color=BLUE)
    ax.set_yscale('log')
    ax.set_ylim(.004, 60)
    ax.set_yticks([.01, .1, 1, 10])
    ax.yaxis.set_major_formatter(PLAIN)
    ax.yaxis.set_minor_formatter(NullFormatter())
    ax.tick_params(axis='y', which='minor', length=0)
    ax.set_ylabel('archive growth (%)')
    sources(ax, names, angle=54)
    bx = panel(fig, height, 302, 60, 90, height - 74)
    g = d.table('lab_grid').groupby('spacing')[['full', 'grouped', 'fine', 'length']].sum()
    y = np.arange(len(g))
    for shift, column, look in [(-.17, 'fine', SQUARE), (.17, 'grouped', DOT)]:
        extra = 8 * (g[column] - g.full) / g.length
        bx.vlines(y + shift, 0, extra, color=look['color'], lw=1.2, zorder=2)
        bx.plot(y + shift, extra, ls='none', zorder=3, clip_on=False, **look)
        if column == 'fine':
            bx.annotate(f'{extra.iloc[0]:.2f}', (y[0] + shift, extra.iloc[0]),
                        xytext=(5, -2), textcoords='offset points', ha='left')
    bx.set_xticks(y, [str(v) for v in g.index])
    bx.tick_params(axis='x', pad=4)
    bx.set_xlabel('spacing of the centres')
    bx.set_ylabel('extra bits per value')
    bx.set_ylim(0, 2.4)
    bx.set_yticks([0, 1, 2])
    bx.set_xlim(-.5, len(g) - .5)
    fig.legend([Line2D([], [], ls='none', **SQUARE), Line2D([], [], ls='none', **DOT)], ['naming a cause', 'naming a centre'], loc='upper center', bbox_to_anchor=(.5, 1.0), ncol=2,
               borderaxespad=.1, borderpad=.18, handletextpad=.35, columnspacing=1.8, handlelength=1.2)
    mark(fig, 152, 2.2, '(a) 16 sources', height)
    mark(fig, 347, 2.2, '(b) generated channels', height)
    save(fig, out, 'labels', pdf)


def search(d, out, pdf):
    """Interval evaluations per value and paired decoding times. Both panels share the source names."""
    height, bottom = 223, 37
    row = (height - bottom - 14) / 16
    tall = 16 * row
    fig = plt.figure(figsize=(WIDTH / 72, height / 72))
    c = d.table('probe_counts').set_index('dataset')
    removed = c['envelope'] - c['bracket']
    names = list(removed.sort_values().index)
    y = np.arange(16)
    ax = panel(fig, height, 58, bottom, 158, tall)
    costs = c.loc[names, ['bracket', 'middle', 'envelope']].div(c.loc[names, 'covered'], axis=0)
    # The two pivot searches are offset in opposite directions so coincident
    # observations cannot cover each other (notably Zookeeper and Apache).
    ax.hlines(y, costs.min(axis=1), costs.max(axis=1), colors='#adb9c4', lw=.55, zorder=1)
    for shift, k, look in [(0, 'envelope', SQUARE), (.25, 'middle', TRIANGLE), (-.25, 'bracket', DOT)]:
        ax.plot((c[k] / c['covered'])[names], y + shift, ls='none', zorder=3, **look)
    ax.set_xscale('log')
    ax.set_xlim(.9, 60)
    ax.set_xticks([1, 2, 5, 10, 20, 50])
    ax.xaxis.set_major_formatter(PLAIN)
    ax.xaxis.set_minor_formatter(NullFormatter())
    ax.tick_params(axis='x', which='minor', length=0)
    ax.set_yticks(y, names)
    ax.set_ylim(-.5, 15.5)
    ax.set_xlabel('evaluations per covered value')
    o = d.table('inverse_observations')
    pair = o[o.pair > 0].pivot(index=['dataset', 'pair'], columns='engine', values='elapsed_ns')
    samples = (pair['envelope'] / pair['pivot']).groupby('dataset')
    assert (samples.size() == 6).all() and not pair.isna().any().any()
    ratio, lo, hi = [stat.loc[names] for stat in (samples.median(), samples.min(), samples.max())]
    bx = panel(fig, height, 234, bottom, 156, tall)
    bx.axvline(1, zorder=1, **EVEN)
    # The short whiskers delimit the actual paired measurements.
    bx.hlines(y, 1, ratio, color='#a8b9c1', lw=.85, zorder=1)
    bx.hlines(y, lo, hi, color=INK, lw=1.1, zorder=2)
    for x in (lo, hi):
        bx.vlines(x, y - .215, y + .215, color=INK, lw=.65, zorder=2)
    bx.plot(ratio, y, marker='o', ms=3.35, mfc=BLUE, mec='white', mew=.4, ls='none', zorder=3)
    bx.set_xlim(.94, 1.96)
    bx.set_xticks([1, 1.2, 1.4, 1.6, 1.8], ['1', '1.2', '1.4', '1.6', '1.8'])
    bx.set_yticks([])
    bx.set_ylim(-.5, 15.5)
    bx.set_xlabel('envelope time / pivot time')
    for i, k in enumerate(names):
        bx.annotate(f'{ratio[k]:.3f}', (hi[k], i), xytext=(4.1, 0), textcoords='offset points',
                    ha='left', va='center', color=INK)
    handles = [Line2D([], [], ls='none', **SQUARE), Line2D([], [], ls='none', **TRIANGLE), Line2D([], [], ls='none', **DOT)]
    fig.legend(handles, ['envelope, midpoint first', 'support, midpoint first', 'support, centre first'], loc='upper center', bbox_to_anchor=(.5, 1.0), ncol=3, borderaxespad=.1, borderpad=.18,
               handletextpad=.3, columnspacing=1.2, handlelength=1.1)
    mark(fig, 137, 2.2, '(a) search work', height)
    mark(fig, 312, 2.2, '(b) decoding time', height)
    save(fig, out, 'search', pdf)
