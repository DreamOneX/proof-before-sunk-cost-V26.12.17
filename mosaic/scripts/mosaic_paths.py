"""Resolve archived inputs and new results relative to this workspace."""

import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "artifacts"
INPUTS = Path(os.environ.get("MOSAIC_INPUTS_DIR", ROOT / "inputs")).expanduser().resolve()
OUTPUTS = Path(os.environ.get("MOSAIC_OUTPUT_DIR", ROOT / "runs")).expanduser().resolve()


def artifact(name):
    """Use a new intermediate result when present, otherwise the archived copy."""
    current = OUTPUTS / name
    return current if current.is_file() else ARCHIVE / name


def output_path(name):
    """Write fresh results separately from the archived experiment records."""
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    return OUTPUTS / name


def source(name):
    path = INPUTS / name
    if not path.is_file():
        raise FileNotFoundError(
            f"缺少原始输入：{path}；所需文件及来源见 {ROOT / 'inputs' / 'README.md'}"
        )
    return path
