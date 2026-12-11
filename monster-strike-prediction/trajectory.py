"""Geometry for ideal, axis-aligned wall reflections."""

from __future__ import annotations

from math import hypot, isfinite

Point = tuple[float, float]
Bounds = tuple[float, float, float, float]
Segment = tuple[Point, Point]


def trace_reflections(
    bounds: Bounds,
    start: Point,
    direction: Point,
    bounce_count: int,
) -> list[Segment]:
    """Return ideal straight segments inside (left, top, right, bottom)."""
    left, top, right, bottom = bounds
    x, y = start
    dx, dy = direction

    values = (left, top, right, bottom, x, y, dx, dy)
    if not all(isfinite(value) for value in values):
        raise ValueError("Coordinates and direction must be finite numbers.")
    if right <= left or bottom <= top:
        raise ValueError("Bounds must have positive width and height.")
    if not left <= x <= right or not top <= y <= bottom:
        raise ValueError("The launch point must be inside the wall bounds.")
    if hypot(dx, dy) <= 1e-12:
        raise ValueError("Choose a direction other than zero.")
    if not 0 <= bounce_count <= 100:
        raise ValueError("Bounce count must be between 0 and 100.")

    length = hypot(dx, dy)
    dx /= length
    dy /= length
    segments: list[Segment] = []
    epsilon = 1e-9

    for _ in range(bounce_count):
        tx = float("inf")
        ty = float("inf")
        if dx > epsilon:
            tx = (right - x) / dx
        elif dx < -epsilon:
            tx = (left - x) / dx
        if dy > epsilon:
            ty = (bottom - y) / dy
        elif dy < -epsilon:
            ty = (top - y) / dy

        distance = min(tx, ty)
        if not isfinite(distance) or distance < -epsilon:
            break

        if distance <= epsilon:
            hit_x = abs(tx - distance) <= epsilon
            hit_y = abs(ty - distance) <= epsilon
            if hit_x:
                dx = -dx
            if hit_y:
                dy = -dy
            continue

        end = (x + dx * distance, y + dy * distance)
        end_x = min(right, max(left, end[0]))
        end_y = min(bottom, max(top, end[1]))
        segments.append(((x, y), (end_x, end_y)))
        x, y = end_x, end_y

        hit_x = abs(tx - distance) <= max(epsilon, distance * 1e-10)
        hit_y = abs(ty - distance) <= max(epsilon, distance * 1e-10)
        if hit_x:
            dx = -dx
        if hit_y:
            dy = -dy

    return segments
