from mosaic_paths import artifact, output_path

import json
from pathlib import Path

import numpy as np


padded = json.loads(artifact('mosaic-refined-glyph-padded.json').read_text())
lcd = json.loads(artifact('mosaic-lcd-binary-templates.json').read_text())
letters = list('012345689abcdf')
generator = np.random.default_rng(17313)
exact_glyphs = {}
approximate_glyphs = {}
for letter in letters:
    exact_pixels = np.asarray(padded[letter]['deficit_rgb'], dtype=float)
    exact_glyphs[letter] = exact_pixels.reshape(3, 9, exact_pixels.shape[1], 3).sum(axis=1)
    approximate_pixels = 249 - np.asarray(lcd[letter], dtype=float)
    approximate_columns = approximate_pixels.reshape(3, 9, approximate_pixels.shape[1], 3).sum(axis=1)
    approximate_glyphs[letter] = np.pad(approximate_columns, ((0, 0), (1, 1), (0, 0)))


def reduce_blocks(canvas, phase):
    shifted = canvas * (1 - phase)
    shifted[:, :, :-1] += phase * canvas[:, :, 1:]
    return 249 - shifted[:, :, 18:234].reshape(-1, 3, 24, 9, 3).sum(axis=3) / 81


records = []
for heldout in letters:
    samples = 256
    texts = generator.choice(letters, size=(samples, 20))
    texts[:, 8] = heldout
    exact = np.zeros((samples, 3, 252, 3))
    approximate = np.zeros_like(exact)
    affected = np.zeros((samples, 252), dtype=bool)
    for sample_index, text in enumerate(texts):
        position = 27
        for letter in text:
            actual = exact_glyphs[letter]
            predicted = approximate_glyphs[letter] if letter == heldout else actual
            left = position - 1
            exact[sample_index, :, left:left + actual.shape[1]] += actual
            approximate[sample_index, :, left:left + predicted.shape[1]] += predicted
            if letter == heldout:
                affected[sample_index, left - 1:left + actual.shape[1]] = True
            position += padded[letter]['advance']
    affected_cells = affected[:, 18:234].reshape(samples, 24, 9).any(axis=2)
    for phase in [0, 0.25]:
        actual = reduce_blocks(exact, phase)
        predicted = reduce_blocks(approximate, phase)
        for rounding in ['floor', 'round']:
            offset = 0 if rounding == 'floor' else 0.5
            residual = np.floor(predicted + offset + 1e-9) - np.floor(actual + offset + 1e-9)
            flattened = residual.transpose(0, 2, 1, 3)[affected_cells]
            achromatic = flattened.mean(axis=2)
            chroma = flattened - achromatic[:, :, None]
            covariance = np.cov(flattened.reshape(-1, 3), rowvar=False)
            deviations = np.sqrt(np.diag(covariance))
            scale = deviations[:, None] * deviations[None, :]
            correlation = np.divide(covariance, scale, out=np.zeros_like(covariance), where=scale > 0)
            band_records = []
            for band in range(3):
                band_values = flattened[:, band]
                band_records.append({
                    'achromatic_rms': float(np.sqrt(np.mean(achromatic[:, band] ** 2))),
                    'chroma_rms_per_channel': float(np.sqrt(np.mean(chroma[:, band] ** 2))),
                    'rgb_absolute_q95': float(np.quantile(np.abs(band_values), 0.95)),
                    'rgb_absolute_max': float(np.abs(band_values).max()),
                    'y_absolute_q95': float(np.quantile(np.abs(achromatic[:, band]), 0.95)),
                    'y_absolute_max': float(np.abs(achromatic[:, band]).max()),
                    'within_1_96sigma_fraction': {
                        str(sigma): float(np.mean(np.abs(achromatic[:, band]) <= 1.96 * sigma))
                        for sigma in [1.5, 2.5, 3.5]
                    },
                })
            records.append({
                'heldout': heldout, 'phase': phase, 'rounding': rounding,
                'affected_cell_count': int(affected_cells.sum()),
                'band_metrics': band_records,
                'rgb_covariance': covariance.tolist(),
                'rgb_correlation': correlation.tolist(),
            })

output_path('mosaic-refined-assess-holdout-results.json').write_text(json.dumps(records, indent=2))
for record in records:
    if record['phase'] == 0 and record['rounding'] == 'floor':
        metrics = record['band_metrics'][1]
        print(record['heldout'], 'Y-rms', round(metrics['achromatic_rms'], 3),
              'Y95', round(metrics['y_absolute_q95'], 3), 'Ymax', round(metrics['y_absolute_max'], 3),
              'C-rms', round(metrics['chroma_rms_per_channel'], 3),
              'coverage', {key: round(value, 3) for key, value in metrics['within_1_96sigma_fraction'].items()})
