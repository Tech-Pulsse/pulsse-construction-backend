"""
Shape checks for zones. Points are [x, y] with 0 <= x, y <= 1 (share of the
picture's width and height), rounded to 6 decimals.

    polygon (danger, work, crane, muster, ignore)   3 to 50 points, enclosing some area, edges not crossing
    count_line                              exactly 2 different points
"""

from rest_framework.serializers import ValidationError

MAX_POLYGON_POINTS = 50
DECIMALS = 6


def _point(value, index):
    if (
        not isinstance(value, (list, tuple)) or len(value) != 2
        or not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)
    ):
        raise ValidationError(f'Point {index + 1} must be [x, y] numbers.')
    x, y = value
    if not (0 <= x <= 1 and 0 <= y <= 1):
        raise ValidationError(f'Point {index + 1} must be inside the picture: x and y from 0 to 1.')
    return [round(float(x), DECIMALS), round(float(y), DECIMALS)]


def clean_points(value):
    if not isinstance(value, list):
        raise ValidationError('Must be a list of [x, y] points.')
    return [_point(point, index) for index, point in enumerate(value)]


def _area(points):
    """Polygon area (shoelace formula). 0 when all points sit on one line."""
    total = 0.0
    for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
        total += x1 * y2 - x2 * y1
    return abs(total) / 2


def _orientation(a, b, c):
    value = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return 0 if abs(value) < 1e-12 else (1 if value > 0 else -1)


def _on_segment(a, b, c):
    """c lies on segment a-b (given the three are on one line)."""
    return min(a[0], b[0]) <= c[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= c[1] <= max(a[1], b[1])


def _segments_touch(p1, p2, p3, p4):
    o1, o2 = _orientation(p1, p2, p3), _orientation(p1, p2, p4)
    o3, o4 = _orientation(p3, p4, p1), _orientation(p3, p4, p2)
    if o1 != o2 and o3 != o4:
        return True
    return (
        (o1 == 0 and _on_segment(p1, p2, p3)) or (o2 == 0 and _on_segment(p1, p2, p4))
        or (o3 == 0 and _on_segment(p3, p4, p1)) or (o4 == 0 and _on_segment(p3, p4, p2))
    )


def _crosses_itself(points):
    """True if two edges that are not neighbours meet: a twisted shape like a bow tie."""
    edges = list(zip(points, points[1:] + points[:1]))
    count = len(edges)
    for i in range(count):
        for j in range(i + 2, count):
            if i == 0 and j == count - 1:
                continue  # the first and last edges share the first point
            if _segments_touch(*edges[i], *edges[j]):
                return True
    return False


def validate_polygon(points):
    if not 3 <= len(points) <= MAX_POLYGON_POINTS:
        raise ValidationError(f'An area needs 3 to {MAX_POLYGON_POINTS} points.')
    if _area(points) == 0:
        raise ValidationError('The points enclose no area. Spread them out.')
    if _crosses_itself(points):
        raise ValidationError('The edges of the area cross each other. Click the points in order around it.')


def validate_line(points):
    if len(points) != 2:
        raise ValidationError('A count line needs exactly 2 points.')
    if points[0] == points[1]:
        raise ValidationError('The 2 points of a count line must be different.')
