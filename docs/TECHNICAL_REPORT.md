# Lunar FeO and TiO₂ mapping with source-preserving reconstruction

LiveMoon · science@livemoon.space · 30 October 2026  
Private technical report; preliminary and not peer reviewed.

## Abstract

We compare Clementine- and Kaguya-derived iron oxide (FeO) and titanium dioxide (TiO₂) estimates, test reconstruction of missing values on each product's reference scale, and describe the resulting Atlas visualization. Buffered spatial holdouts on sparse 0.25° samples support improved TiO₂ reconstruction by a joint robust regression relative to separate-variable models. The experiment measures agreement with retrieved source estimates, not absolute chemical accuracy. The current Atlas source layer instead uses a 12,288 × 6,144 area-aggregated Clementine grid. It preserves supported source channels and optionally reuses the original coarse predictions only in missing channels. The fine source preparation has numerical checks; neither finer-scale reconstruction nor independent chemical accuracy has been validated. This report distinguishes those evidential levels.

## 1. Data and reference scales

| Input | Use | Important restriction |
| --- | --- | --- |
| Clementine UVVIS warped five-band mosaic, 200 m | Reflectance-based FeO and TiO₂ retrieval following Lucey et al. (2000) | Warped input differs from the original calibration product; no recalibration or matched instrument footprint |
| Kaguya MI / Zhang et al. (2023) FeO and TiO₂, about 59 m pixels | Donor and alternative reference scale in the sparse study | Retrieved estimates, not ground truth; CC BY 4.0 |
| LROC WAC TiO₂, Sato et al. (2017), version 1.2, 400 m | Additional TiO₂ predictor and reference comparison | Below 2 wt% is censored; the numerical substitute 1 is not a measurement |
| Chang'e-6 returned bulk-soil aliquots, Li et al. (2024), Table 2 | Limited external consistency comparison | One landing region; point samples differ from remote footprints and cannot validate global predictions |

The reconstruction keeps the target product's scale. It does not average two incompatible calibrations and call the result a consensus chemical truth. The supported domain of the reconstruction is strictly |latitude| < 65°. Original Clementine coverage is limited to approximately ±70°.

### Clementine retrieval

For scaled reflectance `R = DN × 0.000137 − 0.00103`, with band wavelengths in nm:

```text
FeO = −17.427 × atan2(R950/R750 − 1.19, R750 − 0.08) − 7.565
thetaTi = atan((R415/R750 − 0.42)/R750)
TiO₂ = 3.708 × thetaTi^5.979
```

Invalid ISIS samples, non-positive required reflectances, non-finite results and estimates outside 0–100 wt% are rejected. The FeO calculation uses the quadrant-preserving `atan2`; an earlier ordinary-arctangent implementation was corrected before the retained benchmark. The reflectance-to-composition transformation is nonlinear, so averaging reflectance before retrieval would not reproduce averaging the retrieved composition.

## 2. Original sparse reconstruction experiment

### Sampling and targets

The original 1440 × 720 grid contains 0.25° nearest-native-pixel **point samples**, about 7.58 km apart at the equator. Native product footprints are unmatched; these are not common-area means. Both source scales are tested in turn as the target. All three model choices use the same retained test points; samples have equal weight rather than area weight.

### Models

1. **Direct:** substitute the donor estimates unchanged.
2. **Separate:** predict target FeO from donor FeO, and target TiO₂ from donor TiO₂ plus WAC features.
3. **Bivariate:** predict both target variables from both donor estimates, their quadratic terms and interaction, WAC features and smooth geographic interactions. Robust fitting uses shared two-channel residual weights.

The geographic basis is `[1, sin(latitude), cos(latitude)cos(longitude), cos(latitude)sin(longitude)]`. The separate FeO, separate TiO₂ and joint models have 12, 28 and 40 features respectively. Ridge penalty is 0.001, with up to nine Huber IRLS iterations, at most 40,000 fit rows and fixed random seed 731. These models differ in flexibility as well as coupling: a gain cannot be attributed exclusively to multivariate information.

WAC values from 2–15 wt% contribute quantitative excess above 2 and its square. Values below 2 supply a censor-category flag only. Missing or above-range WAC values have an unavailable flag. This is a transparent regression experiment, not the full Bayesian multivariate spatial data-fusion model of Nguyen et al. (2017).

### Spatial validation

Five folds of 20° geographic blocks and three offsets of 1° longitude strips are withheld. Separate calibration partitions and 1° training buffers reduce leakage. The entire 20° block containing Chang'e-6 (160–140° W, 50–30° S) is reserved. There are 689,015 block test samples and 104,176 strip test samples per target direction. Features and fitting settings were fixed for this experiment rather than tuned against the saved test scores. Bootstrap intervals resample 20° blocks, not individual cells. This does not eliminate all spatial dependence or simulate every form of real missingness.

## 3. Reconstruction results

Block-holdout RMSE, in **wt% points**:

