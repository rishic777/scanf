"""
SCANF - Smart Document Scanner & Image Enhancement System
Backend image-processing package (Digital Image Processing project, Group 11).

Each stage of the scanning workflow lives in its own module:
    preprocessing.py       - validation, resizing, colour handling, grayscale, blur, noise reduction
    edge_detection.py      - Canny edge detection
    document_detection.py  - contour analysis and four-corner identification
    perspective.py         - four-point perspective transformation
    enhancement.py         - brightness/contrast, adaptive thresholding, B&W output
    export.py              - PNG / PDF export and temporary-file cleanup
    pipeline.py            - glues the modules together in the required order
"""
