"""The two explanatory diagrams. Every number comes from results/worked_example.json, the output of checks/worked_example.cpp."""
import math

from matplotlib.patches import Rectangle

from style import BLUE, GREEN, INK, ORANGE, SIZE, arrow, canvas, save

FIELD = '#f6d3b8'


def box(ax, x, y, w, h, face='white', edge=INK, lw=.6, z=2, **more):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=face, edgecolor=edge, lw=lw, zorder=z, **more))


def writer(ax):
    return lambda x, y, s, **k: ax.text(x, y, s, va='baseline', fontsize=SIZE, zorder=8, **k)


# The two rows read in opposite directions. The centre band is the
# transport boundary. It shows the logical contents, not byte offsets.
HEIGHT = 255


def overview(data, out, pdf):
    """One reversible path through the production example, including its fallback."""
    ex = data['job_log']
    records = data['records']
    i, x, r, total = ex['index'], ex['value'], ex['rank'], ex['total']
    assert (data['layouts'], data['choice'], data['channels']) == (1, [0, 4, 0], 3)
    assert len(records) == data['rows'] and data['raw_bytes'] == sum(len(t.encode()) + 1 for t in records)
    cells = [q.split() for q in records]
    assert i == 94 and cells[i] == ['job', str(ex['side']), 'step', str(x), 'took', '79', 'ms']
    named = [j for j in range(i) if cells[j][1] == cells[i][1]]
    shown = [*named[-2:], i - 2, i - 1, i]
    assert shown == [77, 82, 92, 93, 94]
    record = {a[0]: a for a in ex['support']}
    mass = record[x][2]
    a = record[x][1]
    b = a + mass
    assert mass == ex['mass'] and a == ex['start'] and a <= r < b
    assert sum(q[2] for q in ex['support']) + ex['escape'] == total
    causes = {j: record[x][3 + j] + record[x][11 + j] for j in range(8)}
    active = sorted((j for j in causes if causes[j]), key=lambda j: -causes[j])
    assert active == [5, 7, 2] and mass == sum(causes.values())
    # These are the eight decoding blocks. Their ordering is independent
    # of how much each individual forecast contributes to the target.
    blocks, cursor = [], 0
    for j in sorted(range(8), key=lambda j: (ex['centre'][j], j)):
        width = (ex['weight'][j] + ex['weight'][8 + j]) * ex['scale']
        blocks.append((cursor, width, j))
        cursor += width
    pivot = next(j for start, span, j in blocks if start <= r < start + span)
    assert pivot == ex['pivot'] and cursor + ex['escape'] == total
    low = ex['left'][pivot]
    high = low + ex['width']
    assert low <= x < high and ex['width'] == 8 and len(ex['probe']) == 4
    fig, ax = canvas(HEIGHT)
    dark, teal, rust = '#213d53', '#196463', '#a74814'
    sheet, shade, pale, sand = '#f2f6f8', '#d3e5f5', '#cbe9e3', '#f9dfc7'
    left, cut, joint, right = 2.2, 173.1, 189.1, 393.8
    top, top_base, bot, floor = HEIGHT - 2.2, HEIGHT - 105.000, 101.100, 2.2

    def txt(u, v, text, ha='center', color=INK, **opts):
        ax.text(u, v, str(text), color=color, ha=ha, va='center', fontsize=SIZE, zorder=9, **opts)

    def slab(l, h, base, upper, face, outline='none', z=1):
        box(ax, l, base, h - l, upper - base, face=face, edge=outline, lw=.55, z=z)

    def rule(l, h, y):
        ax.plot([l, h], [y, y], color='#9cafba', lw=.5, zorder=3)

    def phase(l, h, hi, lo, label, col):
        slab(l, h, lo, hi, sheet, '#8ca3b0')
        slab(l, h, hi - 14, hi, col)
        txt((l + h) / 2, hi - 7.1, label, color='white')

    def flow(x1, y1, x2, y2):
        arrow(ax, [(x1, y1), (x2, y2)], dark, width=1.45, head=5.5)

    phase(left, cut, top, top_base, '(a) Parse and route each channel', dark)
    phase(joint, right, top, top_base, f'(b) Pool the forecast mass at {x}', dark)
    phase(joint, right, bot, floor, '(c) Find the pivot support', teal)
    phase(left, cut, bot, floor, '(d) Recover the record', teal)

    # (a) The rows are an excerpt. Each field selection applies to an
    # entire column of the block, including the rows omitted here.
    cols = [19.2, 57, 99.5, 146.5]
    for x0, name in zip(cols, ('row', 'job', 'step', 'ms')):
        txt(x0, top - 21, name)
    rule(6, cut - 4, top - 27.3)
    for n, num in enumerate(shown):
        y = top - 33.4 - 11.0 * n
        if cells[num][1] == cells[i][1]:
            slab(40.7, 73.3, y - 5.1, y + 5.1, pale)
        if num == i:
            slab(86.1, 112.9, y - 5.1, y + 5.1, sand, rust)
        for x0, value in zip(cols, (num, cells[num][1], cells[num][3], cells[num][5])):
            txt(x0, y, value)
    rule(6, cut - 4, top - 83.5)
    for x0, mode in zip(cols, ('mode', 'pack', 'predict', 'pack')):
        txt(x0, top - 93.400, mode, color=rust if mode == 'predict' else dark)

    # (b) Highlight the centres of contributing profiles. The encoder
    # submits an interval to the range coder, not a stored integer rank.
    mid = (joint + right) / 2
    txt(joint + 5, top - 23.7, 'centres', 'left')
    stop = joint + 37
    for j, centre in enumerate(ex['centre']):
        width = 29.2 if centre >= 1000 else 19.1
        slab(stop, stop + width - .9, top - 29.2, top - 17.8, sand if j in active else 'white',
             rust if j in active else '#a8b8c0', 3)
        txt(stop + (width - .9) / 2, top - 23.7, centre)
        stop += width
    txt(mid, top - 39, f'M({x}) = ' + ' + '.join(f'{causes[j]:,}' for j in sorted(active)))
    txt(mid, top - 51, f'{mass:,} of {total:,} ranks  ({100 * mass / total:.1f}%)', color=rust)
    rule(joint + 5, right - 5, top - 58.4)
    txt(joint + 5, top - 69.8, 'covered', 'left')
    txt(right - 5, top - 69.8, f'code interval [{a:,}, {b:,})', 'right')
    txt(joint + 5, top - 87.900, 'uncovered', 'left')
    txt(right - 5, top - 87.900, 'code escape and pack residual', 'right')

    # The fixed outer header is distinct from the XZ-compressed body.
    hi, lo = top_base - 10.500, bot + 10.500
    slab(left, 55, lo, hi, dark)
    txt(28.6, (lo + hi) / 2 + 5.4, '29-byte', color='white')
    txt(28.6, (lo + hi) / 2 - 5.4, 'header', color='white')
    # The XZ member is prefixed by a base-128 length of its decoded body.
    length = data['body_bytes']
    length_bytes = max(1, (length.bit_length() + 6) // 7)
    slab(57, 115, lo, hi, '#e2ebf1', dark)
    txt(86, (lo + hi) / 2 + 5.4, 'size field')
    txt(86, (lo + hi) / 2 - 5.4, f'{length_bytes} bytes')
    slab(117, right, lo, hi, '#dce5eb', dark)
    txt(255.4, hi - 6.5, f'XZ stream   ({length} bytes before compression)', color=dark)
    rule(117.5, right - .5, hi - 13)
    for (l, h), name in zip([(117, 201), (201, 264), (264, 342), (342, right)],
                            ('layouts and modes', 'packed fields', 'arithmetic code', 'residuals')):
        if l > 117:
            ax.plot([l, l], [lo, hi - 13], lw=.55, color='#8a9ca7')
        txt((l + h) / 2, (hi + lo - 13) / 2, name)

    # (c) Use the same linear scale for the value intervals and the
    # ordered blocks. The exact rank is inside both highlighted regions.
    txt(mid, bot - 22.3, f'Expand XZ and decode rank {r:,}')
    start, end, h = joint + 40.5, right - 4.5, 13.7
    scale = (end - start) / total
    upper, lower = bot - 43.4, bot - 65.0
    for y, label in [(upper, 'values'), (lower, 'centres')]:
        txt(start - 4, y + h / 2, label, 'right')
        slab(start, end, y, y + h, 'white', dark)
        slab(end - scale * ex['escape'], end, y, y + h, dark, dark, 3)
    for value, begin, count, *_ in ex['support']:
        x0 = start + begin * scale
        slab(x0, x0 + count * scale, upper, upper + h, sand if value == x else 'white',
             dark if count * scale >= .5 else 'none', 3)
        if count * scale > 18:
            txt(x0 + count * scale / 2, upper + h / 2, value)
    for begin, count, j in blocks:
        x0 = start + begin * scale
        slab(x0, x0 + count * scale, lower, lower + h, pale if j == pivot else 'white',
             dark if count * scale >= .5 else 'none', 3)
        if count * scale > 18:
            txt(x0 + count * scale / 2, lower + h / 2, ex['centre'][j])
    for y in (upper, lower):
        slab(start, end, y, y + h, 'none', dark, z=4)
    pos = start + r * scale
    ax.plot([pos, pos], [lower - 2, upper + h + 2], color=INK, lw=1, ls=(0, (2.1, 1.1)), zorder=5)
    txt(mid, bot - 77, f'Pivot {ex["centre"][pivot]}     support {low} to {high - 1}', color=teal)
    txt(mid, bot - 90.400, 'Escape uses reference + residual')

    # (d) The membership test uses the summed distribution, even
    # though the bracket comes from a single forecast.
    x0, unit = 8, 14
    origin = low
    for k, (test, u, v) in enumerate(zip(ex['probe'], ex['probe_start'], ex['probe_end'])):
        assert low <= test < high
        y = bot - 22.1 - 12 * k
        for value in range(low, high):
            l = x0 + unit * (value - origin)
            colour = (sand if test == x else pale) if value == test else 'white'
            slab(l, l + unit, y - 5.6, y + 5.6, colour, dark if value == test else '#aab7c2', 3)
            txt(l + unit / 2, y, value)
        if r >= v:
            low, direction = test + 1, 'too low'
        elif r < u:
            high, direction = test, 'too high'
        else:
            assert test == x and k == 3
            direction = 'found'
        txt(144, y, direction, color=teal if test == x else dark)
    txt((left + cut) / 2, bot - 72.400, 'Update the model and restore fields')
    slab(left + 4, cut - 4, floor + 3, floor + 16, 'white', teal)
    txt((left + cut) / 2, floor + 9.7, records[i])
    flow(cut + 1, top - 49, joint - 1, top - 49)
    flow(joint - 1, bot - 44, cut + 1, bot - 44)
    for x0 in (146.5, 303):
        flow(x0, top_base, x0, hi)
    flow(303, lo, 303, bot)
    save(fig, out, 'overview', pdf)


def arithmetic(data, out, pdf):
    e = data['three_centres']
    height = 146
    fig, ax = canvas(height, 2)
    put = writer(ax)
    support = {r[0]: r for r in e['support']}
    names = 'ABC'
    solid, light = [BLUE, ORANGE, GREEN], ['#a9c3e4', '#f0bd98', '#d3e8e1']
    v = e['value']
    # (a) One row for each spike and each profile.
    x0, cell, high, top = 62, 11.6, 13.275, height - 12.3
    values = range(2, 10)
    put(x0 - 5, top, 'value', ha='right')
    for n, value in enumerate(values):
        put(x0 + (n + .5) * cell, top, str(value), ha='center')
    for j in range(3):
        for kind in range(2):
            y = top - (2 * j + kind + 1) * high - 2
            put(x0 - 5, y, f"{names[j]} {'profile' if kind else 'spike'}", ha='right')
            for n, value in enumerate(values):
                m = support[value][(11 if kind else 3) + j] if value in support else 0
                if m:
                    box(ax, x0 + n * cell + .6, y - 2.6, cell - 1.2, high - 1.2, face=(light if kind else solid)[j], lw=.4)
                    put(x0 + (n + .5) * cell, y, str(m), ha='center', color='white' if j == 0 and not kind else INK)
    line = top - 6 * high - 6.6
    ax.plot([6, x0 + 8 * cell], [line, line], color=INK, lw=.6)
    for k, label in enumerate(['mass', 'start']):
        y = line - 9.4 - k * high
        put(x0 - 5, y, label, ha='right')
        for n, value in enumerate(values):
            r = support.get(value)
            put(x0 + (n + .5) * cell, y, str((r[2] if r else 0) if k == 0 else (r[1] if r else support[7][1])), ha='center')
    box(ax, x0 + (v - 2) * cell, line - 9.4 - high - 3, cell, top - line + 9.4 + high + 12.4, face='none', lw=.9, z=7)
    # (b) All partitions on the common rank axis.
    left, unit, h = 238, 5.74, 12.2
    at = lambda rank: left + rank * unit
    r = support[v]
    fine = [(r[(11 if kind else 3) + j], j, kind) for j in range(3) for kind in range(2) if r[(11 if kind else 3) + j]]
    grouped = [(sum(m for m, q, _ in fine if q == j), j) for j in range(3) if any(q == j for _, q, _ in fine)]
    y = [top - 4.5, top - 28.950, top - 50.700, top - 92.500]
    bits = lambda m: f"{math.log2(e['total'] / m):.2f} bits"
    put(left - 5, y[0] + 3, 'value ranks', ha='right')
    for value, begin, m in (q[:3] for q in e['support']):
        hit = value == v
        box(ax, at(begin), y[0], m * unit, h, face=FIELD if hit else 'white', lw=.9 if hit else .5, z=3 if hit else 2)
        put(at(begin + m / 2), y[0] + 3, str(value), ha='center')
    box(ax, at(e['total'] - e['escape']), y[0], e['escape'] * unit, h, face='#e1e4e8', lw=.5)
    put(at(e['total'] - e['escape'] / 2), y[0] + 3, 'E', ha='center')
    start = e['start']
    put(left - 5, y[1] + 3, 'pieces by centre', ha='right')
    for m, j in grouped:
        box(ax, at(start), y[1], m * unit, h, face=solid[j], lw=.5)
        put(at(start + m / 2), y[1] + 3, str(m), ha='center', color='white' if j == 0 else INK)
        start += m
    put(at(start) + 5, y[1] + 3, bits(max(m for m, _ in grouped)))
    start = e['start']
    put(left - 5, y[2] + 3, 'pieces by cause', ha='right')
    for n, (m, j, kind) in enumerate(fine):
        box(ax, at(start), y[2], m * unit, h, face=(light if kind else solid)[j], lw=.5)
        put(at(start + m / 2), y[2] + 3, str(m), ha='center')
        place = [(at(start + m) - 1, 'right'), (at(start + m / 2) + 1, 'center'), (at(start) + 3.5, 'left')][n]
        put(place[0], y[2] - 11.5, f"{names[j]} {'profile' if kind else 'spike'}", ha=place[1])
        start += m
    put(at(start) + 5, y[2] + 3, bits(max(m for m, _, _ in fine)))
    put(left - 5, y[3] + 3, 'centre blocks', ha='right')
    start = 0
    for j in range(3):
        w = (e['weight'][j] + e['weight'][8 + j]) * e['scale']
        box(ax, at(start), y[3], w * unit, h, face=solid[j], lw=.5)
        put(at(start + w / 2), y[3] + 3, f'{names[j]} {w}', ha='center', color='white' if j == 0 else INK)
        start += w
    box(ax, at(start), y[3], e['escape'] * unit, h, face='#e1e4e8', lw=.5)
    put(at(start + e['escape'] / 2), y[3] + 3, 'E', ha='center')
    rx = at(e['rank'] + .5)
    for low, up in [(y[1] + h, y[0]), (y[3] + h, y[2] - 13.2), (y[3] - 3, y[3])]:
        ax.plot([rx, rx], [low, up], color=INK, lw=.9, zorder=7)
    for rank in (0, e['start'], e['start'] + e['mass'], 24, e['total']):
        ax.plot([at(rank)] * 2, [y[3] - 3, y[3]], color=INK, lw=.6)
        if rank != e['start']:
            put(at(rank), y[3] - 12.5, str(rank), ha='center' if rank < 27 else 'right')
    put(rx, y[3] - 12.5, f"rank {e['rank']}", ha='center')
    put(90, 2.6, '(a) contributions, mass and start', ha='center')
    put(300, 2.6, '(b) partitions of the 27 ranks', ha='center')
    save(fig, out, 'arithmetic', pdf)
