"""
MODULE 1: PREPROCESSING

Image validation, resizing, RGB/BGR handling, grayscale conversion,
Gaussian blur and noise reduction.
"""
import io
import os

import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}
ALLOWED_FORMATS = {"JPEG", "PNG"}          # formats reported by Pillow
MAX_FILE_SIZE = 10 * 1024 * 1024           # 10 MB
MIN_DIMENSION = 100                        # pixels
DEFAULT_MAX_DIMENSION = 1600               # working resolution for processing


class ImageValidationError(ValueError):
    """Raised when an uploaded file is not a usable image."""


# ------------------------------------------------------------------ #
# Validation & loading
# ------------------------------------------------------------------ #
def allowed_extension(filename: str) -> bool:
    if not filename or "." not in filename:
        return False
    return filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def validate_image(file_bytes: bytes, filename: str) -> None:
    """Check extension, size, real file format and minimum dimensions."""
    if not file_bytes:
        raise ImageValidationError("The uploaded file is empty.")
    if not allowed_extension(filename):
        raise ImageValidationError(
            "Unsupported file type. Please upload a JPG, JPEG or PNG image."
        )
    if len(file_bytes) > MAX_FILE_SIZE:
        raise ImageValidationError(
            f"File is too large. Maximum size is {MAX_FILE_SIZE // (1024 * 1024)} MB."
        )
    try:
        with Image.open(io.BytesIO(file_bytes)) as img:
            fmt = img.format
            width, height = img.size
            img.verify()  # detects truncated / corrupt files
    except (UnidentifiedImageError, OSError, SyntaxError):
        raise ImageValidationError(
            "The file could not be read as an image. It may be corrupted."
        )
    if fmt not in ALLOWED_FORMATS:
        raise ImageValidationError(
            "The file content is not a real JPG or PNG image."
        )
    if width < MIN_DIMENSION or height < MIN_DIMENSION:
        raise ImageValidationError(
            f"Image is too small ({width}x{height}). Minimum size is "
            f"{MIN_DIMENSION}x{MIN_DIMENSION} pixels."
        )


def load_image(file_bytes: bytes) -> np.ndarray:
    """
    Decode bytes into an OpenCV BGR image.

    Phone cameras store rotation in EXIF metadata instead of rotating the
    pixels, so we apply the EXIF orientation first (Pillow), then convert
    RGB -> BGR because OpenCV uses BGR channel order.
    """
    with Image.open(io.BytesIO(file_bytes)) as pil:
        pil = ImageOps.exif_transpose(pil)
        if pil.mode in ("RGBA", "LA", "P"):
            # Flatten transparency onto a white background
            pil = pil.convert("RGBA")
            background = Image.new("RGBA", pil.size, (255, 255, 255, 255))
            background.alpha_composite(pil)
            pil = background.convert("RGB")
        elif pil.mode != "RGB":
            pil = pil.convert("RGB")
        rgb = np.array(pil)
    return rgb_to_bgr(rgb)


def rgb_to_bgr(image: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(image, cv2.COLOR_RGB2BGR)


def bgr_to_rgb(image: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(image, cv2.COLOR_BGR2RGB)


def ensure_bgr(image: np.ndarray) -> np.ndarray:
    """Return a 3-channel BGR image whatever the input (gray / BGRA / BGR)."""
    if image.ndim == 2:
        return cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    if image.shape[2] == 4:
        return cv2.cvtColor(image, cv2.COLOR_BGRA2BGR)
    return image


# ------------------------------------------------------------------ #
# Resizing
# ------------------------------------------------------------------ #
def resize_image(image: np.ndarray, max_dimension: int = DEFAULT_MAX_DIMENSION):
    """
    Downscale so the longest side is at most `max_dimension`.
    Returns (resized_image, scale) where scale = resized / original.
    Images that are already small are returned unchanged (scale 1.0).
    """
    h, w = image.shape[:2]
    longest = max(h, w)
    if longest <= max_dimension:
        return image.copy(), 1.0
    scale = max_dimension / float(longest)
    new_size = (int(round(w * scale)), int(round(h * scale)))
    resized = cv2.resize(image, new_size, interpolation=cv2.INTER_AREA)
    return resized, scale


# ------------------------------------------------------------------ #
# Grayscale, blur and noise reduction
# ------------------------------------------------------------------ #
def to_grayscale(image: np.ndarray) -> np.ndarray:
    """Convert BGR to a single-channel grayscale image (luminance)."""
    if image.ndim == 2:
        return image
    return cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)


def _odd(k: int, minimum: int = 1) -> int:
    k = max(int(k), minimum)
    return k if k % 2 == 1 else k + 1


def gaussian_blur(image: np.ndarray, kernel_size: int = 5) -> np.ndarray:
    """Smooth with a Gaussian kernel (kernel size must be odd)."""
    k = _odd(kernel_size)
    if k <= 1:
        return image.copy()
    return cv2.GaussianBlur(image, (k, k), 0)


def reduce_noise(image: np.ndarray, strength: int = 7) -> np.ndarray:
    """
    Edge-preserving noise reduction using a bilateral filter, which smooths
    flat regions (paper texture, sensor noise) while keeping text edges sharp.
    """
    d = _odd(strength, 3)
    return cv2.bilateralFilter(image, d, 50, 50)


def preprocess(image: np.ndarray, blur_kernel: int = 5, denoise: bool = True):
    """Full preprocessing chain: grayscale -> (noise reduction) -> Gaussian blur."""
    gray = to_grayscale(image)
    if denoise:
        gray = reduce_noise(gray)
    blurred = gaussian_blur(gray, blur_kernel)
    return gray, blurred
