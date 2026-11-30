# Reproducibility and inventory

This is a curated replacement snapshot. It contains the current report, selected evidence, compact sparse study arrays, palette/projection code and map exports. The app, browser prototypes, superseded experiments and large raw mosaics are excluded. The numerical native tile product and coarse study fields are available separately as versioned GitHub Release assets.

## Environment

Python 3.11+; tested with 3.13, NumPy 2.4.3, Matplotlib 3.10.8 and Pillow 12.2.0. See `requirements.txt`. No network is needed for bundle checks, tests or the original benchmark rerun.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/verify_bundle.py
MPLCONFIGDIR=work/matplotlib .venv/bin/python -m unittest discover -s scripts -p 'test_*.py'
```

The integrity check hashes every declared file, rejects unexpected publication files, checks compact-array shapes and original-input hashes, verifies source preservation and prediction counts, and links the maps to the pinned native manifest. The inventory excludes itself and `.git/` to avoid recursive hashing.

## Compact numerical archive

`data/study.npz` is a lossless container of the original sparse study arrays. All fields are north-first, 720 rows × 1440 columns, east-positive longitude from −180° to +180°. Cell centres are `longitude = −180 + (x + 0.5)/4`, `latitude = 90 − (y + 0.5)/4`. These are 0.25° point samples rather than area means.

| Array | Shape / dtype | Meaning |
| --- | --- | --- |
| `clementine`, `kaguya` | 720 × 1440 × 2, float32 | Original FeO, TiO₂ in wt%; −1 unavailable |
| `wac` | 720 × 1440 × 1, float32 | WAC TiO₂ reference; below 2 is censored, not quantitative |
| `clementine_filled`, `kaguya_filled` | 720 × 1440 × 2, float32 | Original channels plus supported bivariate gap predictions |
| `*_quality` | 720 × 1440 × 2, uint8 | 0 unavailable; 1 original; 2 modelled; 3 rejected donor range |
| `*_regional_error` | 720 × 1440 × 2, float32 | Held-out regional source-reconstruction RMSE for predicted channels; −1 unavailable |

Source and processing metadata are retained in `data/study-metadata.json`. The superseded palette attribution has been removed; scientific input identities and numerical payload hashes are unchanged. Their binary-file hashes apply to the corresponding arrays serialized in little-endian float32 / uint8, not the NPZ container. Reconstruction does not alter original valid channel values. `results/fusion-gap-predictions.npz` preserves the original sparse candidates for all three model choices, not only the selected joint fills.

## Rerun the original reconstruction benchmark

```sh
MPLCONFIGDIR=work/matplotlib .venv/bin/python scripts/reproduce_benchmark.py
```

The wrapper expands and verifies only the three input fields into `work/benchmark/inputs`, then runs the unchanged `audit_abundance_fusion.py`. Outputs go to `work/benchmark/results`; saved evidence in `results/` is not overwritten. The retained generator hash can be checked against `results/fusion-validation.json`.

Compare numerical metrics, candidate indices, flags and estimates with the archived results. Generation timestamps and rendered figure/PDF metadata can differ; they are not numerical reproducibility failures. BLAS versions may cause small floating-point differences. The benchmark may take several minutes.

Saved `fusion-validation.json` is an unmodified experiment record. Its figure records include PNG, SVG and PDF names from the original run; this curated snapshot retains the PNG figures only. Saved native-validation and reference-comparison records likewise describe their original runs; they are evidence records, not claims that all original audit files are bundled.

## Rebuild the current 2D maps

This step requires the **prepared AtlasAbundanceNative folder**, including its pinned manifest and finest-level tiles. Obtain it by downloading and verifying the versioned data pack and running the extractor described in [App data downloads](APP_DATA_DOWNLOADS.md#download-and-extract-for-research). The compressed tiles total 201,563,532 bytes across all four levels; the full folder includes its manifest. The export needs the 1,152 finest-level files, plus the manifest. It does not need the Atlas app or network access once that product is supplied.

```sh
MPLCONFIGDIR=work/matplotlib .venv/bin/python scripts/build_maps.py \
  --native work/composition-v2-extracted/AtlasAbundanceNative \
  --work work/maps \
  --output work/map-exports
```

The supplied manifest must exactly match `data/native-manifest.json`. Every finest-level compressed tile is checked against its declared byte length and SHA-256 before decoding. `65535` is missing, supported zero is retained, and one-cell halos are discarded. The builder uses archived Clementine-scale model cells only where native channels are unavailable. Quality, donor-range and latitude gates match the report. Reconstructed values remain nearest containing coarse-cell values.

The three full-grid images are 12,288 × 6,144 RGB PNGs. All four plates are exported as PNG and PDF, with hemisphere and equirectangular projections. They reproduce the current default FeO enhanced ramp, TiO₂ uniform ramp and 25 bivariate classes with reconstruction enabled. Map panels use nearest-cell display sampling. No smoothing or terrain shading is introduced. Exports are visualizations, not georeferenced numerical rasters and not a substitute for numeric source values or per-channel provenance.

`maps/map-metadata.json` records the palette semantics, generator hash, native product pin and newly calculated exact-area coverage within ±65°. Coverage weights intersect each fine-grid latitude band with the specified domain. These are descriptive current-grid fractions, not the original sparse benchmark's equal-point fractions.

### Native product provenance and limits of this bundle

The manifest identifies source URL, ETag, downloaded range hashes, native product tile hashes, numerical encoding and aggregation method. `results/native-validation.json` records the original preparation audit; `results/sampling-fixtures.json` contains independent coordinate/value fixtures. The underlying raw ranges and preparation audit code are not included in this curated report repository. Consequently, the bundle alone can **verify/export a supplied native product**, but cannot independently reconstruct or re-audit that product from raw reflectance offline. This boundary is intentional and must be preserved in any public reproducibility claim.

## Repository integrity

`bundle-manifest.json` lists every distributed file with byte count and SHA-256. Scientific input and product hashes remain distinct from packaging hashes. No first-party license has been selected, and no publication or peer-review status is implied. See `THIRD_PARTY_NOTICES.md` for source attribution and the display implementation.
