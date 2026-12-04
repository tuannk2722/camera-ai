"""Map detector boxes back to the oriented source frame."""

from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class CropTransform:
    """Pixel geometry recorded at preprocessing, including the actual rounded resize."""

    source_size: tuple[int, int]
    crop: tuple[int, int, int, int]  # x, y, width, height within the source
    resized_size: tuple[int, int]  # content only, before letterboxing
    padding_left: int
    padding_top: int

    def __post_init__(self):
        width, height = self.source_size
        x, y, w, h = self.crop
        if min(w, h, *self.resized_size) <= 0 or min(x, y, self.padding_left, self.padding_top) < 0:
            raise ValueError("Invalid crop, padding or resize dimensions")
        if x + w > width or y + h > height:
            raise ValueError("Crop extends outside the source")

    def source_box(self, box: tuple[float, float, float, float]) -> tuple[float, float, float, float] | None:
        """Clip a pixel xywh box to visible content and return normalized source xywh."""
        x, y, w, h = box
        if not all(map(isfinite, box)) or w <= 0 or h <= 0:
            return None
        resized_w, resized_h = self.resized_size
        left = max(0, x - self.padding_left)
        top = max(0, y - self.padding_top)
        right = min(resized_w, x + w - self.padding_left)
        bottom = min(resized_h, y + h - self.padding_top)
        if left >= right or top >= bottom:
            return None
        crop_x, crop_y, crop_w, crop_h = self.crop
        width, height = self.source_size
        return ((crop_x + left * crop_w / resized_w) / width,
                (crop_y + top * crop_h / resized_h) / height,
                (right - left) * crop_w / resized_w / width,
                (bottom - top) * crop_h / resized_h / height)
