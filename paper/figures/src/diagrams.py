"""The two explanatory diagrams. Every number comes from results/worked_example.json, the output of checks/worked_example.cpp."""
import math

from matplotlib.patches import Rectangle

from style import BLUE, GREEN, INK, ORANGE, SIZE, arrow, canvas, save

KEY, FIELD, OTHER = '#cfe6df', '#f6d3b8', '#c3c8ce'
# Colour and hatch of the three forecasts that support the example value, by codec index.
CAUSE = {5: (BLUE, None), 7: (ORANGE, '////'), 2: (GREEN, 'xxxx')}
RULES = ['previous value', 'same layout', 'same layout + change', 'left field', 'previous + key shift', 'same key', 'same layout + key shift', 'same key + change']


def box(ax, x, y, w, h, face='white', edge=INK, lw=.6, z=2, **more):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=face, edgecolor=edge, lw=lw, zorder=z, **more))


def width_of(ax, text):
    fig = ax.figure
    t = ax.text(0, 0, text, fontsize=SIZE)
    w = t.get_window_extent(fig.canvas.get_renderer()).width * 72 / fig.dpi
    t.remove()
    return w


def writer(ax):
    return lambda x, y, s, **k: ax.text(x, y, s, va='baseline', fontsize=SIZE, zorder=8, **k)


def bracket(ax, x, low, high, tip):
    """A line along a whole column of a panel, with one arrow to the next panel."""
    ax.plot([x - 2.5, x, x, x - 2.5], [high, high, low, low], color=INK, lw=.8, zorder=4)
    arrow(ax, [(x, (low + high) / 2), (tip, (low + high) / 2)])


