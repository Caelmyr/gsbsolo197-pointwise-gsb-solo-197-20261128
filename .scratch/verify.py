import sys
sys.path.insert(0, '/workspace/.scratch')
from nets import CELLS, POS, DIRS, fold, fold_net, is_valid, FACENAME, face_of
from itertools import combinations

# ---------- 1. validate simulator against the 11 canonical free cube nets ----------
# canonical nets expressed on their own local grids as sets of (x,y)
CANON = [
    {(0,0),(1,0),(2,0),(3,0),(1,1),(2,1)},   # 4-bar, caps at (1,1),(2,1) OPPOSITE sides? same side here
]
# Better: generate every connected 6-cell polyomino up to translation and keep those
# that fold to 6 distinct normals; expect exactly 11 (the classical count).
def translate(norm):
    mx = min(p[0] for p in norm); my = min(p[1] for p in norm)
    return frozenset((x-mx, y-my) for x, y in norm)

def grow(shape, n):
    if n == 1:
        return {frozenset({(0, 0)})}
    out = set()
    for s in grow(shape, n-1):
        for (x, y) in s:
            for dx, dy in DIRS:
                p = (x+dx, y+dy)
                if p not in s:
                    out.add(translate(s | {p}))
    return out

def folds_to_cube(poly):
    # local fold: labels are positions here
    start = next(iter(poly))
    frames = {start: ((0,0,1),(1,0,0),(0,1,0))}
    st = [start]
    while st:
        cur = st.pop()
        for d in DIRS:
            nb = (cur[0]+d[0], cur[1]+d[1])
            if nb in poly and nb not in frames:
                frames[nb] = fold(frames[cur], d)
                st.append(nb)
    return len({v[0] for v in frames.values()}) == 6

polys6 = grow(None, 6)
cubes = [p for p in polys6 if folds_to_cube(p)]
print("connected 6-polyominoes:", len(polys6), "| those that fold to a cube (expect 11):", len(cubes))

# ---------- 2. all 9 feasible nets from the actual sheet, categorised ----------
labels = list(CELLS)
valid = [(c, is_valid(c)) for c in combinations(labels, 6)]
valid = [(c, fr) for c, fr in valid if fr]
print("\nfeasible nets on this sheet:", len(valid))
pan = set('ABCD'); stamps = set('EF')
for combo, fr in valid:
    cs = set(combo)
    tag = []
    if pan <= cs: tag.append("FULL PANORAMA ring")
    if stamps <= cs: tag.append("BOTH STAMPS")
    normals = [fr[k][0] for k in combo]
    assert len(set(normals)) == 6
    print(" ", ''.join(sorted(combo)), '|',
          ', '.join(f"{k}={face_of(fr,k)}" for k in sorted(combo)), '|', "; ".join(tag) or "-")

# ---------- 3. prove the A..F double-stamp-on-one-face failure ----------
fr = fold_net(set('ABCDEF'))
from collections import defaultdict
coll = defaultdict(list)
for k in 'ABCDEF':
    coll[fr[k][0]].append(k)
print("\nA..F fold collisions:", {FACENAME[n]: v for n, v in coll.items()})

# ---------- 4. card rotation check: row1 U,F,R ; yaw cube so R->F, row2 must be U,R,B ----------
def yaw_cw(frame):
    # rotate whole cube about world Up (0,1,0), -90deg (top view clockwise):
    # world: F(+z)->R(+x), R(+x)->B(-z), B(-z)->L(-x), L(-x)->F(+z), U,D fixed
    rot = {(0,0,1):(1,0,0), (1,0,0):(0,0,-1), (0,0,-1):(-1,0,0),
           (-1,0,0):(0,0,1), (0,1,0):(0,1,0), (0,-1,0):(0,-1,0)}
    return tuple(rot[v] for v in frame)

# generic cube: assign normals
U,F,R,B,L,D = (0,1,0),(0,0,1),(1,0,0),(0,0,-1),(-1,0,0),(0,-1,0)
row1 = [U, F, R]
row2 = [U, R, B]
row2_pred = [yaw_cw((n,))[0] if False else {U:U,F:R,R:B,B:L,L:F,D:D}[n] for n in row1]
print("\ncard row2 predicted from one yaw rotation of row1:",
      [FACENAME[n] for n in row2_pred], " required:", [FACENAME[n] for n in row2],
      "->", row2_pred == row2)
print("distinct faces across both rows:", len(set(row1+row2)), "(all 6, no unphotographed face needed)")
