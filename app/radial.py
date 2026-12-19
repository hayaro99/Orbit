"""Deterministic radial placement. Directions affect drawing, not graph distances."""

from collections import deque
from math import ceil, hypot, pi, sqrt
from random import Random
from statistics import median

# Tune this value in logical pixels, then restart Orbit and click Arrange.
# Smaller gaps pack bubbles closer. Larger values leave more room for links.
BUBBLE_GAP = 18.0


def distances(root, adj):
    d = {root: 0}
    q = deque([root])
    while q:
        u = q.popleft()
        for v in adj[u]:
            if v not in d:
                d[v] = d[u] + 1
                q.append(v)
    return d


def crossings(pos, edges, cutoff=10**9):
    """Count proper intersections of open straight segments."""
    segments = []
    count = 0
    for a, b in edges:
        x, y = pos[a]
        u, v = pos[b]
        left, right = min(x, u), max(x, u)
        top, bottom = min(y, v), max(y, v)
        for l, r, t, h, i, j, p, q, s, w in segments:
            if right < l or r < left or bottom < t or h < top or i in (a, b) or j in (a, b):
                continue
            if ((u - x) * (q - y) - (v - y) * (p - x)) * (
                (u - x) * (w - y) - (v - y) * (s - x)
            ) >= -1e-6:
                continue
            if ((s - p) * (y - q) - (w - q) * (x - p)) * (
                (s - p) * (v - q) - (w - q) * (u - p)
            ) < -1e-6:
                count += 1
                if count > cutoff:
                    return count
        segments.append((left, right, top, bottom, a, b, x, y, u, v))
    return count


def _ray(theta, aspect):
    """Space directions by box clearance along the ellipse, starting at the top.

    Equal angle steps crowd wide bubbles at the poles. In each quadrant, measure
    arc length by whichever of x / width or y / height changes faster. The two
    pieces are sine and cosine, so we can invert them directly.
    """
    quadrant, fraction = divmod((theta + pi / 2) / (pi / 2), 1.0)
    if quadrant % 2:
        fraction = 1 - fraction
    length = hypot(1, aspect)
    distance = fraction * length
    if distance <= aspect**2 / length:
        x = distance / aspect
        y = sqrt(max(0, 1 - x * x))
    else:
        y = length - distance
        x = sqrt(max(0, 1 - y * y))
    return (-x if quadrant % 4 >= 2 else x), (y if quadrant % 4 in (1, 2) else -y) * aspect


