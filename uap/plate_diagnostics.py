"""Bounded, offline-only plate solving image preparation and failure diagnostics.

Image candidates are heuristic bright features, NOT verified catalogue stars.  This
module has no camera, network or application-settings side effects.
"""
import math
import re
from pathlib import Path


ASTAP_ERRORS = {
    0: 'ASTAP completed (inspect the solution file to confirm success).',
    1: 'No matching star pattern was found.',
    2: 'ASTAP found too few usable stars.',
    16: 'ASTAP could not read the image.',
    32: 'ASTAP could not find its star database.',
    33: 'ASTAP could not read its star database.',
    34: 'ASTAP could not update an image file.',
}


def image_quality(source):
    """Estimate visible compact bright features, no assertion of astronomical identity."""
    import cv2
    import numpy as np
    image = cv2.imread(str(source), cv2.IMREAD_GRAYSCALE)
    if image is None or min(image.shape) < 240:
        raise ValueError('The calibration image cannot be decoded at useful resolution')
    height, width = image.shape
    scale = min(1.0, 1400 / max(height, width))
    small = cv2.resize(image, (round(width * scale), round(height * scale)),
                       interpolation=cv2.INTER_AREA) if scale < 1 else image
    # Exclude the lowest 12% where many sky cameras see ground/trees.
    sky = small[:round(small.shape[0]*0.88), :]
    smoothed = cv2.GaussianBlur(sky, (3, 3), 0)
    background = cv2.GaussianBlur(smoothed, (0, 0), sigmaX=max(12.0, 25.0*scale))
    residual = cv2.subtract(smoothed, background)
    peak = max(9, float(np.percentile(residual, 99.4)))
    mask = (residual > peak).astype('uint8')
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    size_limit = max(2, int(50*scale*scale))
    bright = sum(1 for i in range(1, count)
                 if 1 <= stats[i, cv2.CC_STAT_AREA] <= size_limit
                 and stats[i, cv2.CC_STAT_LEFT] > 8
                 and stats[i, cv2.CC_STAT_TOP] > 8)
    return {
        'width': int(width), 'height': int(height),
        'mean_brightness': round(float(np.mean(sky)), 1),
        'near_black_percent': round(float(np.mean(sky <= 2)*100), 1),
        'near_white_percent': round(float(np.mean(sky >= 253)*100), 1),
        'star_like_features': int(bright),
        'features_note': 'Approximate compact light-source count, not ASTAP-confirmed stars. Cloud edges, noise and hot pixels may also contribute.',
    }


def prepare_background_equalized(source, target):
    """Create a temporary 16-bit PNG with a flattened sky gradient.

    The original image is never altered. This is a solve-only derivative;
    nonuniform illumination is subtracted without AI reconstruction.
    """
    import cv2
    import numpy as np
    image = cv2.imread(str(source), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise ValueError('Cannot decode photograph for optional image preparation')
    # Remove broad haze/cloud gradients, while retaining small stellar peaks.
    sigma = max(20.0, min(image.shape) / 38.0)
    low_frequency = cv2.GaussianBlur(image, (0, 0), sigmaX=sigma)
    residual = image.astype(np.float32) - low_frequency.astype(np.float32)
    # Keep shadows from becoming a false star field; modest non-linear contrast.
    enhanced = np.clip(24.0 + residual * 2.2, 0, 255).astype(np.uint8)
    # 16-bit PNG avoids another lossy JPEG encode; no new camera capture.
    output = (enhanced.astype(np.uint16) * 257)
    if not cv2.imwrite(str(target), output):
        raise ValueError('Cannot create temporary image for plate-solving retry')
    return target


def parse_analysis(stdout):
    """ASTAP -analyse prints HFD_MEDIAN and STARS on Linux if supported."""
    text = (stdout or '')[:16000]
    result = {}
    found = re.search(r'(?m)^\s*STARS\s*=\s*(\d{1,7})\s*$', text, re.I)
    if found:
        result['astap_detected_stars'] = min(1000000, int(found.group(1)))
    hfd = re.search(r'(?m)^\s*HFD_MEDIAN\s*=\s*([0-9.]+)\s*$', text, re.I)
    if hfd:
        try:
            value = float(hfd.group(1))
            if math.isfinite(value) and value >= 0:
                result['astap_median_hfd'] = round(value, 2)
        except ValueError:
            pass
    return result


def failure_reason(code, error='', warning=''):
    """Do not expose arbitrary process output as trusted HTML or public data."""
    text = str(error or '').strip()
    if text and text.lower() not in ('none', 'no error'):
        # Remove control chars and bound length; frontend uses textContent.
        return ''.join(c for c in text if c.isprintable())[:240]
    return ASTAP_ERRORS.get(int(code), 'ASTAP did not produce a usable plate solution.')
