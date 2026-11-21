"""Pure-Python helpers for BlenderProps build scripts.

Nothing here imports bpy, so these functions run in plain Python and in unit tests.
Hinge chains live in the XZ plane and bend about the Y axis. A chain advances along
-X (direction=-1, the default) or +X; a positive angle lifts the chain towards +Z.
"""
import math


def smootherstep(x):
    """Ken Perlin's smootherstep on [0, 1], clamped."""
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def lin(a, b, n):
    """n evenly spaced values from a to b inclusive."""
    if n < 2:
        return [a]
    return [a + (b - a) * i / (n - 1) for i in range(n)]


def merge_sorted(*lists, eps=1e-6):
    """Sorted union of coordinate lists, dropping near-duplicates."""
    out = []
    for v in sorted(v for values in lists for v in values):
        if not out or abs(v - out[-1]) > eps:
            out.append(v)
    return out


def semicircle_strip_width(closed_gap, segments):
    """Flat width of a strip that curls into a regular half polygon spanning closed_gap.

    A book spine of this width, split into `segments` bones that each turn pi/segments,
    joins two boards whose mid-planes are closed_gap apart.
    """
    return closed_gap * segments * math.sin(math.pi / (2 * segments))


def direction(angle, sign=-1):
    return (sign * math.cos(angle), math.sin(angle))


def integrate_path(start, length, angle_fn, steps=480, sign=-1):
    """Polyline of a curve with tangent angle angle_fn(u), u in [0, 1], starting at start=(x, z)."""
    pts = [tuple(start)]
    angs = [angle_fn(0.0)]
    ds = length / steps
    for i in range(steps):
        am = angle_fn((i + 0.5) / steps)
        dx, dz = direction(am, sign)
        x, z = pts[-1]
        pts.append((x + ds * dx, z + ds * dz))
        angs.append(angle_fn((i + 1) / steps))
    return pts, angs


def sample_path(pts, angs, u):
    """Point and tangent angle at parameter u in [0, 1] of an integrate_path polyline."""
    f = min(max(u, 0.0), 1.0) * (len(pts) - 1)
    i = min(int(f), len(pts) - 2)
    r = f - i
    x = pts[i][0] * (1 - r) + pts[i + 1][0] * r
    z = pts[i][1] * (1 - r) + pts[i + 1][1] * r
    a = angs[i] * (1 - r) + angs[i + 1] * r
    return x, z, a


def chain_from_points(heads, sign=-1):
    """Bone lengths and absolute angles of a chain through the given head points."""
    lengths, angles = [], []
    for (x0, z0), (x1, z1) in zip(heads, heads[1:]):
        lengths.append(math.dist((x0, z0), (x1, z1)))
        angles.append(math.atan2(z1 - z0, sign * (x1 - x0)))
    return lengths, angles


def chain_heads(start, lengths, angles, sign=-1):
    """Head positions of a chain with the given absolute angles (len(lengths) + 1 points)."""
    heads = [tuple(start)]
    for length, a in zip(lengths, angles):
        dx, dz = direction(a, sign)
        x, z = heads[-1]
        heads.append((x + length * dx, z + length * dz))
    return heads


def lerp(a, b, t):
    return a + (b - a) * t


def curl_angles(segments, total=math.pi):
    """Absolute angles of a chain curled evenly by `total` (bone k turns by total/segments)."""
    return [(k + 0.5) * total / segments for k in range(segments)]


class ChainWeights:
    """Linear (tent) skin weights along one coordinate.

    controls: [(coordinate, bone_name), ...]. Weight is 1 for the bone at a control point
    and blends linearly to the neighbouring control; beyond the ends the end bone gets 1.
    """

    def __init__(self, controls):
        self.controls = sorted(controls, key=lambda c: c[0])

    def __call__(self, s):
        c = self.controls
        if s <= c[0][0]:
            return {c[0][1]: 1.0}
        if s >= c[-1][0]:
            return {c[-1][1]: 1.0}
        for (s0, b0), (s1, b1) in zip(c, c[1:]):
            if s0 <= s <= s1:
                r = (s - s0) / (s1 - s0)
                if b0 == b1:
                    return {b0: 1.0}
                return {b0: 1.0 - r, b1: r}
        return {c[-1][1]: 1.0}


def pendulum(pivot_x, lengths, weights, fps, zeta=0.12, gravity=9.81, substeps=16, limit=0.6):
    """Damped pendulum hanging from a pivot that moves along X, one value per frame.

    pivot_x: pivot X position per frame (metres); lengths: hanging length per frame;
    weights: 0..1 per frame, how much of the swing to apply (0 while the part rests).
    Returns the rotation about +Y (radians) to apply to a bone hanging straight down.
    """
    dt = 1.0 / fps
    n = len(pivot_x)
    acc = [0.0] * n
    for i in range(1, n - 1):
        acc[i] = (pivot_x[i + 1] - 2 * pivot_x[i] + pivot_x[i - 1]) / dt ** 2
    phi = om = 0.0
    out = []
    for i in range(n):
        length = max(lengths[i], 1e-3)
        w0 = math.sqrt(gravity / length)
        damp = 2 * zeta * w0
        h = dt / substeps
        for _ in range(substeps):
            om += (-(gravity / length) * math.sin(phi) - (acc[i] / length) * math.cos(phi) - damp * om) * h
            phi += om * h
        phi = min(max(phi, -limit), limit)
        out.append(-phi * min(max(weights[i], 0.0), 1.0))
    return out
