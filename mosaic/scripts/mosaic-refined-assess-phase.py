from mosaic_paths import artifact, output_path

import json
from pathlib import Path

import numpy as np


glyphs = json.loads(artifact('mosaic-refined-glyph-padded.json').read_text())
target = np.load(artifact('mosaic-refined-target-rgb.npy')).astype(float)
text = 'eb0e576a32c102e4a00d'
canvas = np.zeros((27, 220, 3))
unknown = np.zeros(220, dtype=bool)
position = 10
for character in text:
    if character in glyphs:
        record = glyphs[character]
        pixels = np.asarray(record['deficit_rgb'])
        left = position + record['x_offset']
        canvas[:, left:left + pixels.shape[1]] += pixels
        position += record['advance']
    else:
        unknown[position - 2:position + 11] = True
        position += 9
known_cells = ~unknown[9:190].reshape(-1)[:180].reshape(20, 9).any(axis=1)
for index in range(20):
    if unknown[9 + 9 * index:21 + 9 * index].any():
        known_cells[index] = False
print('known cells', (np.flatnonzero(known_cells) + 1).tolist())


def blocks(image):
    return 249 - image[:, 10:190].reshape(3, 9, 20, 9, 3).mean(axis=(1, 3))


def score(prediction):
    residual = prediction - target
    return {
        'all_known_sse': float(np.sum(residual[:, known_cells] ** 2)),
        'known_without_tail_sse': float(np.sum(residual[:, known_cells & (np.arange(20) < 17)] ** 2)),
        'tail_sse': float(np.sum(residual[:, -3:] ** 2)),
        'prediction': prediction.tolist(),
        'residual': residual.tolist(),
    }


records = {}
for shift in [-2, -1, 0, 1, 2]:
    flattened = canvas.reshape(27, -1)
    shifted = np.zeros_like(flattened)
    if shift > 0:
        shifted[:, :-shift] = flattened[:, shift:]
    elif shift < 0:
        shifted[:, -shift:] = flattened[:, :shift]
    else:
        shifted[:] = flattened
    predicted = blocks(shifted.reshape(canvas.shape))
    for rule in ['none', 'floor', 'round']:
        rounded = predicted if rule == 'none' else np.floor(predicted) if rule == 'floor' else np.rint(predicted)
        name = f'lcd-shift-{shift}-{rule}'
        records[name] = score(rounded)

base = blocks(canvas)
shifted_pixels = np.zeros_like(canvas)
shifted_pixels[:, :-1] = canvas[:, 1:]
next_pixel = blocks(shifted_pixels)
for fraction in [0.25, 1/3, 0.5]:
    predicted = base * (1 - fraction) + next_pixel * fraction
    for rule in ['none', 'floor', 'round']:
        rounded = predicted if rule == 'none' else np.floor(predicted) if rule == 'floor' else np.rint(predicted)
        records[f'linear-shift-{fraction}-{rule}'] = score(rounded)

for name, record in sorted(records.items(), key=lambda item: item[1]['all_known_sse']):
    print(name, {key: round(value, 5) for key, value in record.items() if key.endswith('sse')})
output_path('mosaic-refined-assess-phase-results.json').write_text(json.dumps(records, indent=2))
