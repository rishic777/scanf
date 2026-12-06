"""
MODULE 5: IMAGE ENHANCEMENT

Grayscale enhancement, Gaussian noise reduction, brightness/contrast
adjustment, illumination (shadow) correction and adaptive thresholding for
clean black-and-white scans.
"""
import cv2
import numpy as np

MODES = ("bw", "gray", "color")


def adjust_brightness_contrast(image: np.ndarray, brightness: int = 0, contrast: int = 0) -> np.ndarray:
    """
    Linear point operation:  g(x) = alpha * f(x) + beta
        contrast   -100..100  ->  alpha in [0, 2]
        brightness -100..100  ->  beta  in [-100, 100]
    Contrast is applied around mid-gray (128) so it does not shift brightness.
    """
    brightness = int(np.clip(brightness, -100, 100))
    contrast = int(np.clip(contrast, -100, 100))
    if brightness == 0 and contrast == 0:
        return image.copy()
    alpha = 1.0 + contrast / 100.0
    beta = brightness + 128 * (1 - alpha)
    return cv2.convertScaleAbs(image, alpha=alpha, beta=beta)


def normalize_illumination(gray: np.ndarray) -> np.ndarray:
    """
    Remove uneven lighting / shadows: estimate the paper background with a
    large morphological closing + median blur, then divide it out.
    """
    h, w = gray.shape[:2]
    k = max(15, (min(h, w) // 25) | 1)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (k, k))
    background = cv2.morphologyEx(gray, cv2.MORPH_CLOSE, kernel)
    background = cv2.medianBlur(background, 21)
    normalized = cv2.divide(gray, background, scale=255)
    return normalized


def enhance_grayscale(gray: np.ndarray) -> np.ndarray:
    """Even out the lighting and stretch the histogram for a crisp gray scan."""
    norm = normalize_illumination(gray)
    return cv2.normalize(norm, None, 0, 255, cv2.NORM_MINMAX)


def adaptive_threshold(gray: np.ndarray, block_size: int = 21, c: int = 10) -> np.ndarray:
    """
    Adaptive (local) Gaussian thresholding: each pixel is compared with the
    weighted mean of its block_size x block_size neighbourhood minus C.
    """
    block_size = int(block_size)
    if block_size < 3:
        block_size = 3
    if block_size % 2 == 0:
        block_size += 1
    return cv2.adaptiveThreshold(
        gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, block_size, int(c)
    )


def enhance_document(
    image: np.ndarray,
    mode: str = "bw",
    brightness: int = 0,
    contrast: int = 0,
    block_size: int = 21,
    threshold_c: int = 10,
    denoise: bool = True,
) -> np.ndarray:
    """
    Produce the final scan.
        mode = "bw"    -> grayscale -> denoise -> illumination fix -> adaptive threshold
        mode = "gray"  -> enhanced grayscale
        mode = "color" -> colour image with brightness/contrast only
    """
    if mode not in MODES:
        mode = "bw"

    if mode == "color":
        out = image if image.ndim == 3 else cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
        if denoise:
            out = cv2.GaussianBlur(out, (3, 3), 0)
        return adjust_brightness_contrast(out, brightness, contrast)

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image.copy()
    if denoise:
        gray = cv2.GaussianBlur(gray, (3, 3), 0)
    gray = enhance_grayscale(gray)
    gray = adjust_brightness_contrast(gray, brightness, contrast)

    if mode == "gray":
        return gray
    bw = adaptive_threshold(gray, block_size, threshold_c)
    if denoise:
        bw = cv2.medianBlur(bw, 3)   # remove isolated salt-and-pepper dots
    return bw
