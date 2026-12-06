"""
MODULE 4: PERSPECTIVE TRANSFORMATION

Orders the four document corners, measures the real document size and
warps the tilted document into a straight, top-down rectangle.
"""
import cv2
import numpy as np


class PerspectiveError(ValueError):
    pass


def order_points(pts) -> np.ndarray:
    """
    Order four points as: top-left, top-right, bottom-right, bottom-left.

    - top-left has the smallest x+y, bottom-right the largest x+y
    - top-right has the smallest y-x, bottom-left the largest y-x
    """
    pts = np.asarray(pts, dtype="float32").reshape(-1, 2)
    if pts.shape[0] != 4:
        raise PerspectiveError("Exactly four corner points are required.")
    rect = np.zeros((4, 2), dtype="float32")
    s = pts.sum(axis=1)
    d = np.diff(pts, axis=1).ravel()          # y - x
    rect[0] = pts[np.argmin(s)]
    rect[2] = pts[np.argmax(s)]
    rect[1] = pts[np.argmin(d)]
    rect[3] = pts[np.argmax(d)]
    # Degenerate case (e.g. strongly rotated doc): fall back to angle sort
    if len({tuple(p) for p in rect.tolist()}) < 4:
        c = pts.mean(axis=0)
        angles = np.arctan2(pts[:, 1] - c[1], pts[:, 0] - c[0])
        ordered = pts[np.argsort(angles)]          # clockwise in image coords
        start = np.argmin(ordered.sum(axis=1))
        rect = np.roll(ordered, -start, axis=0).astype("float32")
    return rect


def document_size(rect: np.ndarray):
    """Width = longest of top/bottom edges, height = longest of left/right edges."""
    tl, tr, br, bl = rect
    width_bottom = np.linalg.norm(br - bl)
    width_top = np.linalg.norm(tr - tl)
    height_right = np.linalg.norm(tr - br)
    height_left = np.linalg.norm(tl - bl)
    width = int(round(max(width_bottom, width_top)))
    height = int(round(max(height_right, height_left)))
    return max(width, 1), max(height, 1)


def perspective_matrix(rect: np.ndarray, width: int, height: int) -> np.ndarray:
    dst = np.array(
        [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]],
        dtype="float32",
    )
    return cv2.getPerspectiveTransform(rect, dst)


def four_point_transform(image: np.ndarray, pts) -> np.ndarray:
    """Warp the region bounded by `pts` into a flat rectangular image."""
    rect = order_points(pts)
    width, height = document_size(rect)
    if width < 20 or height < 20:
        raise PerspectiveError("The selected document area is too small.")
    matrix = perspective_matrix(rect, width, height)
    warped = cv2.warpPerspective(
        image, matrix, (width, height),
        flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE,
    )
    return trim_border(warped)


def trim_border(image: np.ndarray, ratio: float = 0.008) -> np.ndarray:
    """Remove a thin strip at each edge, where background pixels often remain."""
    h, w = image.shape[:2]
    dy, dx = max(1, int(h * ratio)), max(1, int(w * ratio))
    if h - 2 * dy < 20 or w - 2 * dx < 20:
        return image
    return image[dy:h - dy, dx:w - dx]
