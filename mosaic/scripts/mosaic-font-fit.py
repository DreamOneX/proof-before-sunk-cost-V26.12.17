from mosaic_paths import output_path, source

import glob
import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import map_coordinates
from scipy.optimize import minimize


TEXT = "0x418b15352d981c01892695aa6d4545b54685cf38d14c"
IMAGE_PATH = source('legacy-628x95.png')
TARGET = np.asarray(Image.open(IMAGE_PATH).convert("RGB"), dtype=float).mean(axis=2)
TARGET = (249 - TARGET[30:55, 2:420]) / 249
TARGET = np.maximum(TARGET, 0)
GRID_Y, GRID_X = np.mgrid[: TARGET.shape[0], : TARGET.shape[1]]


def render(path, size, index=0, supersample=1):
    font = ImageFont.truetype(path, size * supersample, index=index)
    image = Image.new("L", (800 * supersample, 40 * supersample), 0)
    draw = ImageDraw.Draw(image)
    draw.text((0, 0), TEXT, font=font, fill=255, anchor="lt")
    return np.asarray(image, dtype=float) / 255, font.getlength(TEXT) / supersample


def match(template, supersample=1, maxiter=70):
    def project(params):
        x_origin, y_origin, x_scale, y_scale = params
        return map_coordinates(
            template,
            [
                (GRID_Y - y_origin) * supersample / y_scale,
                (GRID_X - x_origin) * supersample / x_scale,
            ],
            order=1,
            mode="constant",
        )

    def residual(params):
        sample = project(params)
        denominator = np.sum(sample * sample)
        amplitude = np.sum(sample * TARGET) / max(denominator, 1e-9)
        return np.mean((TARGET - sample * amplitude) ** 2)

    result = minimize(
        residual,
        [5.0, 6.0, 1.0, 1.0],
        method="Powell",
        bounds=[(3, 7), (4, 8), (0.9, 1.1), (0.85, 1.15)],
        options={"maxiter": maxiter, "xtol": 0.002, "ftol": 0.0001},
    )
    return float(result.fun), result.x.tolist(), project(result.x)


def main():
    folder = "/mnt/c/Windows/Fonts"
    names = [
        "msyh.ttc", "msjhl.ttc", "msjh.ttc", "msyhl.ttc", "segoeui.ttf",
        "SegoeUIVar.ttf", "SegUIVar.ttf", "arial.ttf", "Roboto-Regular.ttf",
        "Inter-Regular.ttf", "tahoma.ttf", "calibri.ttf", "verdana.ttf",
        "bahnschrift.ttf", "NotoSans-Regular.ttf", "Noto Sans SC (TrueType).otf",
        "simhei.ttf", "simsun.ttc", "Deng.ttf", "YuGothR.ttc", "malgun.ttf",
        "corbel.ttf", "Candara.ttf", "times.ttf", "micross.ttf", "FRABK.TTF",
        "Lato-Regular.ttf", "SourceSansPro-Regular.ttf", "Ubuntu-Regular.ttf",
    ]
    records = []
    for name in names:
        path = os.path.join(folder, name)
        if not os.path.exists(path):
            continue
        for index in ([0, 1] if path.lower().endswith(".ttc") else [0]):
            for size in [15, 16, 17]:
                try:
                    template, width = render(path, size, index)
                except OSError:
                    continue
                if not 365 <= width <= 455:
                    continue
                score, params, fitted = match(template)
                record = {"font": path, "index": index, "size": size, "width": width, "score": score, "params": params}
                records.append(record)
                if score < 0.032:
                    print(json.dumps(record), flush=True)
    records.sort(key=lambda record: record["score"])
    with open(output_path("mosaic-font-results.json"), "w") as output:
        json.dump(records, output, indent=2)
    rows = []
    for record in records[:15]:
        print("BEST", json.dumps(record), flush=True)
        template, unused = render(record["font"], record["size"], record["index"])
        score, params, fitted = match(template)
        row = np.zeros((35, 850), dtype=np.uint8) + 249
        row[0:25, :418] = np.clip(249 * (1 - TARGET), 0, 255)
        row[0:25, 430:848] = np.clip(249 * (1 - fitted), 0, 255)
        rows.append(row)
    image = Image.fromarray(np.concatenate(rows))
    image.resize((1700, image.height * 2)).save(output_path('mosaic-font-comparison.png'))


if __name__ == "__main__":
    main()
