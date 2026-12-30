# Reproduction

## Settings

| Variable | Meaning | Default |
|---|---|---|
| `PYTHON` | Python interpreter | `python3` |
| `CXX` | C++20 compiler | `c++` |
| `CPPFLAGS`, `CXXFLAGS` | Include paths and compiler options | empty |
| `LDFLAGS`, `LDLIBS` | Library paths and libraries | empty, `-lzstd -llzma -llz4 -lz` |
| `TMPDIR` | Directory for temporary files | system default |

For libraries outside the system paths, give their include and library directories.

```bash
CXX=clang++ CPPFLAGS="-idirafter $PREFIX/include" LDFLAGS="-L$PREFIX/lib -Wl,-rpath,$PREFIX/lib" ./check.sh --all
```

The scripts write nothing into this directory. A ZIP copy, a Git clone and a linked worktree all pass the integrity check. A root `.git` entry is accepted only if it is a repository directory or the pointer file of a worktree. All other files must be listed in `SHA256SUMS`.

The check compares bytes. If Git is configured to convert line endings, clone without conversion.

```bash
git clone -c core.autocrlf=false URL osmic
```

## Tables, numbers and figures

`reproduce.sh OUTPUT_DIR` needs a new or empty directory outside this package. It repeats `code/check.py`, writes `tables` and `figures`, and compares the tables with `paper/tables`. SVG figures need no particular font. PDF figures embed Times New Roman, which is found by its family name or in a given directory.

```bash
./reproduce.sh ../osmic-output --pdf --font-dir /path/to/fonts
```

Figures 1 and 2 use the codec traces in `results/worked_example.json`. Figure 3 pairs the ordinary packer and the full codec on each source. Figure 4 uses the frame records and the 270 generated channels. Figure 5 uses the probe counts and the six timed pairs per source in `results/inverse_observations.csv`. Pair zero is the warm-up. The whiskers show the measured minimum and maximum.

The next command compares all generated blocks of a manuscript source with the observations.

```bash
python3 paper/scripts/make_tables.py results protocols/published_rq1.csv /path/to/main.tex --check
```

## Full measurements

The measurements were made on Ubuntu 24.04 with GCC 13.3, Python 3.11, liblzma 5.4.5 and Zstandard 1.5.5 on an AMD EPYC 7K62. They need a Linux host with GNU time, `taskset`, GNU tar, PCRE2, libarchive and Boost.Iostreams, sixteen physical cores for LogNexus-P, and several hundred gigabytes of storage. [protocols/upstream/environment.json](protocols/upstream/environment.json) lists the versions. Use four distinct physical cores for `--cores`.

```bash
export WORK=/path/to/new-workspace CORES=0-3 PARALLEL=0-15
```

```bash
python3 code/setup_work.py "$WORK" --all-controls
```

```bash
python3 code/tasks.py "$WORK" build selftest baselines download extract --cores "$CORES"
```

```bash
python3 code/tasks.py "$WORK" reference primary other-systems sample timing transfer --cores "$CORES" --parallel "$PARALLEL"
```

```bash
python3 code/tasks.py "$WORK" ablate aligned mechanism laboratory inverse probes --cores "$CORES"
```

`setup_work.py` stages third-party sources at pinned commits and checks their digests. `--mirror DIR` reads them from a local copy. It refuses occupied, redirected and in-package locations before it writes. `download` obtains the Loghub archives and `transfer` the Cray XT archives from their providers. Every stage creates its output once and keeps the files of a failed run. Archive sizes repeat exactly. Rates depend on the host.
