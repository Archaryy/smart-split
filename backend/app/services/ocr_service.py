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
_failed: dict[str, str] = {}         # models that could not be loaded (e.g. download blocked)
_lock = threading.Lock()             # guards creation and prediction


class ModelUnavailable(RuntimeError):
    """A model could not be loaded. Raised at once on later calls instead of retrying."""


def _int_env(name: str, default: int, minimum: int = 1) -> int:
    try:
        return max(minimum, int(os.environ[name]))
    except (KeyError, ValueError):
        return default


def thread_count() -> int:
    """ONNX threads. Set OCR_THREADS to the CPUs your host gives you: inside a container
    os.cpu_count() often reports the whole machine, not your share of it."""
    return _int_env("OCR_THREADS", min(8, os.cpu_count() or 4))


def max_side() -> int:
    """Longest side, in pixels, that the text detector works at (OCR_MAX_SIDE).

    Measured on a 1500x2126 photo: no limit 756 MB / 2.8 s, 1280 -> 553 MB / 1.7 s,
    960 -> 402 MB / 1.4 s. Text is still cut out of the full-size image, so reading
    quality drops only if lines are too small to find at this size. Use 960 on
    512 MB hosts, or a larger value for photos with tiny print."""
    return _int_env("OCR_MAX_SIDE", 1280, minimum=320)


def get_ocr_engine(model: str = "small") -> RapidOCR:
    if model not in MODEL_TYPES:
        raise ValueError(f"Unknown OCR model: {model}")

    with _lock:
        if model in _failed:
            raise ModelUnavailable(f"OCR model '{model}' is unavailable: {_failed[model]}")
        if model not in _engines:
            size = MODEL_TYPES[model]
            try:
                engine = RapidOCR(params={
                    "Det.ocr_version": OCRVersion.PPOCRV6,
                    "Det.model_type": size,
                    "Det.limit_type": "max",
                    "Det.limit_side_len": max_side(),
                    "Rec.ocr_version": OCRVersion.PPOCRV6,
                    "Rec.model_type": size,
                    "Rec.lang_type": LangRec.EN,
                    # The default (all cores) is slower than a modest fixed number on many CPUs:
                    # measured 1.3-1.9 s per receipt at the default vs 0.7-1.1 s with 8 threads.
                    "EngineConfig.onnxruntime.intra_op_num_threads": thread_count(),
                })
                # RapidOCR loads (and, for medium, downloads) its models on the first read.
                # Do it now so a startup warm-up really warms up and a download failure
                # shows up here, not halfway through a request. rapidocr is pinned in
                # requirements.txt because these two methods are not public API.
                engine._load_det_model()
                engine._load_rec_model()
                _engines[model] = engine
            except Exception as error:
                # The small models ship inside the rapidocr package; the medium ones are
                # downloaded on first use, which fails on hosts without internet access.
                _failed[model] = str(error)[:200] or type(error).__name__
                raise ModelUnavailable(f"OCR model '{model}' is unavailable: {_failed[model]}") from error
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