def overview(data, out, pdf):
    log, e = data['records'], data['job_log']
    height, line = 213, 12.3
    fig, ax = canvas(height, 2)
    put = writer(ax)
    top = height - 11
    bottom = top - 7 * line
    # (a) Records of the example. The last one is coded next.
    now = e['index']
    job = log[now].split()[1]
    history = [i for i in range(now) if log[i].split()[1] == job][-2:]
    rows = [*history, None, *range(now - 4, now + 1)]
    for n, i in enumerate(rows):
        y = top - n * line
        if i is None:
            put(17, y + 2, '. . .')
            continue
        put(12, y, str(i), ha='right')
        x = 17
        for k, word in enumerate(log[i].split()[:4]):
            w = width_of(ax, word)
            if k in (1, 3):
                hot = i == now and k == 3
                box(ax, x - 1.2, y - 2.6, w + 2.4, 10.6, face=KEY if k == 1 else FIELD, edge=INK if hot else 'none', lw=.9, z=1)
            put(x, y, word)
            x += w + (3.2 if k in (0, 2) else 6)
        put(x - 1, y + 2, '. . .')
    bracket(ax, 107, bottom - 2, top + 7, 118)
    # (b) The eight forecasts. Marks identify those that place mass on the coded value.
    left = 129
    for n, (rule, value) in enumerate(zip(RULES, e['centre'])):
        y = top - n * line
        if n in CAUSE:
            box(ax, left - 8, y + .2, 5.6, 5.6, face=CAUSE[n][0], lw=.4, hatch=CAUSE[n][1])
        put(left, y, rule)
        put(left + 115, y, str(value), ha='right')
    bracket(ax, 249.5, bottom - 2, top + 7, 260)
    # (c) A window of the summed masses.
    x0, step, lo, hi = 264, 12.95, 22, 31
    total, v = e['total'], e['value']
    base = bottom + 8.5
    unit = 72 / .5456
    table = {r[0]: r for r in e['support']}
    shares = {}
    for value in range(lo, hi + 1):
        r = table[value]
        parts = [r[3 + j] + r[11 + j] for j in range(8)]
        shares[value] = r[2] / total
        x, y = x0 + (value - lo) * step, base
        stack = [(parts[j], *CAUSE[j]) for j in (5, 7)] + [(sum(parts) - parts[5] - parts[7], OTHER, None)]
        for mass, color, hatch in stack:
            h = mass / total * unit
            if h > .12:
                box(ax, x + 1.6, y, step - 3.2, h, face=color, lw=.4, hatch=hatch)
                y += h
        put(x + step / 2, base - 10.5, str(value), ha='center')
    ax.plot([x0, x0 + 10 * step], [base, base], color=INK, lw=.6)
    column = lambda value: x0 + (value - lo) * step
    box(ax, column(v) + .5, base - 13, step - 1, 12, face='none', lw=.9, z=3)
    put(column(v) + step - 1.6, base + shares[v] * unit + 3, f'{100 * shares[v]:.1f}%', ha='right')
    put(column(v + 1) + step / 2, base + shares[v + 1] * unit + 3, f'{100 * shares[v + 1]:.1f}%', ha='center')
    put(column(v + 2) + 1.6, base + shares[v + 2] * unit + 3, f'{100 * shares[v + 2]:.1f}%', ha='left')
    # (d) Interval of the value above the blocks of the centres.
    length, h, o = 240, 13.5, 3.0
    scale = length / total
    strip1, strip2 = 49, 19.5
    parts = {j: table[v][3 + j] + table[v][11 + j] for j in CAUSE}
    assert sum(parts.values()) == e['mass']
    y = strip1 + h + 5
    put(o, y, f'mass of {v}:', ha='left')
    x = o + width_of(ax, f'mass of {v}:') + 5
    for n, (j, mass) in enumerate(parts.items()):
        box(ax, x, y + .2, 5.6, 5.6, face=CAUSE[j][0], lw=.4, hatch=CAUSE[j][1])
        text = f'{mass:,}' + (' +' if n < 2 else f" = {e['mass']:,}")
        put(x + 7.5, y, text)
        x += 7.5 + width_of(ax, text) + 4
    for r in e['support']:
        value, begin, mass = r[:3]
        hit = value == v
        box(ax, o + begin * scale, strip1, mass * scale, h, face=FIELD if hit else 'white', lw=.9 if hit else .5, z=3 if hit else 2)
        if mass * scale > 30:
            put(o + (begin + mass / 2) * scale, strip1 + 3.6, f'{value}', ha='center')
    box(ax, o + (total - e['escape']) * scale, strip1, e['escape'] * scale, h, lw=.5)
    start = 0
    for j in sorted(range(8), key=lambda j: (e['centre'][j], j)):
        w = (e['weight'][j] + e['weight'][8 + j]) * e['scale']
        color, hatch = CAUSE[j] if j in (5, 7) else (OTHER, None)
        box(ax, o + start * scale, strip2, w * scale, h, face=color, lw=.5, hatch=hatch)
        if j in (5, 7):
            cx, text = o + (start + w / 2) * scale, f"centre {e['centre'][j]}"
            if j == 7:
                tw = width_of(ax, text) + 5
                box(ax, cx - tw / 2, strip2 + 1.4, tw, h - 2.8, edge='none', z=5)
            else:
                pivot = cx
            put(cx, strip2 + 3.6, text, ha='center', color='white' if j == 5 else INK)
        start += w
    box(ax, o + start * scale, strip2, e['escape'] * scale, h, lw=.5)
    rank = o + e['rank'] * scale
    ax.plot([rank, rank], [strip2 - 2.5, strip1 + h + 2.5], color=INK, lw=.9, ls=(0, (3, 1.6)), zorder=7)
    put(rank + 3, strip1 - 11.5, f"rank {e['rank']:,}")
    put(o + length, strip1 - 11.5, f'{total:,} ranks', ha='right')
    # (e) The bracket before each probe, aligned with the columns of (c).
    a, b = e['left'][e['pivot']], e['left'][e['pivot']] + e['width']
    row, first = 12.3, 65
    for n, (probe, low, high) in enumerate(zip(e['probe'], e['probe_start'], e['probe_end'])):
        y = first - n * row
        for value in range(a, b):
            here = value == probe
            box(ax, column(value), y, step, row - 1.4, face=(FIELD if value == v else '#d9dce0') if here else 'white', lw=.9 if here else .5, z=3 if here else 2)
            put(column(value) + step / 2, y + 2.4, str(value), ha='center')
        if e['rank'] < low:
            b, text = probe, 'high'
        elif e['rank'] >= high:
            a, text = probe + 1, 'low'
        else:
            text = f'found: step {probe}'
        put(column(hi) + step if n < 3 else column(v + 1) + 4, y + 2.4, text, ha='right' if n < 3 else 'left')
    # Flow from the value to its interval and from the selected block to the search.
    lane = bottom - 10.5
    arrow(ax, [(column(v) + step / 2, base - 13), (column(v) + step / 2, lane), (20, lane), (20, strip1 + h + 14)])
    arrow(ax, [(pivot, strip2 - .3), (pivot, strip2 - 6), (254.5, strip2 - 6), (254.5, first + row / 2 - .7), (x0 - 1, first + row / 2 - .7)])
    for x, text, y in [(60, '(a) records', lane - 11), (185, '(b) forecasts', lane - 11), (332, '(c) window of the summed mass', lane - 11), (122, '(d) intervals of values, blocks of centres', 2.6), (330, '(e) search', 2.6)]:
        put(x, y, text, ha='center')
    save(fig, out, 'overview', pdf)


def arithmetic(data, out, pdf):
    e = data['three_centres']
    height = 123
    fig, ax = canvas(height, 2)
    put = writer(ax)
    support = {r[0]: r for r in e['support']}
    names = 'ABC'
    solid, light = [BLUE, ORANGE, GREEN], ['#a9c3e4', '#f0bd98', '#d3e8e1']
    v = e['value']
    # (a) One row for each spike and each profile.
    x0, cell, high, top = 62, 11.6, 11.4, height - 12.3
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
    y = [top - 4.5, top - 24.5, top - 41.5, top - 72]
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
        put(place[0], y[2] - 10, f"{names[j]} {'profile' if kind else 'spike'}", ha=place[1])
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
    for low, up in [(y[0] - 2, y[0]), (y[1] + h, y[0]), (y[3] + h, y[2] - 11.5), (y[3] - 3, y[3])]:
        ax.plot([rx, rx], [low, up], color=INK, lw=.9, zorder=7)
    for rank in (0, e['start'], e['start'] + e['mass'], 24, e['total']):
        ax.plot([at(rank)] * 2, [y[3] - 3, y[3]], color=INK, lw=.6)
        if rank != e['start']:
            put(at(rank), y[3] - 12.5, str(rank), ha='center' if rank < 27 else 'right')
    put(rx, y[3] - 12.5, f"rank {e['rank']}", ha='center')
    put(90, 2.6, '(a) contributions, mass and start', ha='center')
    put(300, 2.6, '(b) partitions of the 27 ranks', ha='center')
    save(fig, out, 'arithmetic', pdf)
