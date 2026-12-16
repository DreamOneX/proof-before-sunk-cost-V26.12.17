from mosaic_paths import artifact, output_path

import json
from pathlib import Path

import numpy as np


TEXT = '0x418b15352d981c01892695aa6d4545b54685cf38d14c'
ADVANCES = {character: 9 for character in '0123456789'} | {
    'a': 8, 'b': 10, 'c': 8, 'd': 10, 'e': 9, 'f': 5, 'x': 8,
}


def main():
    records = json.loads(artifact('mosaic-refined-glyph-records.json').read_text())
    source = np.load(artifact('mosaic-refined-input-rgb.npy')).astype(int)
    glyphs = {}
    for character, samples in records.items():
        if not samples:
            continue
        glyph = np.zeros((27, ADVANCES[character] + 2, 3), dtype=int)
        glyph[:, 1:-1] = 249 - np.max(np.asarray([sample['rgb'] for sample in samples]), axis=0)
        glyphs[character] = glyph
    glyphs['4'][15, 0, 2] = 36
    glyphs['x'][15, -2, 2] = 0
    glyphs['f'][7, -1] = [198, 111, 36]
    glyphs['f'][11, -1] = [111, 36, 0]
    full = np.zeros((27, 628, 3), dtype=int)
    origin = 7
    for character in TEXT:
        full[:, origin - 1:origin + ADVANCES[character] + 1] += glyphs[character]
        origin += ADVANCES[character]
    target = 249 - source[29:56]
    difference = full[:, 5:419] - target[:, 5:419]
    locations = np.argwhere(difference != 0)
    stats = {
        'region': [5, 29, 418, 55],
        'reconstruction_changed_channels': int(np.count_nonzero(difference)),
        'reconstruction_max_abs': int(np.abs(difference).max()),
        'reconstruction_rmse': float(np.sqrt(np.mean(difference ** 2))),
        'difference_samples': [
            {'y': int(row + 29), 'x': int(column + 5), 'channel': int(channel),
             'predicted_deficit': int(full[row, column + 5, channel]),
             'actual_deficit': int(target[row, column + 5, channel])}
            for row, column, channel in locations[:40]
        ],
        'cleaned_repeated_glyph_band_errors': {},
        'isolated_repeated_glyph_consistency': {},
    }
    isolated_samples = {}
    origin = 7
    for index, character in enumerate(TEXT):
        width = ADVANCES[character]
        crop = full[:, origin:origin + width]
        expected = target[:, origin:origin + width]
        errors = (crop - expected).reshape(3, 9, width, 3).sum(axis=(1, 2)) / 81
        stats['cleaned_repeated_glyph_band_errors'].setdefault(character, []).append({
            'index': index, 'origin': origin, 'area_error_div81_rgb': errors.tolist(),
        })
        isolated = target[:, origin:origin + width].copy()
        if index + 1 < len(TEXT) and TEXT[index + 1] == '4':
            isolated[15, -1, 2] -= 36
        if index > 0 and TEXT[index - 1] == 'f':
            isolated[7, 0] -= [198, 111, 36]
            isolated[11, 0] -= [111, 36, 0]
        isolated_samples.setdefault(character, []).append(isolated)
        origin += width
    for character, samples in isolated_samples.items():
        arrays = np.asarray(samples)
        differences = arrays - arrays[0]
        stats['isolated_repeated_glyph_consistency'][character] = {
            'count': len(samples),
            'changed_channels': int(np.count_nonzero(differences)),
            'maximum_channel_difference': int(np.abs(differences).max()),
            'maximum_band_mean_difference': float(np.abs(differences.reshape(len(samples), 3, 9, ADVANCES[character], 3).sum(axis=(2, 3)) / 81).max()),
        }
    output = {
        character: {
            'advance': ADVANCES[character], 'x_offset': -1, 'y_origin': 29,
            'deficit_rgb': glyph.tolist(), 'rgb': (249 - glyph).tolist(),
            'nominal_advance_area_rgb': glyph[:, 1:-1].reshape(3, 9, ADVANCES[character], 3).sum(axis=(1, 2)).tolist(),
            'full_area_rgb': glyph.reshape(3, 9, ADVANCES[character] + 2, 3).sum(axis=(1, 2)).tolist(),
        }
        for character, glyph in glyphs.items()
    }
    output_path('mosaic-refined-glyph-padded.json').write_text(json.dumps(output))
    output_path('mosaic-refined-boundary-stats.json').write_text(json.dumps(stats, indent=2))
    print(json.dumps(stats, indent=2))


if __name__ == '__main__':
    main()
