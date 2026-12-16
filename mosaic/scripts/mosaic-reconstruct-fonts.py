from mosaic_paths import output_path, source

import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import shift


SOURCE = source('legacy-glyph-templates.json')
RECORDS = json.loads(SOURCE.read_text())
WIDTHS = {character: 9 for character in '0123456789'} | {
    'a': 8, 'b': 10, 'c': 8, 'd': 10, 'e': 9, 'f': 5,
}
TARGETS = {
    character: np.mean([record['pixels'] for record in records], axis=0)
    for character, records in RECORDS.items() if records
}
FONTS = [
    '/mnt/c/Windows/Fonts/msyh.ttc',
    '/mnt/c/Windows/Fonts/msyhl.ttc',
    '/mnt/c/Windows/Fonts/segoeui.ttf',
    '/mnt/c/Windows/Fonts/arial.ttf',
    '/mnt/c/Windows/Fonts/tahoma.ttf',
    '/mnt/c/Windows/Fonts/Roboto-Regular.ttf',
]


def render(font, character):
    image = Image.new('L', (18, 27), 0)
    ImageDraw.Draw(image).text((3, 0), character, font=font, fill=255)
    return np.asarray(image, dtype=float) / 255


def main():
    ranked = []
    for path in FONTS:
        for size in range(14, 19):
            font = ImageFont.truetype(path, size)
            rendered = {character: render(font, character) for character in WIDTHS}
            for vertical in range(-1, 6):
                for horizontal in [-1.0, -0.5, 0.0, 0.5, 1.0]:
                    shifted = {
                        character: shift(mask, (vertical, horizontal), order=1, mode='constant')[:, 3:3+WIDTHS[character]]
                        for character, mask in rendered.items()
                    }
                    for gamma in [0.6, 0.8, 1.0, 1.2, 1.5]:
                        errors = []
                        for character, target in TARGETS.items():
                            candidate = shifted[character] ** gamma * 249
                            errors.append(float(np.mean((candidate - target) ** 2)))
                        ranked.append({
                            'path': path, 'size': size, 'vertical': vertical,
                            'horizontal': horizontal, 'gamma': gamma,
                            'rmse': float(np.sqrt(np.mean(errors))),
                        })
    ranked.sort(key=lambda record: record['rmse'])
    output_path('mosaic-reconstruct-font-ranking.json').write_text(json.dumps(ranked[:60], indent=2))
    for record in ranked[:12]:
        print(record, flush=True)
    top = ranked[0]
    font = ImageFont.truetype(top['path'], top['size'])
    predicted = {}
    rows = []
    for character in WIDTHS:
        mask = render(font, character)
        mask = shift(mask, (top['vertical'], top['horizontal']), order=1, mode='constant')[:, 3:3+WIDTHS[character]]
        candidate = mask ** top['gamma'] * 249
        predicted[character] = candidate.tolist()
        if character in TARGETS:
            print(character, 'target areas', np.round(TARGETS[character].reshape(3,9,-1).sum(axis=(1,2))/81, 2),
                  'font areas', np.round(candidate.reshape(3,9,-1).sum(axis=(1,2))/81,2), flush=True)
            row = np.full((29, 50), 249.0)
            width = WIDTHS[character]
            row[:27, :width] -= TARGETS[character]
            row[:27, 25:25+width] -= candidate
            rows.append(row)
    output_path('mosaic-reconstruct-font-templates.json').write_text(json.dumps(predicted))
    comparison = Image.fromarray(np.clip(np.concatenate(rows), 0, 255).astype('uint8'))
    comparison.resize((300, comparison.height*6), Image.Resampling.NEAREST).save(output_path('mosaic-reconstruct-font-comparison.png'))


if __name__ == '__main__':
    main()
