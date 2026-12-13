from pygame import Vector2 as V


def trim_edge(a, b, r, s):
    v = V(b) - a
    if v.length() <= r + s:
        return None
    v.normalize_ip()
    return V(a) + v * r, V(b) - v * s


def flow_points(a, b, t, m, limit=12, spacing=55, speed=32):
    if m <= 0:
        return
    a, b = V(a), V(b)
    d = a.distance_to(b)
    if d < 12:
        return
    count = min(limit, 1 + int(d / spacing))
    for i in range(count):
        yield a.lerp(b, (i / count + t * (speed + min(m, 120) * 0.4) / d) % 1)
