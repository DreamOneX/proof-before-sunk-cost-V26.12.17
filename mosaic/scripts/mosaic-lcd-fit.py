from mosaic_paths import artifact, output_path

import json
import subprocess
from pathlib import Path

import numpy as np
from scipy.ndimage import shift

glyphs = {character: np.asarray(pixels, dtype=float) for character, pixels in json.loads(artifact('mosaic-refined-glyph-rgb.json').read_text()).items() if character != 'x'}
widths = {character: 9 for character in '0123456789'} | {'a': 8, 'b': 10, 'c': 8, 'd': 10, 'e': 9, 'f': 5}
ranked = []
for version in [35, 38, 40]:
    for mode in range(4):
        rendered = json.loads(subprocess.check_output([str(artifact('mosaic-lcd-render')), str(version), str(mode)]))
        for baseline in range(17, 23):
            for displacement in range(-3, 4):
                predictions = {}
                for character, record in rendered.items():
                    canvas = np.zeros((27, 54))
                    pixels = np.asarray(record['pixels'], dtype=float)
                    left = 9 + record['left'] * 3 + displacement
                    top = baseline - record['top']
                    canvas[top:top + pixels.shape[0], left:left + pixels.shape[1]] = pixels
                    predictions[character] = canvas[:, 9:9+3*widths[character]].reshape(27, widths[character], 3) / 255
                for gamma in [0.7, 0.85, 1.0, 1.15, 1.3, 1.5, 1.8]:
                    predicted = {character: 249 * (1 - pixels ** gamma) for character, pixels in predictions.items()}
                    rmse = np.sqrt(np.mean([np.mean((predicted[character] - target) ** 2) for character, target in glyphs.items()]))
                    ranked.append((float(rmse), version, mode, baseline, displacement, gamma, predicted))
ranked.sort(key=lambda record: record[0])
for record in ranked[:20]:
    print(record[:6])
output_path('mosaic-lcd-templates.json').write_text(json.dumps({character: pixels.tolist() for character, pixels in ranked[0][6].items()}))
output_path('mosaic-lcd-ranking.json').write_text(json.dumps([record[:6] for record in ranked[:100]], indent=2))
for character, target in glyphs.items():
    predicted = ranked[0][6][character]
    print(character, float(np.sqrt(np.mean((predicted-target)**2))), 'bands', (249-predicted).reshape(3,9,-1,3).sum(axis=(1,2)).tolist(), 'target', (249-target).reshape(3,9,-1,3).sum(axis=(1,2)).tolist())
