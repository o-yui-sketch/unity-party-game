"""Geometry for ideal, axis-aligned wall and block reflections."""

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
    blocks: tuple[Bounds, ...] = (),
) -> list[Segment]:
    """Return ideal straight segments with reflections at walls and blocks."""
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
    for index, block in enumerate(blocks):
        block_left, block_top, block_right, block_bottom = block
        if not all(isfinite(value) for value in block):
            raise ValueError("Block bounds must be finite numbers.")
        if block_right <= block_left or block_bottom <= block_top:
            raise ValueError("Blocks must have positive width and height.")
        if (
            block_left < left
            or block_top < top
            or block_right > right
            or block_bottom > bottom
        ):
            raise ValueError("Blocks must be inside the wall bounds.")
        for other in blocks[:index]:
            if (
                max(block_left, other[0]) < min(block_right, other[2])
                and max(block_top, other[1]) < min(block_bottom, other[3])
            ):
                raise ValueError("Reflective blocks must not overlap.")
        if block_left < x < block_right and block_top < y < block_bottom:
            raise ValueError("The launch point must not be inside a reflective block.")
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
        collisions: list[tuple[float, bool, bool]] = []
        if dx > epsilon:
            collisions.append(((right - x) / dx, True, False))
        elif dx < -epsilon:
            collisions.append(((left - x) / dx, True, False))
        if dy > epsilon:
            collisions.append(((bottom - y) / dy, False, True))
        elif dy < -epsilon:
            collisions.append(((top - y) / dy, False, True))

        for block in blocks:
            block_left, block_top, block_right, block_bottom = block
            if dx > epsilon and x <= block_left + epsilon:
                distance = (block_left - x) / dx
                hit_y = y + dy * distance
                if (
                    distance >= -epsilon
                    and block_top - epsilon <= hit_y <= block_bottom + epsilon
                ):
                    collisions.append((distance, True, False))
            elif dx < -epsilon and x >= block_right - epsilon:
                distance = (block_right - x) / dx
                hit_y = y + dy * distance
                if (
                    distance >= -epsilon
                    and block_top - epsilon <= hit_y <= block_bottom + epsilon
                ):
                    collisions.append((distance, True, False))

            if dy > epsilon and y <= block_top + epsilon:
                distance = (block_top - y) / dy
                hit_x = x + dx * distance
                if (
                    distance >= -epsilon
                    and block_left - epsilon <= hit_x <= block_right + epsilon
                ):
                    collisions.append((distance, False, True))
            elif dy < -epsilon and y >= block_bottom - epsilon:
                distance = (block_bottom - y) / dy
                hit_x = x + dx * distance
                if (
                    distance >= -epsilon
                    and block_left - epsilon <= hit_x <= block_right + epsilon
                ):
                    collisions.append((distance, False, True))

        distance = min(
            (collision[0] for collision in collisions if collision[0] >= -epsilon),
            default=float("inf"),
        )
        if not isfinite(distance) or distance < -epsilon:
            break

        hit_x = any(
            collision[1]
            and abs(collision[0] - distance) <= max(epsilon, distance * 1e-10)
            for collision in collisions
        )
        hit_y = any(
            collision[2]
            and abs(collision[0] - distance) <= max(epsilon, distance * 1e-10)
            for collision in collisions
        )
        if distance <= epsilon:
            if hit_x:
                dx = -dx
            if hit_y:
                dy = -dy
            if not hit_x and not hit_y:
                break
            continue

        end = (x + dx * distance, y + dy * distance)
        end_x = min(right, max(left, end[0]))
        end_y = min(bottom, max(top, end[1]))
        segments.append(((x, y), (end_x, end_y)))
        x, y = end_x, end_y

        if hit_x:
            dx = -dx
        if hit_y:
            dy = -dy

    return segments
