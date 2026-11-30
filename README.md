# Lunar composition study

**Research snapshot · 30 October 2026 · preliminary, not peer reviewed**

Numerical lunar FeO and TiO₂ maps, their bivariate representation, and an experimental reconstruction of missing source estimates. Contact: [science@livemoon.space](mailto:science@livemoon.space).

This replacement documents the current Atlas implementation: a **12,288 × 6,144 Clementine-derived grid**, optional **0.25° gap predictions**, and a **25-class bivariate display**. The original spatial reconstruction benchmark is retained separately. It does not validate the finer grid's chemical accuracy or its reconstructed gaps.

## Current maps

![FeO × TiO₂: near side, far side and equirectangular projections](maps/bivariate-plate.png)

| Map | Plate | Full grid image |
| --- | --- | --- |
| FeO | [PNG](maps/feo-plate.png) · [PDF](maps/feo-plate.pdf) | [12,288 × 6,144 PNG](maps/feo-equirectangular.png) |
| TiO₂ | [PNG](maps/tio2-plate.png) · [PDF](maps/tio2-plate.pdf) | [12,288 × 6,144 PNG](maps/tio2-equirectangular.png) |
| FeO × TiO₂ | [PNG](maps/bivariate-plate.png) · [PDF](maps/bivariate-plate.pdf) | [12,288 × 6,144 PNG](maps/bivariate-equirectangular.png) |
| Joint provenance | [PNG](maps/provenance-plate.png) · [PDF](maps/provenance-plate.pdf) | Source / model / unavailable / excluded |

Each plate contains near-side and far-side orthographic hemispheres plus a global equirectangular map. North is up and longitude is east-positive. Grey means unavailable, including unsupported polar coverage. These are composition maps, without terrain shading or contours. The image pixels encode display colours, **not recoverable analytical abundance values**.

The composition figures show optional reconstruction enabled. Original fine-grid estimates always take priority. A missing channel can use only its existing supported coarse prediction within ±65°; those estimates retain their coarse support. Consult the provenance plate before interpreting apparent continuity across gaps.

## Read the study

- [Technical report](docs/TECHNICAL_REPORT.md): data, equations, reconstruction, validation and current display semantics.
- [Reproducibility](docs/REPRODUCIBILITY.md): included data, exact checks, benchmark rerun and map exports.
- [Source attribution and rights](THIRD_PARTY_NOTICES.md).
- [Benchmark results](results/fusion-validation.json) and [numerical preparation audit](results/native-validation.json).

![Spatial reconstruction benchmark](results/fusion-validation.png)

## Scope and resolution

| Component | Support | Meaning |
| --- | --- | --- |
| Current source grid | ~0.89 km equatorial / north–south spacing | Area-weighted estimates from warped 200 m Clementine reflectance; ≥90% valid source area per channel |
| Optional gap predictions | 0.25° point samples, ~7.58 km at equator | Experimental reconstruction onto the Clementine reference scale; nearest coarse prediction reused only where native data are absent |
| Original benchmark | Same 0.25° sparse point grid | Buffered spatial holdouts against another retrieved map, rather than independent chemistry |
| Display | Continuous individual palettes; 5 × 5 bivariate classes | Classification and colour improve reading, without adding observations |

East–west cell spacing decreases with latitude. Grid spacing, source pixel spacing, apparent texture and chemical accuracy are different quantities. No claim of improved absolute chemistry, global uncertainty calibration or a new fusion algorithm is made.

## Run checks

Python 3.11 or later; tested with Python 3.13.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/verify_bundle.py
MPLCONFIGDIR=work/matplotlib .venv/bin/python -m unittest discover -s scripts -p 'test_*.py'
```

The compact study data and saved results are included. Large source mosaics, app code and binary app-data packs remain outside Git history. [App data downloads](docs/APP_DATA_DOWNLOADS.md) describes the versioned numerical Release assets, local packaging and publication. Rebuilding the latest map images requires the pinned tile product; the original benchmark can be rerun offline from this repository alone.

First-party licensing remains undefined; third-party dataset rights are documented separately. GitHub Pages is not enabled. Published data are available from the [composition-v2 release](https://github.com/livemoon-space/lunar-composition-study/releases/tag/composition-v2).
