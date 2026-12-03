"""Download the OCR models ahead of time, so the first receipt doesn't have to.

Run from the backend folder:  python prefetch_models.py

The small models ship inside the rapidocr package; the medium (fallback) ones are
downloaded here. Exit code 1 means the small model failed, which is a real problem.
A failed medium download only prints a warning: the app works without it.
"""

import sys

from app.services.ocr_service import ModelUnavailable, get_ocr_engine


def main() -> int:
    try:
        get_ocr_engine("small")
        print("loaded small")
    except ModelUnavailable as error:
        print(f"small model failed: {error}")
        return 1

    try:
        get_ocr_engine("medium")
        print("loaded medium")
    except ModelUnavailable as error:
        print(f"warning: {error}")
        print("The app will run without the medium fallback. It is only used when OCR_MEDIUM=1.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
