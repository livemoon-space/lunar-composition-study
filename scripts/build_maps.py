#!/usr/bin/env python3
"""Export current Atlas chemistry maps without terrain or illumination effects.

Boundary: presentation only. Native means are immutable. The optional fallback
is the archived coarse prediction, never an inferred fine-resolution estimate.
All display sampling is nearest-cell; RGB images are not numerical products.
"""
import argparse
import hashlib
import json
from pathlib import Path
import zlib

import numpy as np
from PIL import Image
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, Patch

ROOT = Path(__file__).resolve().parents[1]
MISSING = 65535
GRAY = np.array([218, 222, 222], dtype=np.uint8)
RAMP_HEX = [0x00224e, 0x002e6c, 0x1e3a6f, 0x35456c, 0x47516c, 0x575d6d,
            0x666970, 0x757575, 0x848279, 0x948e77, 0xa59c74, 0xb7a96e,
            0xc8b866, 0xdbc75a, 0xeed649, 0xfee838]
BIV_HEX = [0xe8e8e8, 0xace4e4, 0x5ac8c8, 0xdfb0d6, 0xa5add3, 0x5698b9,
           0xbe64ac, 0x8c62aa, 0x3b4994]


def rgb(hexes):
    return np.array([[(v >> 16) & 255, (v >> 8) & 255, v & 255] for v in hexes], dtype=np.uint8)


RAMP = rgb(RAMP_HEX)
BIV_ANCHORS = rgb(BIV_HEX).reshape(3, 3, 3)
ORIGINS = np.vstack([GRAY, rgb([0x87a7b6, 0xe7ba62, 0xbb828b])])


def bivariate_palette():
    result = np.empty((5, 5, 3), dtype=np.uint8)
    for row in range(5):
        for col in range(5):
            x, y = col / 2, row / 2
            i, j = min(1, int(x)), min(1, int(y))
            u, v = x-i, y-j
            result[row, col] = np.floor((1-v)*((1-u)*BIV_ANCHORS[j, i]+u*BIV_ANCHORS[j, i+1])
                                       +v*((1-u)*BIV_ANCHORS[j+1, i]+u*BIV_ANCHORS[j+1, i+1])+.5)
    return result


BIV = bivariate_palette()


def scalar_rgb(values, channel):
    """App palette: enhanced FeO wt% spacing, uniform TiO2 spacing."""
    x = values.astype(float)/100
    p = np.interp(x, [0, 8, 12, 14, 16, 18, 20, 24], [0, .13, .22, .34, .50, .70, .90, 1]) if channel == 0 else np.clip(x/12, 0, 1)
    x = p*15
    lo = np.minimum(np.floor(x).astype(int), 14)
    f = (x-lo)[..., None]
    colour = np.floor((1-f)*RAMP[lo]+f*RAMP[lo+1]+.5).astype(np.uint8)
    colour[values == MISSING] = GRAY
    return colour


def joint_origin(quality):
    return np.where((quality == 3).any(-1), 3,
                    np.where((quality == 0).any(-1), 0,
                             np.where((quality == 2).any(-1), 2, 1))).astype(np.uint8)


def colourise(values, quality, mode):
    if mode == 'feo':
        return scalar_rgb(values[..., 0], 0)
    if mode == 'tio2':
        return scalar_rgb(values[..., 1], 1)
    if mode == 'provenance':
        return ORIGINS[joint_origin(quality)]
    fe = np.searchsorted([800, 1600, 1800, 2000], values[..., 0], side='right')
    ti = np.searchsorted([100, 300, 600, 900], values[..., 1], side='right')
    out = BIV[ti, fe].copy()
    out[(values == MISSING).any(-1)] = GRAY
    return out