| Target | Variable | Direct | Separate | Bivariate |
| --- | --- | ---: | ---: | ---: |
| Clementine | FeO | 2.153 | 1.960 | 1.947 |
| Clementine | TiO₂ | 1.244 | 0.699 | 0.571 |
| Kaguya | FeO | 2.153 | 1.601 | 1.500 |
| Kaguya | TiO₂ | 1.244 | 0.773 | 0.721 |

![Spatial holdout results](../results/fusion-validation.png)

The bivariate model reduces TiO₂ RMSE relative to Separate by approximately 18.4% on the Clementine scale and 6.8% on the Kaguya scale in block tests; strip-test gains are about 17.8% and 6.9%. Kaguya FeO improves about 6.3% in block tests. The small Clementine FeO gain is less convincing; its strip-test paired interval includes no improvement. Benefits vary regionally and some regions deteriorate. Empirical nominal-95% source-reconstruction envelopes show roughly 91–97% regional test coverage; they are not calibrated per-cell chemical uncertainty intervals.

![Regional variation in model benefit](../results/fusion-regional-benefit.png)

### Applied coarse candidates

Candidate predictions use the buffered training partition of block fold 4. Calibration fold 0 and the reserved Chang'e-6 block are excluded from fitting. Both donor variables are required. Donor values outside the training ranges are rejected rather than extrapolated. Predictions replace missing channels only; every original valid sample is retained exactly.

| Sparse target | Supported gap cells | Excluded donor-range cells | Reconstructed channels | Joint point coverage, before → after |
| --- | ---: | ---: | ---: | --- |
| Clementine | 25,021 | 3 | 33,424 | 96.45% → 99.79% |
| Kaguya | 26,962 | 40 | 39,806 | 96.19% → 99.79% |

Counts refer to the original 0.25° experiment within ±65°. A cell may need one or two channels, so reconstructed-channel counts differ from gap-cell counts. **The 99.79% coverage is not a measured coverage figure for the newer fine-grid product.**

![Candidates at an actual source gap](../results/fusion-gap-example.png)

## 4. External consistency checks

At the same 99,411 quantitative WAC comparison points, Clementine TiO₂ has correlation about 0.838 and RMS difference 1.771 wt% points; Kaguya has about 0.584 and 2.151. This is agreement between retrieval products. They share dependencies and errors, and their regional ordering varies.

The two Chang'e-6 bulk-soil aliquots have FeO 17.3 and 17.1 wt%, and TiO₂ 2.7 wt%. A 1 km native-image box gives approximately:

| Product | FeO wt% | TiO₂ wt% |
| --- | ---: | ---: |
| Clementine | 17.54 | 6.24 |
| Kaguya | 18.84 | 3.89 |
| WAC | — | 6.70 |

Kaguya TiO₂ is closer to these samples even though Clementine agrees more strongly with WAC overall. The same ordering persists in the 3 km comparison. This single-region mismatch cautions against using inter-product correlation as a proxy for chemical accuracy. It does not independently validate the reconstructed cells.

