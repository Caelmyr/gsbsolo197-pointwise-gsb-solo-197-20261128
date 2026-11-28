import sys
sys.path.insert(0, '/workspace/.scratch')
from nets import CELLS, is_valid, face_of, fold_net
from itertools import combinations

# ================= simulator self-check (classical cube-net count) =================
# (validated separately in orbits3.py: 64 fixed orientations -> exactly 11 free nets)

# ================= 1. every feasible 6-cell cut on this sheet =================
valid = []
for combo in combinations(CELLS, 6):
    fr = is_valid(combo)
    if fr:
        valid.append((set(combo), fr))
valid.sort(key=lambda t: ''.join(sorted(t[0])))
PAN, STAMPS = set('ABCD'), set('EF')
assert len(valid) == 9

# deterministic slot map using world face normals
U,F,R,B,L,Dn = (0,1,0),(0,0,1),(1,0,0),(0,0,-1),(-1,0,0),(0,-1,0)

def slots(fr):
    inv = {fr[k][0]: k for k in fr}
    return {'row1_TFR': [inv[U], inv[F], inv[R]],     # 顶 正 右
            'row2_TRB': [inv[U], inv[R], inv[B]],     # 顶 + 右转正 + 背
            'unshot':  {'Left': inv[L], 'Down': inv[Dn]}}

print("================ ALL 9 FEASIBLE NETS ================")
for combo, fr in valid:
    sm = slots(fr)
    tags = []
    if PAN <= combo: tags.append("full A-B-C-D ring")
    if STAMPS <= combo: tags.append("both stamps E,F")
    lost = ''.join(sorted((PAN | STAMPS) - combo))
    print(f"{''.join(sorted(combo))}: " + " ".join(f"{k}={face_of(fr,k)}" for k in sorted(combo)))
    print(f"    row1(T,F,R)={sm['row1_TFR']}  row2(T,R,B)={sm['row2_TRB']}  "
          f"unshot={sm['unshot']}  [{' ; '.join(tags) or 'neither'}]  lost={lost or '-'}")

# ================= 2. impossibility of keeping BOTH goals on one box =================
print("\n================ WHY A..F (both stamps + full ring) CANNOT FOLD ================")
fr = fold_net(set('ABCDEF'))
from collections import defaultdict
coll = defaultdict(list)
for k in 'ABCDEF':
    coll[fr[k][0]].append(k)
for n, v in coll.items():
    print(f"   {n}: {v}")
print("   E and F both fold onto the same cube face -> one face occupied by two")
print("   pieces, so a six-face cube cannot use all of A,B,C,D,E,F at once.")

# ================= 3. recommended boxes =================
ring_nets = [(c, fr) for c, fr in valid if PAN <= c]
stamp_nets = [(c, fr) for c, fr in valid if STAMPS <= c]
print("\n================ FULL-PANORAMA BOXES (keep A,B,C,D side ring) ================")
for combo, fr in ring_nets:
    sm = slots(fr)
    stamp = sorted(STAMPS & combo)
    stamp_note = (f"kept stamp {stamp[0]}=Top, G=Bottom; dropped {sorted(STAMPS-combo)[0]}"
                  if stamp else f"no stamp (Top={sm['row1_TFR'][0]}), both E and F dropped")
    print(f"  CUT {sorted(combo)}: ring A-B-C-D = four side walls (F,R,B,L). {stamp_note}.")
    print(f"     card row1 {sm['row1_TFR']} | row2 {sm['row2_TRB']} | unshot {sm['unshot']}")

print("\n================ BOTH-STAMP BOXES (keep E and F) ================")
for combo, fr in stamp_nets:
    sm = slots(fr)
    print(f"  CUT {sorted(combo)}: E={face_of(fr,'E')}, F={face_of(fr,'F')}. "
          f"Panorama cells kept: {sorted(combo & PAN)} (missing {sorted(PAN-combo)}).")
    print(f"     card row1 {sm['row1_TFR']} | row2 {sm['row2_TRB']} | unshot {sm['unshot']}")

# ================= 4. card two-row geometry check (same folded cube, one yaw) =================
print("\n================ CARD TWO-ROW CHECK ================")
# yaw about Up, turning the old Right face to Front: F->R->B->L->F
yaw = {U: U, Dn: Dn, F: R, R: B, B: L, L: F}
row1 = [U, F, R]
predicted_row2 = [yaw[n] for n in row1]
required_row2 = [U, R, B]
print("row1 normals      :", [n for n in row1])
print("after one yaw     :", predicted_row2, " required row2:", required_row2,
      "->", "CONSISTENT" if predicted_row2 == required_row2 else "MISMATCH")
shot = set(row1 + required_row2)
print("faces actually photographed:", sorted(shot), "=", len(shot),
      "faces; never photographed:", [n for n in (U, F, R, B, L, Dn) if n not in shot])
