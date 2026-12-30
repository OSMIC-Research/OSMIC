# Observations

Sizes are in bytes, rates in MiB/s and times in seconds unless a column name says otherwise. No benchmark log text is included. The worked example contains generated records.

| Files | Content |
|---|---|
| `replications`, `primary` | 38 complete OSMIC runs and their medians per source |
| `reference_runs`, `reference` | 54 LogNexus runs, medians and published values |
| `endpoints`, `paired`, `exclusions`, `judgement.json`, `multiplicity` | 48 cells, paired effects, group exclusions, target and the family of 27 tests |
| `ablation_*` | Six variants and the matched XZ filter on complete sources |
| `centers`, `transfer_controls` | Variants on central blocks and on Cray XT prefixes |
| `gzip6`, `lz4`, `zstd3`, `zstd19`, `xz6`, `Denum4` (`*_summary`), `lite_center` | Other systems. LogLite covers the central blocks. The B format keeps the tokens of 16 blocks and the bytes of 15, also after recompression (`BZ`, `BL`). The decoder of the b format crashed on Mac. Its other 15 outputs keep their tokens and four keep their bytes |
| `physical_rows` | Records of the LogNexus output that keep tokens, bytes and offsets |
| `short_*`, `timing_*`, `join_*`, `external_observations`, `external_pairs` | Paired runs with LogNexus |
| `primary_frames`, `primary_by_source`, `primary_effects` | Routing of values and label costs per block, per source and in total. `grouped` codes the largest group of causes with one centre and `fine` codes the largest cause |
| `external_frames`, `external_by_source`, `external_effects`, `external_distinct` | The same for Cray XT |
| `lab_grid` | 270 generated channels |
| `probe_counts`, `inverse_*` | Interval evaluations and decoder timings on central blocks |
| `worked_example.json` | Output of `checks/worked_example.cpp` for the two diagrams |
| `baseline_provenance`, `development` | Scope of each comparison and results on development inputs |

In the frame tables, `values` counts all numbers, `modelled` those in predictive channels, `escaped` those outside all supports, `direct` those equal to a centre and `near_only` those covered by profiles alone. `overlap` counts values with several causes and `several` those with several distinct centres. Comparisons use the same recorded baseline runs. Default LogNexus, gzip, LZ4, Zstandard and XZ 6 have three repetitions for each of the 11 sources of at most 192 MiB and one for each of the five larger sources. LogNexus-P, Denum and the raw XZ filter have one run per source. The paired timing records use a separate schedule.