![Chang'e-6 bulk-soil comparison](../results/change6-soil-reference-comparison.png)

## 5. Current fine-grid Atlas source product

The current source product retrieves composition per valid warped 200 m source pixel, then computes exact spherical-area-weighted means over each target cell. A channel is supported only with at least 90% valid source area. The top grid is 12,288 × 6,144: 888.3794 m north–south and at the equator, using a 1737.4 km reference sphere. East–west spacing decreases with latitude. Four levels of detail are derived using area and valid-coverage weights.

The product stores two unsigned 16-bit channels in 0.01 wt% units; 65535 denotes missing, so a supported zero remains distinct. Per-channel valid-area fractions are stored as unsigned bytes. Tiles have 256 × 256 interiors with a one-cell halo. There are 1,530 compressed tile files, totalling 201,563,532 bytes. The pinned manifest SHA-256 is:

```text
a166412ebbf2b5abe111d372892cd18eaeee9cfedab53336e72e83a0bfc4d3f6
```

The preparation audit verified all tiles and checked 128 independently recomputed source overlaps. The maximum aggregation difference was 1.014 × 10⁻⁶ wt% points, maximum coverage difference 1.287 × 10⁻⁸, and maximum quantization error 0.0049984 wt% points. Those are **numerical implementation checks**, not chemical accuracy estimates. The raw source was acquired in bounded ranges with ETag and per-chunk hashes; a whole-file native source checksum was not verified.

The source product itself contains no modelled gaps. Its `modelledGapFills` metadata remains false.

### Coarse fallback in the three current composition layers

FeO, TiO₂ and FeO × TiO₂ all support the same optional fallback. A valid fine-grid source channel always wins. If absent, the containing 0.25° study cell can supply that channel **only when its quality code is modelled (2)** and the requested latitude is within ±65°. There is no spatial interpolation and no new fine-grid prediction model. Coarse original samples are not substituted for unsupported fine-grid source means. The coarse prediction's residual summaries remain source-scale regional reconstruction diagnostics.

Per-channel quality is 0 unavailable, 1 original, 2 modelled and 3 donor out of training range. The joint view uses priority 3, then 0, then 2, then 1. A bivariate abundance colour is shown only when both channel values exist. One original and one predicted value therefore form a modelled joint cell. Predicted display values are quantized to 0.01 wt%; this does not imply that level of accuracy.

Native estimates and predictions differ in support: area means versus point-sampled regression. Their display together is an explicit experimental continuity aid, not a validated seamless finer-resolution chemical product. Prediction boundaries can remain visible. Polar regions and unsupported gaps remain blank.

## 6. Visualization and 2D maps

Individual maps use a Cividis-based ramp. FeO's default enhanced, monotonic transfer function uses wt% anchors `0, 8, 12, 14, 16, 18, 20, 24` at colour positions `0, .13, .22, .34, .50, .70, .90, 1`. TiO₂ uses uniform spacing from 0 to 12 wt%. Colours saturate outside display limits; those limits do not truncate numerical data. The FeO legend is nonlinear and shows each anchor explicitly.

The current bivariate display has five FeO bins split at 8, 16, 18 and 20 wt%, and five TiO₂ bins split at 1, 3, 6 and 9 wt%. A value equal to a break enters the higher bin. Twenty-five colours are bilinearly interpolated in RGB from the original nine palette anchors. **The bins are unequal numeric intervals**, not quantiles or equal-width classes. More classes add display gradation, not measurements or uncertainty resolution. The original reconstruction benchmark used three classes per variable; its class-agreement statistics still refer to that earlier 3 × 3 scheme.

![Current joint composition map](../maps/bivariate-plate.png)

The new plates use orthographic hemispheres centred on 0° and 180° E, with an equirectangular world map below. Raster cells are nearest sampled. Standalone 12,288 × 6,144 PNGs retain the full display grid; plate overviews use a fixed nearest-cell reduction and hemisphere projections resample for display only. No terrain shading, contours, smoothing or illumination can be mistaken for abundance variation. RGB exports are illustrative, not numerical abundance rasters. Their projection has no scale bar because scale varies with position and projection; coordinates and sphere definition are explicit.

![Joint provenance](../maps/provenance-plate.png)

Map-generation metadata includes separately calculated spherical-area coverage of the current grid within ±65°. These descriptive fractions must not be substituted for benchmark accuracy or quoted as the original point-coverage result.

| Current fine-grid domain, ±65° | Original source area | Modelled area | Available after fallback |
| --- | ---: | ---: | ---: |
| FeO | 96.5415% | 2.2730% | 98.8145% |
| TiO₂ | 97.8465% | 1.6867% | 99.5331% |
| Both channels jointly | 95.7423% | 2.9471% | 98.6894% |

Here joint modelled area means at least one channel is predicted and both exist. The remaining area is unavailable or excluded. The lower joint coverage than the older 99.79% point result is consistent with the stricter fine-footprint support test and different spatial weighting; no improved accuracy follows from either coverage percentage.

## 7. Evidential limits and next scientific work

The layer is defensible as a documented visualization of specified retrieved products, with clearly marked experimental reconstruction. It is not yet defensible as a newly validated global chemical dataset. Source calibration and instrument footprints remain unmatched. The finer source means have not been recalibrated against laboratory measurements. The holdouts target source agreement and artificial missingness; real gaps and donor-range filtering can create selection effects. One returned-soil region is insufficient to assess global bias.

Further scientific work should evaluate matched footprints and registration, multiple independent returned-sample regions with uncertainty, and fine-support holdouts before assigning chemical accuracy or fine-scale prediction claims. An ablation that matches model flexibility is needed to attribute benefits specifically to cross-variable coupling. Palette reuse terms must also be resolved before public distribution. This snapshot remains private and makes no publication or novelty claim.

## References

1. Lucey, Blewett & Jolliff (2000). [Lunar iron and titanium abundance algorithms](https://doi.org/10.1029/1999JE001117).
2. Zhang et al. (2023). [Kaguya MI composition retrieval](https://doi.org/10.1016/j.icarus.2023.115505). [FeO data](https://zenodo.org/records/7263426); [TiO₂ data](https://zenodo.org/records/7264329).
3. Sato et al. (2017). *Lunar mare TiO₂ abundances estimated from UV/Vis reflectance*. [doi:10.1016/j.icarus.2017.06.013](https://doi.org/10.1016/j.icarus.2017.06.013).
4. Li et al. (2024). Chang'e-6 samples, Table 2. [doi:10.1093/nsr/nwae328](https://doi.org/10.1093/nsr/nwae328).
5. Chang'e-6 landing coordinates. [doi:10.34133/space.0301](https://doi.org/10.34133/space.0301).
6. Nguyen, Cressie & Braverman (2017). Multivariate spatial data fusion. [doi:10.3390/rs9020142](https://doi.org/10.3390/rs9020142).
7. Roberts et al. (2017). Spatial cross-validation strategy. [doi:10.1111/ecog.02881](https://doi.org/10.1111/ecog.02881).
8. Joshua Stevens. [How to Make a Bivariate Choropleth Map](https://www.joshuastevens.net/cartography/make-a-bivariate-choropleth-map/). Original nine palette anchors; reuse terms unresolved.

Source authors, transformations and rights are detailed in [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
