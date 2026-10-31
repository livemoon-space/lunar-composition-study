# Source attribution and rights

Contact: science@livemoon.space.

## First-party work

The licensing model for first-party code, report and packaging remains undefined. No MIT license or replacement license is granted. Repository privacy does not assign a license. Third-party rights remain separate.

## Kaguya-derived estimates — CC BY 4.0

Liang Zhang, Xubing Zhang, Maosheng Yang, Xiao Xiao, Denggao Qiu, Jianguo Yan, Long Xiao and Jun Huang. FeO and TiO₂ numerical datasets (2022), associated with the [2023 Icarus paper](https://doi.org/10.1016/j.icarus.2023.115505).

- [FeO dataset](https://zenodo.org/records/7263426).
- [TiO₂ dataset](https://zenodo.org/records/7264329).
- [Creative Commons Attribution 4.0 International](https://creativecommons.org/licenses/by/4.0/).

Changes: nearest-native-pixel sparse sampling, invalid-value masking, regression predictions, display classification and derived comparison/map figures. Original valid sampled values are preserved in the study fields. The authors do not endorse these changes. Kaguya data influence the optional Clementine-scale predictions; they do not replace supported finer Clementine estimates.

## Clementine UVVIS

[USGS warped five-band 200 m reflectance mosaic](https://astrogeology.usgs.gov/search/map/moon_clementine_uvvis_5_band_warped_image_mosaic_200m). Composition derivation follows [Lucey, Blewett & Jolliff (2000)](https://doi.org/10.1029/1999JE001117).

The compact study contains derived sparse composition samples; the maps additionally use an externally stored, area-aggregated composition product. Reflectance mosaics and the full Atlas tile payload are not redistributed here. Acquisition URLs, ETag, retrieved chunk hashes, processing metadata and product tile hashes are retained in `data/native-manifest.json`. This records partial-range verification; it does not claim a verified whole-file source checksum.

## LROC WAC titanium

Sato, Robinson, Lawrence, Denevi, Hapke, Jolliff and Hiesinger (2017), *Lunar mare TiO₂ abundances estimated from UV/Vis reflectance*, Icarus 296, 216–238. [Paper](https://doi.org/10.1016/j.icarus.2017.06.013); [product](https://data.lroc.im-ldi.com/lroc/view_rdr/WAC_TIO2), version 1.2.

Retained data are masked sparse samples and derived predictions/comparisons, with source metadata in `data/study-metadata.json`. Below-detection values are a censor category rather than precise 1 wt% measurements. Source URLs and scientific citations are not a newly assigned license.

## Returned soils and landing coordinates

Li et al. (2024), [doi:10.1093/nsr/nwae328](https://doi.org/10.1093/nsr/nwae328), Table 2: two bulk-soil aliquots; a distinct clast is excluded. Landing coordinates: [doi:10.34133/space.0301](https://doi.org/10.34133/space.0301). Only derived numerical comparisons and first-party plots are included, not article figures or full text.

## Bivariate palette

The original nine-colour blue/purple palette is attributed to Joshua Stevens, [How to Make a Bivariate Choropleth Map](https://www.joshuastevens.net/cartography/make-a-bivariate-choropleth-map/). The current 25-colour display interpolates between those anchors in RGB. Attribution does not assign a license to the palette. Reuse terms remain to be resolved before public distribution; this repository remains private.

The individual maps use Cividis-based colours; [Matplotlib documents the colormap](https://matplotlib.org/stable/users/explain/colors/colormaps.html). Python dependencies retain their own licenses and are not vendored. All map plates are generated from numerical data; no third-party map artwork is copied.
