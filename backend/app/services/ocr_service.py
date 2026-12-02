"""OCR with RapidOCR: PP-OCRv6 text detection and recognition models run through
ONNX Runtime (no deep-learning framework needed, so installs and starts fast).

`extract_text(path, variant, model)` returns the text lines with their positions;
the parser and the retry pipeline only depend on that result format.
"""

import os
import threading
from pathlib import Path

import numpy as np
from rapidocr import LangRec, ModelType, OCRVersion, RapidOCR

from app.services.image_enhance import VARIANTS, load_image

# "small" reads an ordinary receipt in a couple of seconds; "medium" is more accurate
# on hard photos but slower.
MODEL_TYPES = {"small": ModelType.SMALL, "medium": ModelType.MEDIUM}

_engines: dict[str, RapidOCR] = {}   # each model size is loaded once, on first use
_lock = threading.Lock()             # guards creation and prediction


def get_ocr_engine(model: str = "small") -> RapidOCR:
    if model not in MODEL_TYPES:
        raise ValueError(f"Unknown OCR model: {model}")

    with _lock:
        if model not in _engines:
            size = MODEL_TYPES[model]
            _engines[model] = RapidOCR(params={
                "Det.ocr_version": OCRVersion.PPOCRV6,
                "Det.model_type": size,
                "Rec.ocr_version": OCRVersion.PPOCRV6,
                "Rec.model_type": size,
                "Rec.lang_type": LangRec.EN,
                # The default (all cores) is slower than a modest fixed number on many CPUs:
                # measured 1.3-1.9 s per receipt at the default vs 0.7-1.1 s with 8 threads.
                "EngineConfig.onnxruntime.intra_op_num_threads": min(8, os.cpu_count() or 4),
            })
    return _engines[model]


def extract_text(image_path: str | Path, variant: str = "original", model: str = "small") -> dict:
    """Run OCR on an image and return its text lines with positions."""
    image_path = Path(image_path)

    if not image_path.exists():
        raise FileNotFoundError(f"The specified image file does not exist: {image_path}")

    if variant not in VARIANTS:
        raise ValueError(f"Unknown image variant: {variant}")

    image = VARIANTS[variant](load_image(image_path))
    engine = get_ocr_engine(model)

    with _lock:
        # use_cls=False: receipts are upright, and skipping the 180-degree check saves time.
        result = engine(image, use_cls=False)

    texts = list(result.txts) if result.txts is not None else []
    scores = list(result.scores) if result.scores is not None else []
    boxes = result.boxes if result.boxes is not None else []

    lines = []
    for text, score, polygon in zip(texts, scores, boxes):
        points = np.asarray(polygon, dtype=float)
        x1, y1 = points.min(axis=0)
        x2, y2 = points.max(axis=0)
        lines.append({
            "text": str(text),
            "confidence": round(float(score), 4),
            "box": [int(x1), int(y1), int(x2), int(y2)],
            # Rotated outline of the text line; lets the parser straighten tilted photos.
            "poly": [[round(float(x), 1), round(float(y), 1)] for x, y in points],
        })

    return {
        "image": image_path.name,
        "variant": variant,
        "model": model,
        "line_count": len(lines),
        "lines": lines,
        "full_text": "\n".join(line["text"] for line in lines),
    }
