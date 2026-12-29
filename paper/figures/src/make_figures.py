"""Draw all figures. Usage: make_figures.py RESULTS_DIR PUBLISHED_CSV OUTPUT_DIR [--pdf] [--font-dir DIR] [--probe]

--probe only tests that the fonts are available and writes nothing."""
import argparse
import json
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
sys.path[:0] = [str(here), str(here.parents[1] / 'scripts')]
import diagrams  # noqa: E402
import plots  # noqa: E402
import style  # noqa: E402
from measured import Data  # noqa: E402

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('results', 'published', 'out'):
        parser.add_argument(name, type=Path)
    parser.add_argument('--pdf', action='store_true')
    parser.add_argument('--font-dir', type=Path)
    parser.add_argument('--probe', action='store_true')
    a = parser.parse_args()
    style.setup(a.pdf, a.font_dir)
    if a.probe:
        sys.exit(0)
    a.out.mkdir(parents=True, exist_ok=True)
    data, example = Data(a.results, a.published), json.loads((a.results / 'worked_example.json').read_text())
    diagrams.overview(example, a.out, a.pdf)
    diagrams.arithmetic(example, a.out, a.pdf)
    for draw in (plots.steps, plots.labels, plots.search):
        draw(data, a.out, a.pdf)
    print('wrote 5 figures to', a.out)
