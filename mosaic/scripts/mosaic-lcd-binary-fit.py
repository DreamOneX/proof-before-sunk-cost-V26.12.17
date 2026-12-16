from mosaic_paths import artifact, output_path

import json
import subprocess
from pathlib import Path

import numpy as np
from scipy.ndimage import convolve1d

glyphs = {character: np.asarray(pixels, dtype=float) for character, pixels in json.loads(artifact('mosaic-refined-glyph-rgb.json').read_text()).items() if character != 'x'}
widths = {character: 9 for character in '0123456789'} | {'a': 8, 'b': 10, 'c': 8, 'd': 10, 'e': 9, 'f': 5}
levels = np.array([249, 213, 177, 138, 97, 51, 0])
ranked = []
for version in [35, 38, 40]:
    for variant in [(mode, ratio, rounded) for mode in range(4, 10) for ratio in [0.96, 0.98, 1.0, 1.02, 1.04] for rounded in [False, True]]:
        mode, ratio, rounded = variant
        rendered = json.loads(subprocess.check_output([str(artifact('mosaic-lcd-render')), str(version), str(mode), str(ratio)] + (['rounded'] if rounded else [])))
        for baseline in range(18, 21):
            for displacement in range(-5, 6):
                predictions = {}
                for character, record in rendered.items():
                    canvas = np.zeros((27, 120))
                    pixels = np.asarray(record['pixels'], dtype=float) / 255
                    left = 18 + record['left'] + displacement
                    top = baseline - record['top']
                    canvas[top:top + pixels.shape[0], left:left + pixels.shape[1]] = pixels
                    coverage = convolve1d(canvas, np.ones(6), axis=1, mode='constant')
                    samples = coverage[:,18:18+6*widths[character]:2].reshape(27, widths[character], 3).astype(int)
                    predictions[character] = levels[samples]
                rmse = np.sqrt(np.mean([np.mean((predictions[character] - target) ** 2) for character, target in glyphs.items()]))
                ranked.append((float(rmse), version, mode, baseline, displacement, predictions, ratio, rounded))
ranked.sort(key=lambda record: record[0])
for record in ranked[:20]:
    print(record[:5] + record[6:])
output_path('mosaic-lcd-binary-templates.json').write_text(json.dumps({character: pixels.tolist() for character, pixels in ranked[0][5].items()}))
output_path('mosaic-lcd-binary-ranking.json').write_text(json.dumps([record[:5] + record[6:] for record in ranked[:100]], indent=2))
for character, target in glyphs.items():
    predicted = ranked[0][5][character]
    print(character, float(np.sqrt(np.mean((predicted-target)**2))), 'bands', (249-predicted).reshape(3,9,-1,3).sum(axis=(1,2)).tolist(), 'target', (249-target).reshape(3,9,-1,3).sum(axis=(1,2)).tolist())
