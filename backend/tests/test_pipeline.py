"""Tests for image enhancement and the retry pipeline (no OCR model needed)."""

import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import image_enhance  # noqa: E402
from app.services.receipt_pipeline import read_receipt  # noqa: E402


def faint_receipt(paper=(165, 150, 140), ink=(155, 138, 125), size=(900, 600)):
    """Blue-grey ink on blue-grey paper: text barely differs from the page."""
    height, width = size
    image = np.empty((height, width, 3), np.uint8)
    image[:] = paper
    for row in range(60, height - 60, 40):          # fake lines of text
        image[row:row + 14, 80:width - 80] = ink
    return image


def contrast(image):
    gray = image if image.ndim == 2 else image.mean(axis=2)
    low, high = np.percentile(gray, (2, 98))
    return float(high - low)


class Enhancement(unittest.TestCase):
    def test_faint_text_gets_much_more_contrast(self):
        source = faint_receipt()
        result = image_enhance.enhanced(source)
        self.assertEqual(result.dtype, np.uint8)
        self.assertEqual(result.ndim, 3)
        self.assertGreater(contrast(result), 4 * contrast(source))

    def test_light_text_on_dark_page_is_flipped(self):
        dark = 255 - faint_receipt(paper=(40, 45, 50), ink=(95, 100, 105))
        result = image_enhance.enhanced(dark)
        self.assertGreater(float(np.median(result)), 150)       # page ends up light

    def test_sizes_are_normalised(self):
        small = np.full((300, 200, 3), 200, np.uint8)
        huge = np.full((4000, 3000, 3), 200, np.uint8)
        self.assertEqual(max(image_enhance.fit_size(small).shape[:2]), image_enhance.MIN_SIDE)
        self.assertEqual(max(image_enhance.fit_size(huge).shape[:2]), image_enhance.MAX_SIDE)
        medium = np.full((1500, 900, 3), 200, np.uint8)
        self.assertIs(image_enhance.fit_size(medium), medium)

    def test_blank_image_does_not_crash(self):
        image_enhance.enhanced(np.full((800, 500, 3), 255, np.uint8))
        image_enhance.enhanced(np.zeros((800, 500, 3), np.uint8))


def fake_receipt(items, status, confidence=0.95):
    ocr = {"lines": [{"text": "x", "confidence": confidence}] * 5}
    receipt = {
        "items": [{"name": f"item{i}", "total_price": 1} for i in range(items)],
        "reconciliation": {"status": status},
    }
    return ocr, receipt


class RetryPipeline(unittest.TestCase):
    def run_pipeline(self, outcomes):
        """`outcomes` maps (model, variant) -> (ocr, receipt); returns (result, attempts made)."""
        tried = []

        def extract(_path, variant, model):
            tried.append((model, variant))
            return outcomes[(model, variant)][0]

        def parse(ocr):
            return next(receipt for o, receipt in outcomes.values() if o is ocr)

        ocr, receipt = read_receipt("img.jpg", extract, parse, attempts=tuple(outcomes))
        return (ocr, receipt), tried

    def test_good_first_read_is_final(self):
        outcomes = {("small", "original"): fake_receipt(3, "ok"), ("medium", "original"): fake_receipt(3, "ok")}
        (_, receipt), tried = self.run_pipeline(outcomes)
        self.assertEqual(tried, [("small", "original")])
        self.assertEqual(len(receipt["items"]), 3)

    def test_failed_first_read_falls_back_to_next_attempt(self):
        outcomes = {
            ("small", "original"): fake_receipt(0, "failed"),
            ("small", "enhanced"): fake_receipt(2, "ok"),
            ("medium", "original"): fake_receipt(9, "ok"),
        }
        (_, receipt), tried = self.run_pipeline(outcomes)
        self.assertEqual(tried, [("small", "original"), ("small", "enhanced")])   # stops at first good one
        self.assertEqual(len(receipt["items"]), 2)

    def test_best_attempt_is_kept_when_none_is_trustworthy(self):
        outcomes = {
            ("small", "original"): fake_receipt(1, "mismatch"),
            ("medium", "original"): fake_receipt(3, "mismatch"),
        }
        (_, receipt), tried = self.run_pipeline(outcomes)
        self.assertEqual(len(tried), 2)
        self.assertEqual(len(receipt["items"]), 3)                 # best of a bad lot

    def test_default_order_is_cheapest_first(self):
        from app.services.receipt_pipeline import ATTEMPTS
        self.assertEqual(ATTEMPTS[0], ("small", "original"))
        self.assertEqual([model for model, _ in ATTEMPTS][-1], "medium")

    def test_unloadable_model_keeps_best_result_instead_of_failing(self):
        ok_ocr, ok_receipt = fake_receipt(2, "mismatch")
        tried = []

        def extract(_path, variant, model):
            tried.append((model, variant))
            if model == "medium":
                raise RuntimeError("model download blocked")
            return ok_ocr

        ocr, receipt = read_receipt("img.jpg", extract, lambda _ocr: ok_receipt)
        self.assertEqual(len(receipt["items"]), 2)
        # medium is tried once and then skipped, not retried for its second variant
        self.assertEqual(tried, [("small", "original"), ("small", "enhanced"), ("medium", "original")])

    def test_first_attempt_error_still_raises(self):
        def extract(_path, _variant, _model):
            raise RuntimeError("cannot read image")

        with self.assertRaises(RuntimeError):
            read_receipt("img.jpg", extract, lambda _ocr: None)


class EnvSettings(unittest.TestCase):
    def with_env(self, **values):
        import os
        from unittest import mock
        return mock.patch.dict(os.environ, values, clear=False)

    def test_medium_can_be_switched_off(self):
        from app.services.receipt_pipeline import active_attempts
        with self.with_env(OCR_MEDIUM="0"):
            self.assertTrue(active_attempts())
            self.assertNotIn("medium", [model for model, _ in active_attempts()])
        with self.with_env(OCR_MEDIUM="1"):
            self.assertIn("medium", [model for model, _ in active_attempts()])

    def test_thread_and_size_settings_read_environment(self):
        from app.services import ocr_service
        with self.with_env(OCR_THREADS="3", OCR_MAX_SIDE="960"):
            self.assertEqual(ocr_service.thread_count(), 3)
            self.assertEqual(ocr_service.max_side(), 960)
        with self.with_env(OCR_THREADS="zero", OCR_MAX_SIDE="10"):
            self.assertGreaterEqual(ocr_service.thread_count(), 1)   # bad value: default
            self.assertEqual(ocr_service.max_side(), 320)            # too small: clamped


if __name__ == "__main__":
    unittest.main()
