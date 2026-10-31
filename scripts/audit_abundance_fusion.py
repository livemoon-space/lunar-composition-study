#!/usr/bin/env python3
"""Source-scale gap reconstruction benchmark; not a calibrated chemistry map.

Ownership boundary: offline research only. Never replace input abundance fields
or app layers. Values are sparse point samples with unmatched native footprints.
The joint candidate is robust cross-variable regression, not full Bayesian MSDF.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

METHODS = ('Direct', 'Separate', 'Bivariate')
CHANNELS = ('FeO', 'TiO2')
COLOURS = ('#8b959d', '#b77932', '#307b9e')
SEED = 731
MAX_TRAIN = 40000
RIDGE = .001


def features(donor, wac, lon, lat, kind):
    """Smooth geographic interactions; every input comes from the donor side.

    WAC <2 is a category, never treated as its substituted numerical value 1.
    Outside WAC's quantitative 2–15 range, only missing/censor flags are used.
    """
    fe, ti = donor.T
    quantitative = np.isfinite(wac) & (wac >= 2) & (wac <= 15)
    censored = np.isfinite(wac) & (wac >= 0) & (wac < 2)
    excess = np.where(quantitative, wac-2, 0)
    flags = [excess, excess**2, censored.astype(float), (~(quantitative | censored)).astype(float)]
    if kind == 'FeO':
        columns = [np.ones(len(fe)), fe, fe**2]
    elif kind == 'TiO2':
        columns = [np.ones(len(fe)), ti, ti**2, *flags]
    else:
        columns = [np.ones(len(fe)), fe, fe**2, ti, ti**2, fe*ti, *flags]
    a, b = np.radians(lon), np.radians(lat)
    geographic = np.column_stack([np.ones(len(fe)), np.sin(b), np.cos(b)*np.cos(a), np.cos(b)*np.sin(a)])
    return (np.column_stack(columns)[:, :, None]*geographic[:, None, :]).reshape(len(fe), -1)


def fit(x, y):
    """Fixed ridge + Huber IRLS. Joint row weights use both residual channels."""
    mean, scale = x.mean(0), x.std(0)
    mean[0], scale[0] = 0, 1
    scale = np.maximum(scale, 1e-6)
    z = (x-mean)/scale
    y = np.asarray(y).reshape(len(x), -1)
    penalty = np.eye(x.shape[1])*RIDGE
    penalty[0, 0] = 0
    weights = np.ones(len(x))
    coefficient = np.zeros((x.shape[1], y.shape[1]))
    for _ in range(9):
        updated = np.linalg.solve((z.T*weights)@z/len(x)+penalty, (z.T*weights)@y/len(x))
        residual = y-z@updated
        spread = np.maximum(1.4826*np.median(abs(residual-np.median(residual, axis=0)), axis=0), 1e-4)
        u = residual/spread
        if y.shape[1] == 2:
            covariance = (u.T*weights)@u/weights.sum()
            diagonal = np.sqrt(np.maximum(np.diag(covariance), 1e-8))
            rho = np.clip(covariance[0, 1]/np.prod(diagonal), -.95, .95)
            distance = np.sqrt(np.maximum(0, (u[:, 0]**2-2*rho*u[:, 0]*u[:, 1]+u[:, 1]**2)/(1-rho*rho)/2))
        else:
            distance = abs(u[:, 0])
        weights = np.minimum(1, 1.345/np.maximum(distance, 1e-12))
        if np.max(abs(updated-coefficient)) < 1e-7:
            coefficient = updated
            break
        coefficient = updated
    return {'mean': mean, 'scale': scale, 'coefficient': coefficient}


def predict(model, x):
    return np.clip(((x-model['mean'])/model['scale'])@model['coefficient'], 0, 100)


def block_ids(lon, lat):
    return np.floor((lat+90)/20).astype(int)*18+np.floor((lon+180)/20).astype(int)


def split_masks(lon, lat, kind, fold):
    bx, by = np.floor((lon+180)/20).astype(int), np.floor((lat+90)/20).astype(int)
    reserved = (bx == 1) & (by == 2)  # Entire Chang'e-6 block; never fit to soils.
    if kind == 'blocks':
        labels = (bx*37+by*17) % 5
        interior = ((lon+180) % 20 > 1) & ((lon+180) % 20 < 19) & ((lat+90) % 20 > 1) & ((lat+90) % 20 < 19)
        test, cal = labels == fold, labels == (fold+1) % 5
        train = ~test & ~cal & interior
    else:
        offset = (3, 9, 15)[fold]
        distance = abs((lon+180-offset+10) % 20-10)
        calibration_distance = abs((lon+180-offset-7+10) % 20-10)
        test, cal = distance < .5, calibration_distance < .5
        train = (distance > 1.5) & (calibration_distance > 1.5)
    return tuple(mask & ~reserved for mask in (train, cal, test))


def train_models(donor, target, wac, lon, lat, rows, seed):
    if len(rows) > MAX_TRAIN:
        rows = np.sort(np.random.default_rng(seed).choice(rows, MAX_TRAIN, replace=False))
    independent = [fit(features(donor[rows], wac[rows], lon[rows], lat[rows], channel), target[rows, ch:ch+1])
                   for ch, channel in enumerate(CHANNELS)]
    joint = fit(features(donor[rows], wac[rows], lon[rows], lat[rows], 'joint'), target[rows])
    return independent, joint, len(rows), rows


def predictions(models, donor, wac, lon, lat):
    separate = np.column_stack([predict(model, features(donor, wac, lon, lat, channel))[:, 0]
                                for model, channel in zip(models[0], CHANNELS)])
    joint = predict(models[1], features(donor, wac, lon, lat, 'joint'))
    return np.stack([donor, separate, joint], axis=1)


def metrics(target, prediction):
    residual = prediction-target
    same = np.column_stack([np.digitize(target[:, ch], bins) == np.digitize(prediction[:, ch], bins)
                            for ch, bins in enumerate(([8, 16], [1, 6]))])
    return {'samples': len(target), 'RMSE': np.sqrt(np.mean(residual**2, axis=0)).tolist(),
            'medianAbsoluteDifference': np.median(abs(residual), axis=0).tolist(),
            'meanPredictionMinusTarget': residual.mean(0).tolist(),
            'classAgreement': same.mean(0).tolist(), 'jointClassAgreement': float(same.all(1).mean())}


def ellipse(calibration_residual, test_residual):
    """Empirical source-reconstruction envelope; no truth-uncertainty claim."""
    covariance = calibration_residual.T@calibration_residual/len(calibration_residual)+np.eye(2)*1e-6
    inverse = np.linalg.inv(covariance)
    cal = np.einsum('ni,ij,nj->n', calibration_residual, inverse, calibration_residual)
    test = np.einsum('ni,ij,nj->n', test_residual, inverse, test_residual)
    threshold = float(np.quantile(cal, .95))
    return {'calibrationResidualSecondMoment': covariance.tolist(), 'calibration95DistanceSquared': threshold,
            'testCoverage': float((test <= threshold).mean())}


def block_summary(target, predicted, lon, lat):
    ids = block_ids(lon, lat)
    result = []
    for block in np.unique(ids):
        mask = ids == block
        result.append({'id': int(block), 'samples': int(mask.sum()),
                       'squaredErrorSums': np.sum((predicted[mask]-target[mask, None, :])**2, axis=0).tolist()})
    return result


def bootstrap(blocks, seed):
    count = np.array([b['samples'] for b in blocks])
    errors = np.array([b['squaredErrorSums'] for b in blocks])
    indices = np.random.default_rng(seed).integers(0, len(blocks), (1000, len(blocks)))
    rms = np.sqrt(errors[indices].sum(1)/count[indices].sum(1)[:, None, None])
    # Positive means lower error for Bivariate. Blocks, not cells, are resampled.
    return {name: np.percentile(rms[:, index]-rms[:, 2], [2.5, 50, 97.5], axis=0).tolist()
            for index, name in enumerate(('DirectMinusBivariate', 'SeparateMinusBivariate'))}


def fill_missing(source, indices, values):
    result = source.copy()
    result[indices] = np.where(source[indices] < 0, values, source[indices])
    return result


def save_figure(fig, output, name):
    files = {}
    for suffix in ('png', 'svg', 'pdf'):
        path = output/f'{name}.{suffix}'
        fig.savefig(path, dpi=220)
        files[suffix] = {'file': path.name, 'SHA256': hashlib.sha256(path.read_bytes()).hexdigest()}
    plt.close(fig)
    return files


def load(preview):
    fields, metadata = {}, {}
    for key, folder, filename, channels in [('Clementine', 'abundance-assets', 'abundance.f32', 2),
                                           ('Kaguya', 'kaguya-abundance-assets', 'abundance.f32', 2),
                                           ('WAC', 'wac-titanium-reference', 'tio2.f32', 1)]:
        meta = json.loads((preview/folder/'manifest.json').read_text())
        data = (preview/folder/filename).read_bytes()
        if hashlib.sha256(data).hexdigest() != meta['payloadSHA256']:
            raise ValueError(key+' checksum mismatch')
        if (meta['width'], meta['height']) != (1440, 720):
            raise ValueError('Unexpected shared grid')
        metadata[key] = meta
        fields[key] = np.frombuffer(data, dtype='<f4').reshape(-1, channels).astype(float)
    if not metadata['WAC']['coverageComplete']:
        raise ValueError('WAC reference download is incomplete')
    return fields, metadata


def run(preview, output):
    output.mkdir(parents=True, exist_ok=True)
    fields, metadata = load(preview)
    yy, xx = np.meshgrid(90-(np.arange(720)+.5)/4, -180+(np.arange(1440)+.5)/4, indexing='ij')
    lat, lon = yy.ravel(), xx.ravel()
    wac = fields['WAC'][:, 0]
    common = (abs(lat) < 65) & (fields['Clementine'] >= 0).all(1) & (fields['Kaguya'] >= 0).all(1)
    rows = np.flatnonzero(common)
    lons, lats, wacs = lon[rows], lat[rows], wac[rows]
    report = {'updatedUTC': datetime.now(timezone.utc).isoformat(), 'channels': list(CHANNELS), 'methods': list(METHODS),
              'inputs': {key: value['payloadSHA256'] for key, value in metadata.items()},
              'scope': '0.25-degree nearest-source point samples within 65S–65N; unmatched native footprints; equal point weights.',
              'model': 'Robust quadratic regression with smooth first-order spherical geographic interactions. Separate uses same-variable inputs; Bivariate uses both donor abundances and WAC TiO2 features, with shared two-channel robust row weights. Not full Bayesian MSDF.',
              'settings': {'seed': SEED, 'maximumTrainingRows': MAX_TRAIN, 'ridgePenalty': RIDGE, 'IRLSIterations': 9},
              'validation': 'Five 20-degree block folds and three 1-degree longitude-strip offsets. Separate calibration partitions; one-degree training buffers. Entire 20-degree Chang’e-6 block reserved. Fixed features/settings; no tuning on test scores.',
              'wacCensoring': 'Values below 2 wt% supply only a below-detection category. Quantitative values 2–15 supply excess above 2. Missing and above-range estimates have an unavailable flag.',
              'interpretation': 'Reconstruction of another source’s scale, not chemistry accuracy. Artificial gaps may differ from real missingness. Correlated retrieval errors and unknown native footprint response remain unresolved. Empirical 95% source-scale envelopes have no guaranteed coverage under spatial dependence.',
              'directions': {}, 'figures': {}}
    sparse = {}
    for direction, donor_name in [('Clementine', 'Kaguya'), ('Kaguya', 'Clementine')]:
        target, donor = fields[direction][rows], fields[donor_name][rows]
        item = {'targetScale': direction, 'donor': donor_name, 'holdouts': {}}
        for kind, folds in [('blocks', 5), ('strips', 3)]:
            targets, estimates, locations, fold_reports = [], [], [], []
            for fold in range(folds):
                train, calibration, test = split_masks(lons, lats, kind, fold)
                models = train_models(donor, target, wacs, lons, lats, np.flatnonzero(train), SEED+fold)
                predictions_cal = predictions(models, donor[calibration], wacs[calibration], lons[calibration], lats[calibration])
                predictions_test = predictions(models, donor[test], wacs[test], lons[test], lats[test])
                fold_report = {'fold': fold, 'fitSamples': models[2], 'availableFitSamples': int(train.sum()), 'calibrationSamples': int(calibration.sum()), 'methods': {}}
                for index, method in enumerate(METHODS):
                    score = metrics(target[test], predictions_test[:, index])
                    score['empirical95Envelope'] = ellipse(predictions_cal[:, index]-target[calibration], predictions_test[:, index]-target[test])
                    fold_report['methods'][method] = score
                fold_reports.append(fold_report)
                targets.append(target[test]); estimates.append(predictions_test); locations.append(np.flatnonzero(test))
                print(f'{direction} target: {kind} fold {fold+1}/{folds} complete', flush=True)
            actual, reconstructed, positions = np.concatenate(targets), np.concatenate(estimates), np.concatenate(locations)
            blocks = block_summary(actual, reconstructed, lons[positions], lats[positions])
            summary = {'methods': {method: metrics(actual, reconstructed[:, i]) for i, method in enumerate(METHODS)},
                       'folds': fold_reports, 'spatialBlocks': blocks, 'blockBootstrap95RMSEDifference': bootstrap(blocks, SEED)}
            item['holdouts'][kind] = summary
        # Candidate gap fills are kept separate and sparse. Observed input values
        # remain byte-identical; neither field is promoted to a truth reference.
        train, calibration, _ = split_masks(lons, lats, 'blocks', 4)
        models = train_models(donor, target, wacs, lons, lats, np.flatnonzero(train), SEED)
        eligible = (abs(lat) < 65) & (fields[donor_name] >= 0).all(1) & (fields[direction] < 0).any(1)
        gap_rows = np.flatnonzero(eligible)
        values = predictions(models, fields[donor_name][gap_rows], wac[gap_rows], lon[gap_rows], lat[gap_rows])
        donor_bounds = np.stack([donor[models[3]].min(0), donor[models[3]].max(0)])
        outside_range = ((fields[donor_name][gap_rows] < donor_bounds[0]) | (fields[donor_name][gap_rows] > donor_bounds[1])).any(1)
        sparse[direction+'_indices'] = gap_rows.astype('<i4')
        sparse[direction+'_predictions'] = values.astype('<f4')
        sparse[direction+'_outsideDonorTrainingRange'] = outside_range.astype('u1')
        item['candidate'] = {'eligibleGapCells': len(gap_rows), 'requiresBothDonorVariables': True,
                             'observedValuesPreserved': True, 'fitSamples': models[2],
                             'fitPartition': 'Buffered training partition of block fold 4; calibration fold 0 and reserved Chang’e-6 block excluded.',
                             'supportedGapCells': int((~outside_range).sum()),
                             'outsideDonorTrainingRangeCells': int(outside_range.sum()), 'donorTrainingBounds': donor_bounds.tolist(),
                             'featureCounts': {'separateFeO': 12, 'separateTiO2': 28, 'bivariate': 40},
                             'separateModels': [{key: value.tolist() for key, value in model.items()} for model in models[0]],
                             'bivariateModel': {key: value.tolist() for key, value in models[1].items()}}
        supported = gap_rows[~outside_range]
        candidate = fill_missing(fields[direction], supported, values[~outside_range, 2])
        observed = fields[direction] >= 0
        if not np.array_equal(candidate[observed], fields[direction][observed]):
            raise ValueError('Candidate changed an observed value')
        domain = abs(lat) < 65
        item['candidate']['jointPointCoverageBefore'] = float(((fields[direction] >= 0).all(1) & domain).sum()/domain.sum())
        item['candidate']['jointPointCoverageAfter'] = float(((candidate >= 0).all(1) & domain).sum()/domain.sum())
        cal_values = predictions(models, donor[calibration], wacs[calibration], lons[calibration], lats[calibration])
        item['candidate']['sourceScaleResidualCovariance'] = {method: np.cov((cal_values[:, i]-target[calibration]).T).tolist() for i, method in enumerate(METHODS)}
        report['directions'][direction] = item

    np.savez_compressed(output/'fusion-gap-predictions.npz', **sparse)
    report['candidateFile'] = {'file': 'fusion-gap-predictions.npz', 'SHA256': hashlib.sha256((output/'fusion-gap-predictions.npz').read_bytes()).hexdigest(),
                               'layout': 'Per target: original flattened-grid indices and predictions shaped (gap cells, method, FeO/TiO2). Apply only where original channel is missing and outsideDonorTrainingRange is zero. Out-of-range candidates remain unfilled.'}
    fig, axes = plt.subplots(2, 2, figsize=(10, 7), layout='constrained')
    for row, direction in enumerate(('Clementine', 'Kaguya')):
        for ch, channel in enumerate(CHANNELS):
            ax = axes[row, ch]
            for method_index, method in enumerate(METHODS):
                x = np.arange(2)+(method_index-1)*.24
                values = [report['directions'][direction]['holdouts'][kind]['methods'][method]['RMSE'][ch] for kind in ('blocks', 'strips')]
                ax.bar(x, values, width=.23, color=COLOURS[method_index], label=method)
                for xx_, value in zip(x, values):
                    ax.text(xx_, value, f'{value:.2f}', ha='center', va='bottom', fontsize=8)
            ax.set(xticks=[0, 1], xticklabels=['20° blocks', '1° strips'], ylabel='Reconstruction RMSE (wt% points)',
                   title=f'{direction} target scale · {"TiO₂" if ch else "FeO"}')
            ax.margins(y=.2)
            if row == 0 and ch == 0:
                ax.legend(fontsize=8, ncol=3, loc='upper center')
    fig.suptitle('Does joint FeO–TiO₂ prediction improve gap reconstruction?', fontsize=14)
    fig.supxlabel('Buffered spatial holdouts · identical test samples per method · sparse 0.25° point grid\nSource-scale reconstruction, not independent chemistry validation. Chang’e-6 region reserved.', fontsize=9)
    report['figures']['validation'] = save_figure(fig, output, 'fusion-validation')

    fig, axes = plt.subplots(2, 2, figsize=(10.5, 6), layout='constrained')
    for row, direction in enumerate(('Clementine', 'Kaguya')):
        blocks = report['directions'][direction]['holdouts']['blocks']['spatialBlocks']
        for ch in range(2):
            grid = np.full((9, 18), np.nan)
            for block in blocks:
                rms = np.sqrt(np.array(block['squaredErrorSums'])/block['samples'])
                grid[block['id']//18, block['id'] % 18] = 100*(rms[1, ch]-rms[2, ch])/max(rms[1, ch], 1e-6)
            im = axes[row, ch].imshow(grid, origin='lower', extent=(-180, 180, -90, 90), vmin=-50, vmax=50, cmap='RdBu', aspect='auto', interpolation='nearest')
            axes[row, ch].set(ylim=(-65, 65), title=f'{direction} scale · {"TiO₂" if ch else "FeO"}', xlabel='Longitude', ylabel='Latitude')
    fig.colorbar(im, ax=axes, shrink=.85, label='RMSE reduction: Bivariate vs Separate (%)\nBlue: joint better · red: joint worse · saturated at ±50%')
    fig.suptitle('Benefit varies geographically', fontsize=14)
    fig.supxlabel('Out-of-fold errors aggregated in 20° blocks · blank Chang’e-6 block is reserved\nEach point predicts another map; geographic improvement does not establish absolute accuracy.', fontsize=9)
    report['figures']['geography'] = save_figure(fig, output, 'fusion-regional-benefit')

    # Actual known source gap: show how the candidates change only absent cells.
    direction = 'Clementine'
    supported = sparse[direction+'_outsideDonorTrainingRange'] == 0
    candidates = [fields[direction]]+[fill_missing(fields[direction], sparse[direction+'_indices'][supported], sparse[direction+'_predictions'][supported, i]) for i in range(3)]
    region = (yy >= 35) & (yy <= 45) & (xx >= -3) & (xx <= 8)
    rr, cc = np.where(region)
    fig, axes = plt.subplots(2, 4, figsize=(11, 6), layout='constrained')
    for ch, maximum in enumerate((24, 12)):
        cmap = plt.get_cmap('cividis').copy(); cmap.set_bad('#697273')
        for index, (name, field) in enumerate(zip(('Original Clementine', *METHODS), candidates)):
            view = field.reshape(720, 1440, 2)[rr.min():rr.max()+1, cc.min():cc.max()+1, ch]
            im = axes[ch, index].imshow(np.ma.masked_less(view, 0), origin='upper', extent=(-3, 8, 35, 45), vmin=0, vmax=maximum, cmap=cmap, interpolation='nearest', aspect='equal')
            axes[ch, index].set(title=name, xlabel='Longitude')
            if index == 0:
                axes[ch, index].set_ylabel(('FeO' if ch == 0 else 'TiO₂')+' · latitude')
        fig.colorbar(im, ax=axes[ch, :], shrink=.85, label=('FeO' if ch == 0 else 'TiO₂')+' (wt%)')
    fig.suptitle('Candidate fills at an actual Clementine data gap', fontsize=14)
    fig.supxlabel('35–45° N, 3° W–8° E · fixed colour scales · grey = unavailable\nOriginal valid samples retained. Displayed cells are 0.25° point samples, not resolved area averages.', fontsize=9)
    report['figures']['actualGap'] = save_figure(fig, output, 'fusion-gap-example')
    report['generatorSHA256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    report['references'] = {'multivariateFusion': 'https://doi.org/10.3390/rs9020142', 'spatialValidation': 'https://doi.org/10.1111/ecog.02881',
                            'kaguyaLicence': 'https://creativecommons.org/licenses/by/4.0/',
                            'kaguyaAttribution': 'Liang Zhang, Xubing Zhang, Maosheng Yang, Xiao Xiao, Denggao Qiu, Jianguo Yan, Long Xiao and Jun Huang; 2022 datasets / 2023 paper. Changes: sparse sampling, regression predictions and comparison plots.'}
    (output/'fusion-validation.json').write_text(json.dumps(report, indent=2, allow_nan=False)+'\n')
    print(json.dumps({key: {kind: value['methods'] for kind, value in item['holdouts'].items()} for key, item in report['directions'].items()}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('preview', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    run(args.preview, args.output)
