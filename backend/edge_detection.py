"""
MODULE 2: EDGE DETECTION

Canny edge detection with adjustable thresholds, an automatic-threshold
helper and a morphological "closing" step that joins broken boundary lines.
"""
import cv2
import numpy as np


class EdgeDetectionError(ValueError):
    pass


def validate_thresholds(low: int, high: int):
    try:
        low, high = int(low), int(high)
    except (TypeError, ValueError):
        raise EdgeDetectionError("Canny thresholds must be whole numbers.")
    low = max(0, min(low, 500))
    high = max(0, min(high, 500))
    if low >= high:
        # Canny requires low < high; swap / widen instead of failing.
        low, high = min(low, high), max(low, high)
        if low == high:
            high = min(low + 1, 500) if low < 500 else 500
            low = high - 1
    return low, high


def detect_edges(blurred_gray: np.ndarray, low: int = 75, high: int = 200) -> np.ndarray:
    """
    Apply cv2.Canny to a blurred grayscale image.
    Pixels with gradient > high are strong edges; pixels between low and
    high are kept only if they connect to a strong edge (hysteresis).
    """
    if blurred_gray is None or blurred_gray.size == 0:
        raise EdgeDetectionError("No image provided for edge detection.")
    if blurred_gray.ndim != 2:
        blurred_gray = cv2.cvtColor(blurred_gray, cv2.COLOR_BGR2GRAY)
    low, high = validate_thresholds(low, high)
    return cv2.Canny(blurred_gray, low, high)


def auto_canny(blurred_gray: np.ndarray, sigma: float = 0.33) -> np.ndarray:
    """Canny with thresholds chosen from the median intensity of the image."""
    v = float(np.median(blurred_gray))
    low = int(max(0, (1.0 - sigma) * v))
    high = int(min(255, (1.0 + sigma) * v))
    if high <= low:
        high = low + 1
    return cv2.Canny(blurred_gray, low, high)


def close_edges(edges: np.ndarray, kernel_size: int = 5, iterations: int = 1) -> np.ndarray:
    """Dilate then erode (morphological closing) to connect small gaps in edges."""
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kernel_size, kernel_size))
    return cv2.morphologyEx(edges, cv2.MORPH_CLOSE, kernel, iterations=iterations)


def edge_preview(edges: np.ndarray) -> np.ndarray:
    """Return a display-friendly 3-channel version of the edge map."""
    return cv2.cvtColor(edges, cv2.COLOR_GRAY2BGR)
