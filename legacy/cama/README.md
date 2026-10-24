# CaMa-Flood reference

`get_subbasin.F90` is an unchanged copy of the owner-supplied CaMa-Flood
`map/src/src_param/get_subbasin.F90`. No upstream revision or license is inferred.
Retain its source provenance and applicable CaMa-Flood terms.

SHA-256: `a326f18fee8867c3e18562f59efc13ffaa1a19c5f4d77b2a258dc474815d25ac`.

The original has unsafe negative-terminal indexing in the area-jump loop and
negative basin-size indexing for small terminal basins. Keep this archival source
unchanged; the Python implementation guards indices. See `map/README.md` for
actual comparison results and the limited scope of Fortran equivalence.
