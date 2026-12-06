"""
MODULE 6: EXPORT

PNG and PDF export, orientation handling, file naming and cleanup of
temporary working files.
"""
import os
import shutil
import time
from datetime import datetime

import cv2
import numpy as np
from PIL import Image

A4_PORTRAIT_PT = (595, 842)   # A4 size in PDF points (1/72 inch)
PDF_DPI = 150


def timestamped_name(extension: str, prefix: str = "SCANF_scan") -> str:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{prefix}_{stamp}.{extension.lstrip('.')}"


def to_pil(image: np.ndarray) -> Image.Image:
    """OpenCV (BGR or gray) -> Pillow (RGB or L) with correct colour order."""
    if image.ndim == 2:
        return Image.fromarray(image, mode="L")
    return Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB), mode="RGB")


def save_png(image: np.ndarray, path: str) -> str:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    ok = cv2.imwrite(path, image, [cv2.IMWRITE_PNG_COMPRESSION, 6])
    if not ok:
        raise IOError("Could not write PNG file.")
    return path


def save_pdf(image: np.ndarray, path: str) -> str:
    """
    Place the scan on an A4 page (portrait for tall images, landscape for
    wide ones), scaled to fit inside a small margin, and save as PDF.
    """
    os.makedirs(os.path.dirname(path), exist_ok=True)
    pil = to_pil(image)
    if pil.mode != "RGB":
        pil = pil.convert("RGB")

    w, h = pil.size
    page_w_pt, page_h_pt = A4_PORTRAIT_PT
    if w > h:
        page_w_pt, page_h_pt = page_h_pt, page_w_pt   # landscape

    page_w = int(page_w_pt / 72 * PDF_DPI)
    page_h = int(page_h_pt / 72 * PDF_DPI)
    margin = int(0.25 * PDF_DPI)   # quarter-inch margin
    max_w, max_h = page_w - 2 * margin, page_h - 2 * margin
    scale = min(max_w / w, max_h / h)
    new_size = (max(1, int(w * scale)), max(1, int(h * scale)))
    resample = Image.LANCZOS if scale < 1 else Image.BICUBIC
    fitted = pil.resize(new_size, resample)

    page = Image.new("RGB", (page_w, page_h), "white")
    page.paste(fitted, ((page_w - new_size[0]) // 2, (page_h - new_size[1]) // 2))
    page.save(path, "PDF", resolution=PDF_DPI)
    return path


def cleanup_old_dirs(root: str, max_age_seconds: int = 3600) -> int:
    """Delete session folders older than max_age_seconds. Returns count removed."""
    if not os.path.isdir(root):
        return 0
    removed = 0
    now = time.time()
    for name in os.listdir(root):
        full = os.path.join(root, name)
        try:
            if os.path.isdir(full) and now - os.path.getmtime(full) > max_age_seconds:
                shutil.rmtree(full, ignore_errors=True)
                removed += 1
        except OSError:
            continue
    return removed
