from mosaic_paths import artifact, output_path

import json
from pathlib import Path

import numpy as np


glyphs = json.loads(artifact('mosaic-refined-glyph-rgb.json').read_text())
statistics = json.loads(artifact('mosaic-refined-inverse-stats.json').read_text())
target = np.load(artifact('mosaic-refined-target-rgb.npy'))
print('target shape', target.shape)
print('glyph consistency', statistics['glyph_consistency'])
print('repeat samples identical:', all(record['all_identical'] for record in statistics['glyph_consistency'].values()))


def averaged_glyph(character, phase):
    glyph = 249 - np.asarray(glyphs[character], dtype=float)
    canvas = np.zeros((27, 27, 3))
    canvas[:, phase:phase + glyph.shape[1]] = glyph
    return canvas.reshape(3, 9, 3, 9, 3).mean(axis=(1, 3))


summary = {}
for first, second in [('b', 'd'), ('0', '6'), ('0', '9'), ('6', '9')]:
    records = []
    for phase in range(9):
        expected_first = averaged_glyph(first, phase)
        expected_second = averaged_glyph(second, phase)
        difference = expected_first - expected_second
        rgb_squared = float(np.sum(difference ** 2))
        achromatic_squared = float(3 * np.sum(difference.mean(axis=2) ** 2))
        chromatic_squared = max(0.0, rgb_squared - achromatic_squared)
        changed_rounded_channels = int(np.count_nonzero(np.rint(249 - expected_first) != np.rint(249 - expected_second)))
        records.append({
            'phase': phase,
            'rgb_distance': float(np.sqrt(rgb_squared)),
            'achromatic_distance': float(np.sqrt(achromatic_squared)),
            'chromatic_distance': float(np.sqrt(chromatic_squared)),
            'chromatic_fraction': chromatic_squared / rgb_squared if rgb_squared else 0.0,
            'changed_rounded_channels': changed_rounded_channels,
            'difference_rgb': np.round(difference, 6).tolist(),
        })
    summary[first + '/' + second] = records
    print(first + '/' + second, [
        [record['phase'], round(record['rgb_distance'], 3), round(record['chromatic_distance'], 3),
         round(record['chromatic_fraction'], 3), record['changed_rounded_channels']]
        for record in records
    ])
print('aligned individual glyph band rgb deficit means')
for character in ['a', 'b', 'd', '0', '6', '9']:
    glyph = 249 - np.asarray(glyphs[character], dtype=float)
    sums = glyph.reshape(3, 9, -1, 3).sum(axis=(1, 2)) / 81
    print(character, np.round(sums, 4).tolist())
output_path('mosaic-refined-assess-rgb-separation.json').write_text(json.dumps(summary, indent=2))
