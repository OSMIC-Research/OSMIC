"""Shared look of all figures. Nothing is drawn within 1.5 bp of an edge. Every figure is drawn at its printed size, 396 bp wide, with 9.4 bp upright Times New Roman."""
import logging
import re
import sys
from pathlib import Path

import matplotlib
import numpy as np
matplotlib.use('Agg')
from matplotlib import font_manager, ft2font, pyplot as plt

WIDTH, SIZE, CLEAR = 396.0, 9.4, 1.5
BLUE, ORANGE, GREEN = '#174a86', '#cf6420', '#86c0b0'
INK, SOFT, PALE = '#1a1a1a', '#8b9097', '#e9ebee'
FAMILY = 'Times New Roman'


def setup(pdf, font_dir=None):
    """Select Times New Roman. SVG text stays editable, so its layout may fall back to the STIX metrics of matplotlib."""
    logging.getLogger('matplotlib.font_manager').setLevel(logging.ERROR)
    if font_dir:
        found = 0
        for path in sorted(Path(font_dir).iterdir()):
            if path.suffix.lower() in ('.ttf', '.otf'):
                try:
                    wanted = ft2font.FT2Font(str(path)).family_name == FAMILY
                except RuntimeError:                       # bitmap and damaged fonts
                    continue
                if wanted:
                    font_manager.fontManager.addfont(str(path))
                    found += 1
        if not found:
            sys.exit(f'{font_dir} has no readable {FAMILY} font')
    names = {f.name for f in font_manager.fontManager.ttflist}
    if FAMILY not in names and pdf:
        sys.exit(f'{FAMILY} is not installed. Name its directory with --font-dir')
    plt.rcParams.update({
        'font.family': [FAMILY] if FAMILY in names else ['STIXGeneral'], 'font.size': SIZE, 'font.weight': 'normal', 'axes.labelsize': SIZE, 'xtick.labelsize': SIZE,
        'ytick.labelsize': SIZE, 'legend.fontsize': SIZE, 'axes.titlesize': SIZE, 'pdf.fonttype': 42, 'svg.fonttype': 'none', 'svg.hashsalt': 'osmic',
        'axes.linewidth': .6, 'xtick.major.width': .6, 'ytick.major.width': .6, 'xtick.major.size': 2.6, 'ytick.major.size': 2.6, 'xtick.major.pad': 2, 'ytick.major.pad': 2,
        'axes.labelpad': 2, 'axes.edgecolor': INK, 'text.color': INK, 'axes.labelcolor': INK, 'xtick.color': INK, 'ytick.color': INK, 'lines.linewidth': 1.0,
        'axes.spines.top': False, 'axes.spines.right': False, 'axes.grid': False, 'legend.frameon': False, 'axes.unicode_minus': True, 'hatch.linewidth': .5})


def canvas(height, below=0.0):
    """A figure whose data unit is one big point. The origin lies `below` units above the lower edge."""
    fig = plt.figure(figsize=(WIDTH / 72, (height + below) / 72))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, WIDTH)
    ax.set_ylim(-below, height)
    ax.axis('off')
    return fig, ax


def panel(fig, height, left, bottom, width, tall):
    return fig.add_axes([left / WIDTH, bottom / height, width / WIDTH, tall / height])


def mark(fig, x, y, text, height):
    fig.text(x / WIDTH, y / height, text, ha='center', va='bottom', fontsize=SIZE)


def legend(ax, handles, labels, columns, gap=1.0):
    ax.legend(handles, labels, loc='lower center', bbox_to_anchor=(.5, gap), ncol=columns, borderaxespad=0.1, handletextpad=.35, columnspacing=1.1, handlelength=1.5, borderpad=.1)


def arrow(ax, points, color=INK, width=.8, head=5.0):
    """A polyline through the given points with a filled head at its end."""
    xs, ys = zip(*points)
    ax.plot(xs[:-1] + (xs[-1],), ys[:-1] + (ys[-1],), color=color, lw=width, solid_joinstyle='miter', solid_capstyle='butt', zorder=4)
    ax.annotate('', xy=points[-1], xytext=points[-2], arrowprops=dict(arrowstyle=f'-|>,head_length={head / 10},head_width={head / 25}', color=color, lw=width, shrinkA=0, shrinkB=0, mutation_scale=10), zorder=5)


def check_edges(fig, name):
    """Render the figure and require blank paper along all four edges."""
    size = fig.dpi
    fig.set_dpi(288)
    fig.canvas.draw()
    ink = (np.asarray(fig.canvas.buffer_rgba())[..., :3] < 250).any(axis=2)
    n = round(CLEAR * 288 / 72)
    touched = [side for side, band in dict(top=ink[:n], bottom=ink[-n:], left=ink[:, :n], right=ink[:, -n:]).items() if band.any()]
    fig.set_dpi(size)
    if touched:
        sys.exit(f'{name}: ink within {CLEAR} bp of the {" and ".join(touched)} edge')


def save(fig, out, name, pdf):
    check_edges(fig, name)
    kinds = ['svg', 'pdf'] if pdf else ['svg']
    for kind in kinds:
        path = Path(out) / f'{name}.{kind}'
        meta = {'Creator': None, 'Date': None} if kind == 'svg' else {'Creator': None, 'Producer': None, 'CreationDate': None}
        fig.savefig(path, metadata=meta)
        if kind == 'svg':
            text = re.sub(r"STIXGeneral", FAMILY, path.read_text(encoding='utf-8'))
            path.write_text(text, encoding='utf-8')
    plt.close(fig)
