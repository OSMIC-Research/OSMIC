# OSMIC

OSMIC (Ordered-Support Mixture Integer Coding) is a lossless compressor for software logs. It codes each covered number under the summed integer mass of eight forecasts. The order of the forecast supports lets the decoder find it among at most eight positions with at most four interval evaluations.

This package contains the codec, its tests, the experiment scripts and every numeric observation behind the tables and figures of the paper. The example in Figure 1 uses generated records. No benchmark log text is included.

## Quick start

Install a C++20 compiler, Python 3.11 or later and the development files of Zstandard, liblzma, LZ4 and zlib.

```bash
python3 -m pip install -r requirements.txt
```

```bash
./check.sh
```

```bash
./reproduce.sh /path/to/new-directory
```

`check.sh` verifies the package against `SHA256SUMS`, recomputes the study from the recorded observations, compiles the codec and runs its tests. `check.sh --all` adds all codec variants, sanitizer builds, the generated channels, both decoders and tests with damaged input. `reproduce.sh` writes the table bodies, the named numbers and the figures. Both work from any directory and end with a nonzero status after any failure. See [REPRODUCE.md](REPRODUCE.md) for compiler settings, PDF figures and full measurements.

## Using the codec

```bash
python3 code/toolchain.py study ../osmic
```

```bash
../osmic enc v2_mix 4 100000 ../input.log ../frames
```

```bash
../osmic dec 4 ../frames ../restored
```

The arguments of `enc` are the method, the number of threads, the records per block, the input and a new directory for the blocks. `dec` restores one file per block. Joined in numeric order, these files equal the input.

## Names

The frozen source keeps its original identifiers. The table lists each one once.

| Identifier | Name in the paper |
|---|---|
| `v2_mix`, `density.hpp` | OSMIC |
| `v2_plain` | Ordinary packing only |
| `v2_elite` | One centre per channel |
| `v2_hard` | All credit to largest cause |
| `v2_atom` | No profiles |
| `v2_c0_mix` | No context counts |
| `d0_v2_mix` | Key in column order |
| `v2_uniform`, `v2_equal` | Fixed mixture weights, equal credit to contributing causes |
| `f0_v2_mix`, `a0_v2_mix` | Flat profiles, no spike-only alternative (packing stays available) |
| `v2_s2_mix`, `t0_v2_mix` | No left field, tail reference among centres only |
| `v2_fast`, `v2_full` | Pilot of 768 values, pilot of 4,096 values |
| `v2_winner` | One centre by residual length |
| `matched` | XZ filter of OSMIC on raw blocks |
| `LN`, `LNP` | LogNexus with four cores, LogNexus-P with 16 cores |
| `Denum4` | Denum with up to four concurrent blocks |

## Contents

| Path | Purpose |
|---|---|
| `code/bench` | Frozen codec, block format, measurement driver and unit tests |
| `code` | Experiment scripts and the recomputation of the study (`check.py`) |
| `checks` | Integrity, mechanism, path and failure tests |
| `protocols` | Comparison rules, published values, input manifests and source pins |
| `results` | Recorded observations, described in [results/README.md](results/README.md) |
| `paper` | Programs for tables, numbers and figures, and the generated table bodies |
