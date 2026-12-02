"""OCR image preparation with invertible geometry back to the source page."""
import math
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageFilter, ImageOps
from scipy.ndimage import uniform_filter

VARIANTS = ('baseline', 'deskew', 'otsu', 'adaptive', 'deskew_otsu', 'deskew_adaptive')


def otsu_threshold(image):
    histogram = np.asarray(image.histogram(), dtype=float)
    weights = np.cumsum(histogram)
    sums = np.cumsum(histogram * np.arange(256))
    remaining = weights[-1] - weights
    valid = (weights > 0) & (remaining > 0)
    scores = np.zeros(256)
    scores[valid] = ((sums[-1]*weights[valid] - sums[valid]*weights[-1])**2
                     / (weights[valid]*remaining[valid]))
    return int(np.argmax(scores)) if valid.any() else 127


def estimate_rotation(image):
    """Projection-profile search for small skew, with a relative-gain safeguard."""
    thumbnail = image.copy()
    thumbnail.thumbnail((900, 900))
    threshold = otsu_threshold(thumbnail)
    binary = thumbnail.point(lambda p: 255 if p <= threshold else 0)

    def score(angle):
        rotated = binary.rotate(angle, resample=Image.Resampling.NEAREST, expand=False, fillcolor=0)
        profile = np.asarray(rotated, dtype=float).sum(axis=1) / 255
        rotated.close()
        return float(np.sum(np.diff(profile)**2))

    initial = score(0)
    if initial <= 0:
        binary.close()
        thumbnail.close()
        return 0., 1.
    coarse = [(score(float(angle)), float(angle)) for angle in np.arange(-5., 5.01, .5)]
    _, center = max(coarse)
    fine = [(score(float(angle)), float(angle)) for angle in np.arange(center-.5, center+.501, .1)
            if -5 <= angle <= 5]
    best, angle = max(fine)
    gain = best/initial
    # Avoid rotating almost-horizontal pages or an angle on the search boundary.
    if gain < 1.05 or abs(angle) < .15 or abs(angle) >= 4.95:
        angle = 0.
    binary.close()
    thumbnail.close()
    return round(angle, 3), gain


@dataclass
class PreparedImage:
    image: Image.Image
    source_size: tuple
    rotation_degrees: float
    metadata: dict

    def source_polygon(self, bbox):
        """Inverse of PIL's center rotation, including expanded-canvas translation."""
        left, top, right, bottom = bbox
        angle = math.radians(self.rotation_degrees)
        cosine, sine = math.cos(angle), math.sin(angle)
        cx, cy = self.source_size[0]/2, self.source_size[1]/2
        px, py = self.image.width/2, self.image.height/2
        return [[cosine*(x-px)-sine*(y-py)+cx, sine*(x-px)+cosine*(y-py)+cy]
                for x, y in [(left,top), (right,top), (right,bottom), (left,bottom)]]


def prepare_image(image, variant='baseline'):
    if variant not in VARIANTS:
        raise ValueError(f'Unknown preprocessing variant: {variant}')
    # Baseline is deliberately identical to the original experiment.
    prepared = ImageOps.autocontrast(ImageOps.grayscale(image)).filter(ImageFilter.MedianFilter(3))
    angle, gain = (estimate_rotation(prepared) if variant.startswith('deskew') else (0., None))
    if angle:
        rotated = prepared.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=255)
        prepared.close()
        prepared = rotated
    threshold = None
    if variant.endswith('otsu'):
        threshold = otsu_threshold(prepared)
        binary = prepared.point(lambda p: 0 if p <= threshold else 255)
        prepared.close()
        prepared = binary
    elif variant.endswith('adaptive'):
        # Sauvola local thresholding, using a fixed window/k for all pages.
        values = np.asarray(prepared, dtype=np.float64)
        mean = uniform_filter(values, size=31, mode='reflect')
        variance = np.maximum(uniform_filter(values*values, size=31, mode='reflect')-mean*mean, 0)
        local_threshold = mean * (1 + .2*(np.sqrt(variance)/128-1))
        binary = Image.fromarray(np.where(values <= local_threshold, 0, 255).astype(np.uint8))
        prepared.close()
        prepared = binary
    metadata = dict(variant=variant, rotation_degrees=angle, projection_gain=gain,
                    source_size=list(image.size), processed_size=list(prepared.size),
                    threshold=threshold,
                    adaptive_parameters={'method':'Sauvola', 'window':31, 'k':.2, 'R':128} if variant.endswith('adaptive') else None)
    return PreparedImage(prepared, image.size, angle, metadata)
