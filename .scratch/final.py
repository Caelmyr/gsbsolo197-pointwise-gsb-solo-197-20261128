import sys
sys.path.insert(0, '/workspace/.scratch')
from nets import CELLS, DIRS, fold, fold_net, is_valid, FACENAME, face_of
from itertools import combinations

# ---- canonical check: distinct free cube nets under rotation/reflection = 11 ----
def translate(p):
    mx = min(x for x, y in p); my = min(y for x, y in p)
    return frozenset((x-mx, y-my) for x, y in p)

def dihedral(p0):
    outs = set(); p = frozenset(p0)
    for _ in range(4):
        outs.add(translate(p))
        outs.add(translate(frozenset((-x, y) for x, y in p)))  # reflect
        p = frozenset((-y, x) for x, y in p)                   # rotate 90
    return outs


def canon(s):
    return min(tuple(sorted(o)) for o in dihedral(s))

def grow(n):
    shapes = {frozenset({(0, 0)})}
    for _ in range(n-1):
        nxt = set()
        for s in shapes:
            for x, y in s:
                for dx, dy in DIRS:
                    q = (x+dx, y+dy)
                    if q not in s:
                        nxt.add(translate(s | {q}))
        shapes = nxt
    return shapes

def folds_to_cube(poly):
    start = next(iter(poly))
    fr = {start: ((0,0,1),(1,0,0),(0,1,0))}
    st = [start]
    while st:
        cur = st.pop()
        for d in DIRS:
            nb = (cur[0]+d[0], cur[1]+d[1])
            if nb in poly and nb not in fr:
                fr[nb] = fold(fr[cur], d); st.append(nb)
    if len({v[0] for v in fr.values()}) != 6:
        return False
    ctr = {start: (0, 0, 1)}; seen = {start}; st = [start]
    while st:
        cur = st.pop()
        for d in DIRS:
            nb = (cur[0]+d[0], cur[1]+d[1])
            if nb in poly and nb not in seen:
                seen.add(nb); st.append(nb)
                ctr[nb] = tuple(ctr[cur][i] + fr[nb][0][i] - fr[cur][0][i] for i in range(3))
    return set(ctr.values()) == {(1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)}

free_nets = set()
for p in grow(6):
    if folds_to_cube(p):
        free_nets.add(canon(p))
print("free cube nets (expect 11):", len(free_nets), "-> simulator validated\n")

# ---- the 9 feasible sheet nets ----
valid = []
for combo in combinations(CELLS, 6):
    fr = is_valid(combo)
    if fr:
        valid.append((set(combo), fr))
valid.sort(key=lambda t: ''.join(sorted(t[0])))
PAN, STAMPS = set('ABCD'), set('EF')

def slot_map(fr):
    # card slots: row1 = Up,Front,Right ; row2 = Up,Right,Back
    inv = {fr[k][0]: k for k in fr}
    U,F,R,B = (0,1,0),(0,0,1),(1,0,0),(0,0,-1)
    L,Dn = (-1,0,0),(0,-1,0)
    return {'row1': [inv[U], inv[F], inv[R]],
            'row2': [inv[U], inv[R], inv[B]],
            'Left': inv[L], 'Down': inv[Dn]}

for combo, fr in valid:
    tags = []
    if PAN <= combo: tags.append("full A-B-C-D panorama ring on side walls")
    if STAMPS <= combo: tags.append("both stamps E&F kept")
    lost = (PAN|STAMPS) - combo
    sm = slot_map(fr)
    print("NET", ''.join(sorted(combo)))
    print("   fold:", ', '.join(f"{k}={face_of(fr,k)}" for k in sorted(combo)))
    print("   card row1 (顶/正/右):", sm['row1'], " row2 (顶/右转后):", sm['row2'],
          " 未拍位 左/底:", sm['Left'], sm['Down'])
    print("   keeps:", "; ".join(tags) if tags else "-(no full ring, not both stamps)",
          "| A-D/E-F lost:", ''.join(sorted(lost)) or "none", "\n")
