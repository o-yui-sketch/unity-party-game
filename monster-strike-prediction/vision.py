"""Lightweight candidate detection for a colorful rectangular playfield."""

from __future__ import annotations

from dataclasses import dataclass
from math import ceil, floor, isfinite, log
import re
from typing import Callable

import numpy as np
from PIL import Image

from trajectory import Bounds, Point

WALL_ASPECT_RATIO = 8 / 9
RANK_LABEL_SCALE = 3
RANK_CENTER_OFFSET = 0.07
RANK_NAMES = ("1st", "2nd", "3rd", "4th")
OCRResult = list[list[object]] | None
OCRRunner = Callable[[np.ndarray], tuple[OCRResult, object]]
_rank_ocr_engine: OCRRunner | None = None


@dataclass(frozen=True)
class RankCenter:
    rank: str
    label_bounds: Bounds
    center: Point
    confidence: float


def fit_stage_bounds(
    bounds: Bounds, image_size: tuple[int, int] | None = None
) -> Bounds:
    """Fit bounds to the fixed 8:9 stage ratio, optionally within an image."""
    left, top, right, bottom = bounds
    if not all(isfinite(value) for value in bounds):
        raise ValueError("Bounds must be finite numbers.")
    if right <= left or bottom <= top:
        raise ValueError("Bounds must have positive width and height.")
    if image_size is not None and (image_size[0] <= 0 or image_size[1] <= 0):
        raise ValueError("Image dimensions must be positive.")

    center_x = (left + right) / 2
    center_y = (top + bottom) / 2
    width = min(right - left, (bottom - top) * WALL_ASPECT_RATIO)
    if image_size is not None:
        image_width, image_height = image_size
        width = min(width, image_width, image_height * WALL_ASPECT_RATIO)
    height = width / WALL_ASPECT_RATIO

    if image_size is not None:
        image_width, image_height = image_size
        center_x = min(image_width - width / 2, max(width / 2, center_x))
        center_y = min(image_height - height / 2, max(height / 2, center_y))

    return (
        center_x - width / 2,
        center_y - height / 2,
        center_x + width / 2,
        center_y + height / 2,
    )


def _rank_name(text: str) -> str | None:
    normalized = re.sub(r"[^a-z0-9]", "", text.casefold())
    aliases = {
        "1st": "1st",
        "ist": "1st",
        "lst": "1st",
        "2nd": "2nd",
        "znd": "2nd",
        "3rd": "3rd",
        "brd": "3rd",
        "4th": "4th",
    }
    return aliases.get(normalized)


def _rank_ocr() -> OCRRunner:
    global _rank_ocr_engine
    if _rank_ocr_engine is None:
        from rapidocr_onnxruntime import RapidOCR

        _rank_ocr_engine = RapidOCR()
    return _rank_ocr_engine


def detect_rank_centers(
    image: Image.Image,
    bounds: Bounds,
    ocr_engine: OCRRunner | None = None,
) -> list[RankCenter]:
    """Read rank labels in the playfield and estimate their character centers."""
    left, top, right, bottom = bounds
    values = (left, top, right, bottom)
    if not all(isfinite(value) for value in values):
        raise ValueError("Bounds must be finite numbers.")
    if right <= left or bottom <= top:
        raise ValueError("Bounds must have positive width and height.")

    image_width, image_height = image.size
    crop_left = max(0, min(image_width - 1, floor(left)))
    crop_top = max(0, min(image_height - 1, floor(top)))
    crop_right = max(crop_left + 1, min(image_width, ceil(right)))
    crop_bottom = max(crop_top + 1, min(image_height, ceil(bottom)))
    crop = image.convert("RGB").crop((crop_left, crop_top, crop_right, crop_bottom))
    enlarged = crop.resize(
        (crop.width * RANK_LABEL_SCALE, crop.height * RANK_LABEL_SCALE),
        Image.Resampling.LANCZOS,
    )
    engine = ocr_engine or _rank_ocr()
    results, _elapsed = engine(np.asarray(enlarged))

    stage_height = bottom - top
    centers: dict[str, RankCenter] = {}
    for result in results or []:
        if len(result) < 3:
            continue
        box, text, raw_confidence = result[:3]
        if not isinstance(text, str):
            continue
        rank = _rank_name(text)
        if rank is None:
            continue
        confidence = float(raw_confidence)
        if not isfinite(confidence) or confidence < 0.6:
            continue

        try:
            points = [
                (float(point[0]), float(point[1]))
                for point in box
                if len(point) >= 2
            ]
        except (TypeError, ValueError):
            continue
        if len(points) < 4 or not all(
            isfinite(coordinate) for point in points for coordinate in point
        ):
            continue

        label_left = crop_left + min(point[0] for point in points) / RANK_LABEL_SCALE
        label_top = crop_top + min(point[1] for point in points) / RANK_LABEL_SCALE
        label_right = crop_left + max(point[0] for point in points) / RANK_LABEL_SCALE
        label_bottom = crop_top + max(point[1] for point in points) / RANK_LABEL_SCALE
        label_bounds = (label_left, label_top, label_right, label_bottom)
        center = (
            (label_left + label_right) / 2,
            min(bottom, (label_top + label_bottom) / 2 + stage_height * RANK_CENTER_OFFSET),
        )
        current = centers.get(rank)
        if current is None or confidence > current.confidence:
            centers[rank] = RankCenter(rank, label_bounds, center, confidence)

    return [centers[rank] for rank in RANK_NAMES if rank in centers]


