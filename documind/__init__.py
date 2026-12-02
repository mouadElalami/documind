"""DocuMind AI: image / PDF -> OCR -> LightGBM field classifier -> CSV."""

# Settings first: config sets environment variables that libraries only read when they are first imported
# (OPENCV_IO_MAX_IMAGE_PIXELS for cv2, TESSDATA_PREFIX for Tesseract), so it must run before any of them is loaded.
from . import config  # noqa: E402,F401
