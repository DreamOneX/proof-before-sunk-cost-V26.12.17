from mosaic_paths import output_path, source

import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.linalg import solve_banded
from scipy.sparse import csr_matrix


SOURCE = source('original-1000x152.png')
LEVELS = np.asarray([0, 51, 97, 138, 177, 213, 249], dtype=float)
TEXT = '0x418b15352d981c01892695aa6d4545b54685cf38d14c'
ADVANCES = {character: 9 for character in '0123456789'} | {
    'a': 8, 'b': 10, 'c': 8, 'd': 10, 'e': 9, 'f': 5, 'x': 8,
}


def interpolation_matrix(input_size, output_size):
    coordinates = (np.arange(output_size) + 0.5) * input_size / output_size - 0.5
    lower = np.floor(coordinates).astype(int)
    fraction = coordinates - lower
    rows = np.repeat(np.arange(output_size), 2)
    columns = np.stack([lower, lower + 1], axis=1).clip(0, input_size - 1).ravel()
    weights = np.stack([1 - fraction, fraction], axis=1).ravel()
    return csr_matrix((weights, (rows, columns)), shape=(output_size, input_size))


def inverse_axis(matrix, values):
    normal = (matrix.T @ matrix).toarray()
    banded = np.zeros((3, normal.shape[0]))
    banded[0, 1:] = np.diag(normal, 1)
    banded[1] = np.diag(normal)
    banded[2, :-1] = np.diag(normal, -1)
    return solve_banded((1, 1), banded, matrix.T @ values)


def replay(horizontal, vertical, image, intermediate_round=False):
    values = vertical @ image.reshape(95, 628 * 3)
    if intermediate_round:
        values = np.rint(values)
    values = values.reshape(152, 628, 3)
    values = (horizontal @ values.transpose(1, 0, 2).reshape(628, 152 * 3)).reshape(1000, 152, 3).transpose(1, 0, 2)
    return np.rint(values).clip(0, 255).astype(np.uint8)


def describe_error(actual, predicted):
    error = actual.astype(float) - predicted.astype(float)
    return {
        'rmse': float(np.sqrt(np.mean(error ** 2))),
        'maximum_absolute_error': float(np.abs(error).max()),
        'exact_rgb_fraction': float(np.all(error == 0, axis=2).mean()),
        'within_one_rgb_fraction': float(np.all(np.abs(error) <= 1, axis=2).mean()),
    }


def main():
    image = np.asarray(Image.open(SOURCE).convert('RGB'), dtype=float)
    horizontal = interpolation_matrix(628, 1000)
    vertical = interpolation_matrix(95, 152)
    intermediate = inverse_axis(vertical, image.reshape(152, 1000 * 3)).reshape(95, 1000, 3)
    reconstructed = inverse_axis(horizontal, intermediate.transpose(1, 0, 2).reshape(1000, 95 * 3))
    reconstructed = reconstructed.reshape(628, 95, 3).transpose(1, 0, 2)
    nearest = np.argmin(np.abs(reconstructed[:, :, :, None] - LEVELS), axis=3)
    quantized = LEVELS[nearest].astype(np.uint8)
    np.save(output_path('mosaic-refined-input-float.npy'), reconstructed)
    np.save(output_path('mosaic-refined-input-rgb.npy'), quantized)
    Image.fromarray(quantized).save(output_path('mosaic-refined-input-rgb.png'))
    predicted = replay(horizontal, vertical, quantized)
    Image.fromarray(predicted).save(output_path('mosaic-refined-replay.png'))
    target_region = image[47:88, 44:658]
    source_region = reconstructed[29:56, 27:414]
    quantized_region = quantized[29:56, 27:414]
    stats = {
        'source': str(SOURCE),
        'source_sha256': hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        'verification_region': [44, 47, 657, 87],
        'single_round_replay': describe_error(target_region, predicted[47:88, 44:658]),
        'sequential_round_replay': describe_error(target_region, replay(horizontal, vertical, quantized, True)[47:88, 44:658]),
        'inverse_to_seven_levels_rmse': float(np.sqrt(np.mean((source_region - quantized_region) ** 2))),
        'inverse_to_seven_levels_max_abs': float(np.abs(source_region - quantized_region).max()),
    }
    records = {character: [] for character in '0123456789abcdefx'}
    origin = 7
    for index, character in enumerate(TEXT):
        width = ADVANCES[character]
        pixels = quantized[29:56, origin:origin + width]
        records[character].append({
            'index': index, 'origin': origin, 'width': width,
            'rgb': pixels.tolist(),
            'deficit_rgb': (249 - pixels.astype(int)).tolist(),
            'area_rgb': (249 - pixels.astype(int)).reshape(3, 9, width, 3).sum(axis=(1, 2)).tolist(),
        })
        origin += width
    stats['prefix_end'] = origin
    consistency = {}
    representative = {}
    for character, samples in records.items():
        if not samples:
            continue
        pixels = np.asarray([record['rgb'] for record in samples])
        consistency[character] = {
            'count': len(samples),
            'all_identical': bool(np.all(pixels == pixels[0])),
            'changed_channels': int(np.count_nonzero(pixels != pixels[0])),
            'maximum_rgb_difference': int(np.max(np.abs(pixels.astype(int) - pixels[0].astype(int)))),
        }
        voted = np.stack([(pixels == level).sum(axis=0) for level in LEVELS])
        representative[character] = LEVELS[np.argmax(voted, axis=0)].astype(int).tolist()
    stats['glyph_consistency'] = consistency
    previous = np.asarray(Image.open(source('legacy-628x95.png')).convert('RGB'))
    stats['old_628_vs_refined_seven_level_prefix'] = describe_error(previous[29:56, 27:414], quantized_region)
    output_path('mosaic-refined-inverse-stats.json').write_text(json.dumps(stats, indent=2))
    output_path('mosaic-refined-glyph-records.json').write_text(json.dumps(records))
    output_path('mosaic-refined-glyph-rgb.json').write_text(json.dumps(representative))
    print(json.dumps(stats, indent=2))


if __name__ == '__main__':
    main()