def _active_color(pixel: tuple[int, int, int]) -> bool:
    brightest = max(pixel)
    return brightest > 55 and brightest - min(pixel) > 35


def _largest_span(
    scores: list[float], threshold: float, min_length: int
) -> tuple[int, int] | None:
    spans = _all_spans(scores, threshold, min_length)
    return max(spans, key=lambda span: span[1] - span[0], default=None)


def _all_spans(
    scores: list[float], threshold: float, min_length: int
) -> list[tuple[int, int]]:
    spans: list[tuple[int, int]] = []
    start: int | None = None
    for index, score in enumerate(scores):
        if score >= threshold and start is None:
            start = index
        elif score < threshold and start is not None:
            if index - start >= min_length:
                spans.append((start, index))
            start = None
    if start is not None and len(scores) - start >= min_length:
        spans.append((start, len(scores)))
    return spans


def _red_wall_bounds(image: Image.Image) -> Bounds | None:
    width, height = image.size
    pixels = image.load()

    def is_wall_red(pixel: tuple[int, int, int]) -> bool:
        red, green, blue = pixel
        return red > 120 and red > green * 1.45 and red > blue * 1.3

    horizontal_scores = [
        sum(is_wall_red(pixels[x, y]) for x in range(width)) / width
        for y in range(height)
    ]
    horizontal_spans = _all_spans(horizontal_scores, threshold=0.2, min_length=3)
    candidates: list[tuple[float, Bounds]] = []

    for first_index, (top, top_end) in enumerate(horizontal_spans):
        top_y = (top + top_end - 1) / 2
        for bottom, bottom_end in horizontal_spans[first_index + 1 :]:
            bottom_y = (bottom + bottom_end - 1) / 2
            wall_height = bottom_y - top_y
            if not height * 0.2 <= wall_height <= height * 0.85:
                continue

            y_start = max(0, int(top_y))
            y_end = min(height, int(bottom_y) + 1)
            vertical_scores = [
                sum(is_wall_red(pixels[x, y]) for y in range(y_start, y_end))
                / max(1, y_end - y_start)
                for x in range(width)
            ]
            vertical_spans = _all_spans(
                vertical_scores, threshold=0.25, min_length=2
            )
            if len(vertical_spans) < 2:
                continue

            left_span = vertical_spans[0]
            right_span = vertical_spans[-1]
            left_x = (left_span[0] + left_span[1] - 1) / 2
            right_x = (right_span[0] + right_span[1] - 1) / 2
            wall_width = right_x - left_x
            if wall_width < width * 0.35:
                continue

            measured_ratio = wall_width / wall_height
            ratio_error = abs(log(measured_ratio / WALL_ASPECT_RATIO))
            if ratio_error > 0.12:
                continue

            center_x = (left_x + right_x) / 2
            center_y = (top_y + bottom_y) / 2
            correction = (WALL_ASPECT_RATIO / measured_ratio) ** 0.5
            corrected_width = wall_width * correction
            corrected_height = wall_height / correction
            bounds = (
                center_x - corrected_width / 2,
                center_y - corrected_height / 2,
                center_x + corrected_width / 2,
                center_y + corrected_height / 2,
            )
            candidates.append((ratio_error, bounds))

    if not candidates:
        return None
    return min(candidates, key=lambda candidate: candidate[0])[1]


def detect_stage_bounds(image: Image.Image) -> Bounds | None:
    """Find red 8:9 wall lines, then fall back to the largest colorful region."""
    original_width, original_height = image.size
    if original_width < 40 or original_height < 40:
        return None

    sample = image.convert("RGB")
    sample.thumbnail((720, 1000), Image.Resampling.BILINEAR)
    width, height = sample.size
    wall_bounds = _red_wall_bounds(sample)
    if wall_bounds is not None:
        scale_x = original_width / width
        scale_y = original_height / height
        scaled_bounds = (
            wall_bounds[0] * scale_x,
            wall_bounds[1] * scale_y,
            wall_bounds[2] * scale_x,
            wall_bounds[3] * scale_y,
        )
        return fit_stage_bounds(scaled_bounds, (original_width, original_height))

    pixels = sample.load()

    row_scores = [
        sum(_active_color(pixels[x, y]) for x in range(width)) / width
        for y in range(height)
    ]
    row_span = _largest_span(
        row_scores, threshold=0.08, min_length=max(24, int(height * 0.15))
    )
    if row_span is None:
        return None

    top, bottom = row_span
    row_count = bottom - top
    column_scores = [
        sum(_active_color(pixels[x, y]) for y in range(top, bottom)) / row_count
        for x in range(width)
    ]
    column_span = _largest_span(
        column_scores,
        threshold=0.10,
        min_length=max(12, int(width * 0.15)),
    )
    if column_span is None:
        return None

    left, right = column_span
    scale_x = original_width / width
    scale_y = original_height / height
    bounds = (
        left * scale_x,
        top * scale_y,
        right * scale_x,
        bottom * scale_y,
    )
    return fit_stage_bounds(bounds, (original_width, original_height))
