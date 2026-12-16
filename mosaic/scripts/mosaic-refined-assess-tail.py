from mosaic_paths import artifact, output_path

import json
import itertools
from pathlib import Path

import numpy as np


glyphs = json.loads(artifact('mosaic-refined-glyph-padded.json').read_text())
target = np.load(artifact('mosaic-refined-target-rgb.npy')).astype(float)


def canvas_for(text, start):
    canvas = np.zeros((27, 220, 3))
    position = 10 + start
    for character in text:
        if character in glyphs:
            record = glyphs[character]
            pixels = np.asarray(record['deficit_rgb'])
            left = position + record['x_offset']
            canvas[:, left:left + pixels.shape[1]] += pixels
            position += record['advance']
        else:
            position += 9
    return canvas[:, 10:], position - 10


def predicted_blocks(canvas, denominator=81, last_width=9):
    means = 249 - canvas[:, :180].reshape(3, 9, 20, 9, 3).mean(axis=(1, 3))
    if last_width != 9:
        means[:, -1] = 249 - canvas[:, 171:171 + last_width].reshape(3, 9, last_width, 3).sum(axis=(1, 2)) / (9 * last_width)
    return means


records = []
for original in ['eb0e576a32c102e4a00d', 'ab0e576e32c102e4a00d']:
    for offset in [-1, 0, 1]:
        for ending in ['0', '6', '8', '9', 'b', 'd']:
            text = original[:-1] + ending
            canvas, endpoint = canvas_for(text, offset)
            for width in [7, 8, 9, 10]:
                values = predicted_blocks(canvas, last_width=width)
                residual = values[:, -3:] - target[:, -3:]
                score = float(np.sum(residual ** 2))
                record = {
                    'text': text, 'origin': 423 + offset, 'last_width': width,
                    'endpoint': 423 + endpoint, 'tail_sse': score,
                    'predicted_tail': np.round(values[:, -3:], 4).tolist(),
                    'residual_tail': np.round(residual, 4).tolist(),
                }
                records.append(record)
records.sort(key=lambda record: record['tail_sse'])
print('best tail candidates including hypothetical edge width')
for record in records[:12]:
    print(record)
print('original normal9 model at origin423')
for record in records:
    if record['text'] == 'eb0e576a32c102e4a00d' and record['origin'] == 423 and record['last_width'] == 9:
        print(record)
output_path('mosaic-refined-assess-tail-results.json').write_text(json.dumps(records, indent=2))
joint_records = []
for offset in [-1, 0, 1]:
    for ending_tuple in itertools.product('069', '069', '0689bd'):
        ending = ''.join(ending_tuple)
        canvas, endpoint = canvas_for('eb0e576a32c102e4a' + ending, offset)
        values = predicted_blocks(canvas)
        for rounding in ['none', 'floor', 'round']:
            rounded = values if rounding == 'none' else np.floor(values) if rounding == 'floor' else np.rint(values)
            residual = rounded[:, -3:] - target[:, -3:]
            joint_records.append({
                'ending': ending, 'origin': 423 + offset, 'rounding': rounding,
                'sse': float(np.sum(residual ** 2)),
                'predicted': np.round(rounded[:, -3:], 5).tolist(),
                'residual': np.round(residual, 5).tolist(),
            })
joint_records.sort(key=lambda record: record['sse'])
print('joint last3 best')
for record in joint_records[:15]:
    print(record)
output_path('mosaic-refined-assess-tail-joint-results.json').write_text(json.dumps(joint_records, indent=2))