def _component(ns, adj, keys, root):
    if len(keys) == 1:
        return {keys[0]: (0.0, 0.0)}
    if root not in keys:

        def score(k):
            d = distances(k, adj)
            return max(d.values()), sum(d.values()), -len(adj[k])

        root = min(keys, key=score)
    depth = distances(root, adj)
    children = {u: [] for u in keys}
    levels = [[] for _ in range(max(depth.values()) + 1)]
    for u in depth:
        levels[depth[u]].append(u)
        if u != root:
            parent = min((v for v in adj[u] if depth[v] < depth[u]), key=lambda v: len(children[v]))
            children[parent].append(u)
    # Fit the rings to the typical aspect ratio of this component. Dimensions
    # include the outline and half the desired clearance on each side.
    bounds = {
        k: (
            (ns[k]["w"] + ns[k]["weight"] + BUBBLE_GAP) / 2,
            (ns[k]["h"] + ns[k]["weight"] + BUBBLE_GAP) / 2,
        )
        for k in keys
    }
    aspect = max(0.35, min(2.5, sqrt(median(h / w for w, h in bounds.values()))))
    space = {}
    radius = {k: max(w, h / aspect) for k, (w, h) in bounds.items()}
    for u in reversed(depth):
        space[u] = max(radius[u], sum(space[v] for v in children[u]))
    edges = [(u, v) for u in keys for v in adj[u] if u < v]

    def place():
        theta = {root: 0}
        sectors = {root: (-pi / 2, 2 * pi)}
        for u in depth:
            if not children[u]:
                continue
            start, span = sectors[u]
            total = sum(space[v] for v in children[u])
            widths = [space[v] / total * span for v in children[u]]
            # No child wedge wider than a half-plane when siblings exist.
            if len(widths) > 1 and max(widths) > pi:
                factor = (span - pi) / (span - max(widths))
                widths = [pi if a > pi else a * factor for a in widths]
            if u == root:
                start -= widths[0] / 2
            for v, w in zip(children[u], widths):
                theta[v] = start + w / 2
                # A sole child must grow away from the root, never around it.
                local_span = min(w, pi) if u == root else w
                sectors[v] = (theta[v] - local_span / 2, local_span)
                start += w
        pos = {root: (0.0, 0.0)}
        for row in levels[1:]:
            # For two bubbles on the same ring, separating their bounding
            # boxes on either axis suffices. Solve for the minimum radius.
            rays = {u: _ray(theta[u], aspect) for u in row}
            ring = 0
            for i, u in enumerate(row):
                dx, dy = rays[u]
                w, h = bounds[u]
                for v in row[:i]:
                    vx, vy = rays[v]
                    vw, vh = bounds[v]
                    ring = max(
                        ring,
                        min(
                            (w + vw) / max(abs(dx - vx), 1e-12),
                            (h + vh) / max(abs(dy - vy), 1e-12),
                        ),
                    )

                # Project the inner boxes onto this ray's outward normal in
                # circular coordinates. Keep the new box beyond their support.
                nx, ny = dx, dy / (aspect * aspect)
                for v, (x, y) in pos.items():
                    vw, vh = bounds[v]
                    ring = max(ring, x * nx + y * ny + (w + vw) * abs(nx) + (h + vh) * abs(ny))
            for u, (dx, dy) in rays.items():
                pos[u] = ring * dx, ring * dy
        return pos

    best = place()
    if len(edges) == len(keys) - 1 or len(edges) > 500:
        return best
    # Improve a general graph by swapping adjacent or distant branches. Preserve
    # each subtree's angular interval. A seed keeps repeated arrangements stable.
    rng = Random(21)
    groups = [row for row in children.values() if len(row) > 1]

    def cost(pos, limit):
        return (
            crossings(pos, edges, limit),
            sum(hypot(pos[a][0] - pos[b][0], pos[a][1] - pos[b][1]) for a, b in edges),
        )

    score = cost(best, 10**9)
    for _ in range(min(300, 3_000_000 // len(edges) ** 2)):
        if not groups or score[0] == 0:
            break
        row = rng.choice(groups)
        i, j = rng.sample(range(len(row)), 2)
        row[i], row[j] = row[j], row[i]
        candidate = place()
        s = cost(candidate, score[0])
        if s < score:
            best, score = candidate, s
        else:
            row[i], row[j] = row[j], row[i]
    return best


def arrange(m):
    ns = m["nodes"]
    adj = {u: [] for u in ns}
    for e in m["edges"]:
        a, b = e["a"], e["b"]
        adj[a].append(b)
        adj[b].append(a)
    left = set(ns)
    parts = []
    for u in ns:
        if u in left:
            group = list(distances(u, adj))
            left.difference_update(group)
            parts.append(group)
    parts.sort(key=lambda g: (m["root"] not in g, -len(g)))
    width = max(1, ceil(sqrt(len(parts))))
    x = y = row_height = 0
    for i, group in enumerate(parts):
        pos = _component(ns, adj, group, m["root"])
        if len(parts) > 1:
            if i and i % width == 0:
                x, y, row_height = 0, y + row_height + 2 * BUBBLE_GAP, 0
            x0 = min(p[0] - (ns[k]["w"] + ns[k]["weight"]) / 2 for k, p in pos.items())
            x1 = max(p[0] + (ns[k]["w"] + ns[k]["weight"]) / 2 for k, p in pos.items())
            y0 = min(p[1] - (ns[k]["h"] + ns[k]["weight"]) / 2 for k, p in pos.items())
            y1 = max(p[1] + (ns[k]["h"] + ns[k]["weight"]) / 2 for k, p in pos.items())
            pos = {k: (a + x - x0, b + y - y0) for k, (a, b) in pos.items()}
            row_height = max(row_height, y1 - y0)
            x += x1 - x0 + 2 * BUBBLE_GAP
        for k, (a, b) in pos.items():
            ns[k].update(x=round(a, 3), y=round(b, 3))
    for e in m["edges"]:
        e["bend"] = 0