def add_fallback(values, field, quality, first_row, height):
    """Only missing fine channels receive a containing coarse model cell."""
    result = values.copy()
    origin = np.where(result == MISSING, 0, 1).astype(np.uint8)
    width = values.shape[1]
    lat = 90-(np.arange(first_row, first_row+len(values))+.5)*180/height
    yy = np.minimum(719, np.floor((90-lat)*4).astype(int))
    xx = np.minimum(1439, np.floor((np.arange(width)+.5)*1440/width).astype(int))
    v = field[yy[:, None], xx[None, :]]
    q = quality[yy[:, None], xx[None, :]]
    missing = result == MISSING
    domain = (np.abs(lat) < 65)[:, None, None]
    fill = missing & domain & (q == 2) & np.isfinite(v) & (v >= 0) & (v <= 100)
    rounded = np.floor(v.astype(np.float32)*np.float32(100)+np.float32(.5))
    result[fill] = rounded[fill].astype(np.uint16)
    origin[fill] = 2
    origin[missing & domain & (q == 3)] = 3
    return result, origin


def decode_native(native, work):
    raw_manifest = (native/'manifest.json').read_bytes()
    expected = (ROOT/'data/native-manifest.json').read_bytes()
    if raw_manifest != expected:
        raise ValueError('Native manifest does not match the pinned release')
    meta = json.loads(raw_manifest)
    h, w = meta['height'], meta['width']
    output = np.memmap(work/'native.u16', mode='w+', dtype='<u2', shape=(h, w, 2))
    count = 0
    tile, halo = meta['tileSize'], meta['halo']
    side = tile+2*halo
    for name, record in meta['files'].items():
        if not name.startswith('3/'):
            continue
        content = (native/name).read_bytes()
        if len(content) != record['bytes'] or hashlib.sha256(content).hexdigest() != record['SHA256']:
            raise ValueError('Tile verification failed: '+name)
        raw = zlib.decompress(content)
        if len(raw) != side*side*2*3:
            raise ValueError('Unexpected tile length: '+name)
        a = np.frombuffer(raw, dtype='<u2', count=side*side*2).reshape(side, side, 2)
        x, y = map(int, Path(name).stem.split('-'))
        output[y*tile:(y+1)*tile, x*tile:(x+1)*tile] = a[halo:-halo, halo:-halo]
        count += 1
    if count != (w//tile)*(h//tile):
        raise ValueError('Incomplete finest level')
    output.flush()
    print(f'Verified and decoded {count} finest-level tiles', flush=True)
    return output


def orthographic_coordinates(size, centre):
    v = 2*(np.arange(size)+.5)/size-1
    x, y = np.meshgrid(v, -v)
    inside = x*x+y*y <= 1
    z = np.sqrt(np.maximum(0, 1-x*x-y*y))
    lon = (centre+np.degrees(np.arctan2(x, z))+180) % 360-180
    lat = np.degrees(np.arcsin(np.clip(y, -1, 1)))
    return lon, lat, inside


def globe(ax, raster, centre):
    lon, lat, inside = orthographic_coordinates(1200, centre)
    h, w = raster.shape[:2]
    ix = np.minimum(w-1, np.floor((lon+180)*w/360).astype(int))
    iy = np.minimum(h-1, np.floor((90-lat)*h/180).astype(int))
    rgba = np.empty((*lon.shape, 4), dtype=np.uint8)
    rgba[..., :3] = raster[iy, ix]
    rgba[..., 3] = inside*255
    ax.imshow(rgba, extent=(-1, 1, -1, 1), interpolation='nearest')
    t = np.linspace(-90, 90, 721)
    for meridian in np.arange(centre-60, centre+90, 30):
        d = np.radians(meridian-centre)
        ax.plot(np.cos(np.radians(t))*np.sin(d), np.sin(np.radians(t)), color='#48565b', alpha=.28, lw=.35)
    for parallel in np.arange(-60, 90, 30):
        ax.plot(np.cos(np.radians(parallel))*np.sin(np.radians(t)), np.full_like(t, np.sin(np.radians(parallel))), color='#48565b', alpha=.28, lw=.35)
    ax.add_patch(Circle((0, 0), 1, fill=False, edgecolor='#59666b', lw=.6))
    ax.set(xlim=(-1.03, 1.03), ylim=(-1.03, 1.03), aspect='equal')
    ax.axis('off')


def legend(fig, mode):
    if mode in ('feo', 'tio2'):
        ax = fig.add_axes([.35, .705, .30, .021])
        maximum = 24 if mode == 'feo' else 12
        ticks = [0, 8, 12, 14, 16, 18, 20, 24] if mode == 'feo' else [0, 3, 6, 9, 12]
        positions = np.interp(ticks, [0, 8, 12, 14, 16, 18, 20, 24], [0, .13, .22, .34, .5, .7, .9, 1]) if mode == 'feo' else np.array(ticks)/12
        # The axis is colour position, not uniformly spaced wt%. Invert the
        # enhanced transfer before rendering so labels identify actual colours.
        grid = (100*np.interp(np.linspace(0, 1, 2048), positions, ticks))[None, :]
        ax.imshow(scalar_rgb(grid, 0 if mode == 'feo' else 1), extent=(0, 1, 0, 1), aspect='auto')
        ax.set(xticks=positions, xticklabels=ticks, yticks=[])
        ax.tick_params(labelsize=8, length=3)
        ax.set_xlabel(('FeO' if mode == 'feo' else 'TiO₂')+' abundance (wt%)', fontsize=9)
        fig.text(.5, .648, 'Ends saturate at the displayed limits; grey = no estimate.', ha='center', fontsize=8, color='#46525a')
    elif mode == 'bivariate':
        ax = fig.add_axes([.427, .745, .146, .175])
        ax.imshow(BIV, origin='lower', extent=(0, 5, 0, 5), interpolation='nearest')
        ax.set(xticks=np.arange(6), xticklabels=['0', '8', '16', '18', '20', '100'],
               yticks=np.arange(6), yticklabels=['0', '1', '3', '6', '9', '100'])
        ax.tick_params(labelsize=7, length=2)
        ax.set_xlabel('FeO (wt%)', fontsize=9)
        ax.set_ylabel('TiO₂ (wt%)', fontsize=9)
        fig.text(.5, .663, '25 classes; numerical intervals have unequal widths.\nValues on a boundary enter the higher class. Grey = either channel unavailable.', ha='center', fontsize=8, color='#46525a')
    else:
        ax = fig.add_axes([.337, .70, .326, .19]); ax.axis('off')
        handles = [Patch(facecolor=c/255, edgecolor='none') for c in ORIGINS]
        ax.legend(handles, ['Unavailable / outside source latitude', 'Both channels from original source', 'At least one channel reconstructed', 'At least one donor out of training range'], loc='center', frameon=False, fontsize=9, handlelength=1.4, labelspacing=1.2)
        fig.text(.5, .648, 'Joint origin uses the more restrictive channel status.\nIndividual FeO and TiO₂ origins can differ.', ha='center', fontsize=8, color='#46525a')


def plate(raster, mode, output):
    title = {'feo': 'Iron oxide abundance', 'tio2': 'Titanium dioxide abundance',
             'bivariate': 'Iron × titanium abundance', 'provenance': 'Composition data provenance'}[mode]
    fig = plt.figure(figsize=(15, 11), facecolor='white')
    fig.text(.055, .965, title.upper(), fontsize=20, weight='bold', color='#172c38')
    fig.text(.055, .936, 'Lunar composition study  /  Clementine reference scale  /  Atlas snapshot: 30 October 2026', fontsize=10, color='#46525a')
    for box, centre, name in [([.045, .61, .285, .295], 0, 'Near side · centred on 0° E'), ([.67, .61, .285, .295], 180, 'Far side · centred on 180° E')]:
        ax = fig.add_axes(box); globe(ax, raster, centre)
        ax.text(.5, -.045, name, transform=ax.transAxes, ha='center', fontsize=10, color='#172c38')
    legend(fig, mode)
    ax = fig.add_axes([.055, .165, .89, .405])
    # A fixed nearest-cell overview is used for the plate only. The standalone
    # PNG retains every finest-grid cell; no RGB interpolation creates values.
    ax.imshow(raster[::2, ::2], origin='upper', extent=(-180, 180, -90, 90), interpolation='nearest', aspect='auto')
    ax.set(xticks=np.arange(-180, 181, 30), yticks=np.arange(-90, 91, 30), xlabel='East-positive longitude (°)', ylabel='Latitude (°)')
    ax.grid(color='#45545a', alpha=.3, lw=.4)
    ax.tick_params(labelsize=9)
    ax.set_title('Equirectangular projection · north up · 1737.4 km reference sphere', fontsize=10, pad=10, color='#46525a')
    for spine in ax.spines.values(): spine.set_color('#647278')
    fig.text(.055, .095, 'SOURCE ESTIMATES  0.89 km grid at the equator; ≥90% valid area per channel; source latitude ±70°.\nRECONSTRUCTION  Optional 0.25° study predictions (~7.6 km at equator), reused only in missing channels within ±65°.', fontsize=9, linespacing=1.6, color='#263c48')
    fig.text(.055, .046, 'No illumination, hillshade, contours or invented polar coverage. Grid spacing is not chemical accuracy.\nSources: Clementine / Lucey et al. (2000); Kaguya MI / Zhang et al. (2023), CC BY 4.0; LROC WAC / Sato et al. (2017).', fontsize=8, linespacing=1.5, color='#46525a')
    fig.text(.945, .026, 'LiveMoon  ·  science@livemoon.space  ·  preliminary research', ha='right', fontsize=8, color='#46525a')
    fig.savefig(output/f'{mode}-plate.png', dpi=200)
    fig.savefig(output/f'{mode}-plate.pdf', dpi=240, metadata={'Title': title, 'Author': 'LiveMoon'})
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--native', type=Path, required=True, help='External pinned AtlasAbundanceNative folder')
    parser.add_argument('--work', type=Path, default=ROOT/'work/maps')
    parser.add_argument('--output', type=Path, default=ROOT/'maps')
    args = parser.parse_args()
    args.work.mkdir(parents=True, exist_ok=True); args.output.mkdir(parents=True, exist_ok=True)
    native = decode_native(args.native, args.work)
    h, w = native.shape[:2]
    with np.load(ROOT/'data/study.npz') as study:
        field, quality = study['clementine_filled'], study['clementine_quality']
    totals = np.zeros((2, 4), dtype=np.float64)
    joint_totals = np.zeros(4, dtype=np.float64)
    denominator = 0.
    for mode in ('feo', 'tio2', 'bivariate', 'provenance'):
        raster = np.memmap(args.work/f'{mode}.rgb', mode='w+', dtype='u1', shape=(h, w, 3))
        for start in range(0, h, 128):
            values, q = add_fallback(native[start:start+128], field, quality, start, h)
            raster[start:start+len(values)] = colourise(values, q, mode)
            if mode == 'feo':
                north = 90-np.arange(start, start+len(values))*180/h
                south = north-180/h
                # Exact intersection with the ±65° benchmark domain.
                weights = np.maximum(0, np.sin(np.radians(np.minimum(north, 65)))-np.sin(np.radians(np.maximum(south, -65))))
                denominator += weights.sum()*w
                for k in range(4):
                    for ch in range(2):
                        totals[ch, k] += np.sum((q[..., ch] == k).sum(1)*weights)
                    joint_totals[k] += np.sum((joint_origin(q) == k).sum(1)*weights)
        raster.flush()
        if mode != 'provenance':
            Image.fromarray(np.asarray(raster)).save(args.output/f'{mode}-equirectangular.png', optimize=False)
        plate(raster, mode, args.output)
        print(f'Exported {mode}', flush=True)
        del raster
    summary = {'nativeManifestSHA256': hashlib.sha256((ROOT/'data/native-manifest.json').read_bytes()).hexdigest(),
               'shape': [h, w], 'fallback': 'Archived Clementine-scale 0.25-degree predictions; nearest containing cell; missing native channels only.',
               'display': {'FeO': 'enhanced monotonic Cividis; 0–24 wt%', 'TiO2': 'uniform Cividis; 0–12 wt%', 'bivariate': '5 by 5; FeO 8,16,18,20; TiO2 1,3,6,9 wt%; upper bin at equality'},
               'coverage': {'domain': 'Exact spherical area within 65S–65N on the current fine grid; descriptive, not validation.',
                            'order': ['unavailable', 'original', 'modelled', 'out-of-training-range'],
                            'FeO': (totals[0]/denominator).tolist(), 'TiO2': (totals[1]/denominator).tolist(),
                            'joint': (joint_totals/denominator).tolist()},
               'generatorSHA256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    (args.output/'map-metadata.json').write_text(json.dumps(summary, indent=2)+'\n')


if __name__ == '__main__':
    main()
