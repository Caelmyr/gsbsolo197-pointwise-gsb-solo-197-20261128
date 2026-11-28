# Exact cube-net folder: BFS over grid cells, tracking each folded face's
# outward normal n, and in-plane right r / up u unit vectors (world frame).
from itertools import combinations

# sheet cells: label -> (col,row); x=14+12c, y=12+12r
CELLS = {
    'H': (1, 0),
    'E': (0, 1), 'I': (1, 1), 'F': (2, 1),
    'A': (0, 2), 'B': (1, 2), 'C': (2, 2), 'D': (3, 2),
    'G': (1, 3),
}
POS = {v: k for k, v in CELLS.items()}
DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1)]


def neg(v):
    return tuple(-x for x in v)


def fold(frame, d):
    n, r, u = frame
    if d == (0, 1):      # neighbour below (sheet +y), folds toward viewer: bottom face
        return (neg(u), r, n)
    if d == (0, -1):     # neighbour above: top face
        return (u, r, neg(n))
    if d == (1, 0):      # neighbour right: right face
        return (r, neg(n), u)
    if d == (-1, 0):     # neighbour left: left face
        return (neg(r), n, u)


def fold_net(labels):
    labels = set(labels)
    start = 'B' if 'B' in labels else sorted(labels)[0]  # deterministic anchor
    frames = {start: ((0, 0, 1), (1, 0, 0), (0, 1, 0))}  # n,r,u; print on +z (Front)
    stack = [start]
    while stack:
        cur = stack.pop()
        c = CELLS[cur]
        for d in DIRS:
            nb = POS.get((c[0] + d[0], c[1] + d[1]))
            if nb is None or nb not in labels or nb in frames:
                continue
            frames[nb] = fold(frames[cur], d)
            stack.append(nb)
    return frames


def connected(labels):
    labels = set(labels)
    seen = {next(iter(labels))}
    stack = list(seen)
    while stack:
        cur = stack.pop()
        c = CELLS[cur]
        for d in DIRS:
            nb = POS.get((c[0] + d[0], c[1] + d[1]))
            if nb in labels and nb not in seen:
                seen.add(nb)
                stack.append(nb)
    return seen == labels


def _add(a, b):
    return tuple(x + y for x, y in zip(a, b))


def _sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def fold_centers(frames):
    # adjacent folded faces: center_nb - center_cur = n_nb - n_cur (unit half-width)
    start = 'B' if 'B' in frames else sorted(frames)[0]
    ctr = {start: (0, 0, 1)}
    # BFS in same spanning order as fold_net
    seen = {start}
    stack = [start]
    while stack:
        cur = stack.pop()
        c = CELLS[cur]
        for d in DIRS:
            nb = POS.get((c[0] + d[0], c[1] + d[1]))
            if nb is None or nb not in frames or nb in seen:
                continue
            seen.add(nb)
            stack.append(nb)
            ctr[nb] = _add(ctr[cur], _sub(frames[nb][0], frames[cur][0]))
    return ctr


AXIS_CENTERS = {(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)}


def is_valid(labels):
    labels = set(labels)
    if not connected(labels):
        return None
    fr = fold_net(labels)
    if len({v[0] for v in fr.values()}) != 6:  # two faces share a cube face -> overlap
        return None
    if set(fold_centers(fr).values()) != AXIS_CENTERS:  # full geometric closure
        return None
    return fr


FACENAME = {(0, 0, 1): 'Front', (0, 0, -1): 'Back', (0, 1, 0): 'Up',
            (0, -1, 0): 'Down', (1, 0, 0): 'Right', (-1, 0, 0): 'Left'}


def face_of(fr, label):
    return FACENAME[fr[label][0]]


if __name__ == '__main__':
    labels = list(CELLS)
    valid = []
    for combo in combinations(labels, 6):
        fr = is_valid(combo)
        if fr:
            valid.append((combo, fr))
    print("valid cube nets among 6-subsets of the 9 cells:", len(valid))
    for combo, fr in valid:
        mapping = ', '.join(f"{k}={face_of(fr, k)}" for k in combo)
        print(" ", ''.join(combo), "->", mapping)

    print("\nFold of the wanted A..F set:")
    fr = fold_net({'A', 'B', 'C', 'D', 'E', 'F'})
    for k in 'ABCDEF':
        print(" ", k, "-> normal", FACENAME[fr[k][0]])
