# Reference implementations

These directories are scientific and interface references, not the modern
Benchmark_v2 runtime. Archived instructions describe their upstream projects;
they do not override Benchmark_v2 development guidance.

| Directory | Source | Snapshot commit |
| --- | --- | --- |
| `CaMa-Flood_v4/` | https://github.com/global-hydrodynamics/CaMa-Flood_v4 | `1c7b667d8f23d31a0fb913d7650f969016d704a5` |
| `AllocRiverGauge/` | https://github.com/global-hydrodynamics/AllocRiverGauge | `61657511adc946eb222303d3ef5806d1acc45a10` |
| `bench_v1/` | Owner-supplied former benchmarking implementation | See development status. |
| `cama/` | Separately archived owner-supplied sub-basin reference | See its README/checksum. |

The first two snapshots were added on 2026-10-21 as ordinary tracked files,
not submodules. A normal Benchmark_v2 clone therefore includes their sources,
manuals, licenses, and upstream-tracked example/support files. Their nested Git
metadata is not part of this repository. The source URLs and commits above
identify the exact upstream baseline; no automatic upstream synchronization occurs.

All 413 CaMa-Flood and 113 AllocRiverGauge upstream-tracked files are retained.
Only `.gitignore` files requiring explicit exceptions were adapted to expose
files already tracked by upstream; all other upstream file contents are unchanged.
Original ignore patterns are retained. Global Benchmark_v2 exclusions have narrow
snapshot exceptions, while OS metadata, credentials and build artifacts remain
excluded according to the applicable rules. Additions need review; do not copy
production datasets or private observations into these snapshots.

CaMa-Flood includes Apache-2.0 licensing and AllocRiverGauge includes MIT
licensing; retain their LICENSE files and notices. CaMa-Flood's README distinguishes
code licensing from data licensing. Inclusion here does not grant new rights to
external map packages or private data. Upstream examples include runoff NetCDFs,
archives and gauge metadata/allocation tables; these are upstream reference
assets, not approval to add production GRDC discharge records. CaMa-Flood
`etc/validation/ReadMe.md` identifies its sample observations as dummy.

For CaMa-Flood formats and behavior, consult its README, `doc/`, `src/`, `map/`
and `gosh/`. For allocation conventions, consult AllocRiverGauge's `ReadMe.md`,
`doc/Manual.md`, `src/` and `map/`: allocation proceeds from a high-resolution
river network to the coarse CaMa grid. Execution of these archived projects is
not validated merely by storing their files. Modern tests target `tests/`.

To refresh a snapshot, obtain a reviewed upstream revision separately, preserve
its license, compare its tracked manifest and source bytes, exclude Git metadata,
and update this provenance and `docs/development_status.md` in the same change.
Do not silently modify reference algorithms or initialize embedded repositories.
