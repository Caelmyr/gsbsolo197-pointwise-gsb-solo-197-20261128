import sys
sys.path.insert(0, '/workspace/.scratch')
from nets import CELLS, is_valid, face_of, fold_net

def center_xy(label):
    c, r = CELLS[label]
    return (14 + 12*c, 12 + 12*r)

# anchor every fold with B=Front for a stable world frame
def normals_of(combo):
    fr = fold_net(set(combo))
    return {k: fr[k][0] for k in combo}

RING = ['A', 'B', 'C', 'D']
N = {'U': (0,1,0), 'F': (0,0,1), 'R': (1,0,0), 'B': (0,0,-1),
     'L': (-1,0,0), 'D': (0,-1,0)}

# ---- pick the panorama box that keeps one stamp (E), i.e. cut A B C D E G ----
combo = ['A','B','C','D','E','G']
nm = normals_of(combo)
print("cut cells + original center (x,y):")
for k in combo:
    print("  ", k, center_xy(k), "->", nm[k])

# 1) six distinct faces, full closure already guaranteed by is_valid
assert is_valid(combo) is not None
assert len({nm[k] for k in combo}) == 6

# 2) panorama ring occupies the four side walls in original cyclic order A-B-C-D
side = [nm[k] for k in RING]
assert set(side) == {N['F'], N['R'], N['B'], N['L']}
# follow front->right->back->left using the cube yaw cycle
cycle = {N['F']: N['R'], N['R']: N['B'], N['B']: N['L'], N['L']: N['F']}
order, cur = [], nm['B']
for _ in range(4):
    order.append(cur); cur = cycle[cur]
traversed = [k for n in order for k in RING if nm[k] == n]
print("side-wall traversal labels (starting at front B):", traversed)
# rotate to start at A; must read A,B,C,D -> original panoramic cycle preserved
start = traversed.index('A')
cyclic = traversed[start:] + traversed[:start]
assert cyclic == RING

# 3) E=top, G=bottom; F excluded
assert nm['E'] == N['U'] and nm['G'] == N['D'] and 'F' not in combo

# 4) card points: row1 y=24 ; row2 y=42 ; x = 20,42,64
pts = [(20,24),(42,24),(64,24),(20,42),(42,42),(64,42)]
inv = {v: k for k, v in CELLS.items()}
labels_at = []
for (x, y) in pts:
    c, r = (x-14)//12, (y-12)//12
    labels_at.append(inv[(c, r)])
print("card six photos -> original cells:", labels_at)
slots1, slots2 = labels_at[:3], labels_at[3:]
print("row1 顶/正/右 =", slots1, " row2 顶/右转正/背 =", slots2)
# geometric slot expectations for this box
expect1 = [k for n in (N['U'], N['F'], N['R']) for k in combo if nm[k] == n]
expect2 = [k for n in (N['U'], N['R'], N['B']) for k in combo if nm[k] == n]
assert slots1 == expect1 and slots2 == expect2
print("matches one-yaw card geometry:", slots1 == ['E','B','C'], slots2 == ['E','C','D'])
# faces that never appear on the card
shot = set(slots1 + slots2)
print("photographed pieces:", sorted(shot), "| never photographed:",
      [k for k in combo if k not in shot], "(Left, Down)")

# 5) why keeping both stamps is impossible
af = normals_of(['A','B','C','D','E','F'])
assert af['E'] == af['F']
print("E and F fold onto the SAME face:", af['E'])
print("\nALL ASSERTIONS PASSED")
