import sys
sys.path.insert(0, '/workspace/.scratch')
from nets import CELLS, is_valid, face_of
from itertools import combinations

# Card slots and the ORIGINAL cell found at each photographed point (x,y).
# x=64 -> grid col 4 -> empty (no sheet cell exists there).
card = {
    'row1': [('top', (20, 24), 'E'), ('front', (42, 24), 'F'), ('right', (64, 24), None)],
    'row2': [('top', (20, 42), 'A'), ('right->front', (42, 42), 'C'), ('back', (64, 42), None)],
}
# required world face per slot
slot_face = {'top': (0, 1, 0), 'front': (0, 0, 1), 'right': (1, 0, 0),
             'right->front': (1, 0, 0), 'back': (0, 0, -1)}
# row2 is the SAME box yawed so old Right -> Front; its "top" must be the same piece as row1 top.

print("Card photo -> original cell requirements:")
for row in card.values():
    for slot, xy, lab in row:
        print(f"  {slot:13} {xy} -> {lab if lab else 'EMPTY (col 4, no sheet cell)'}")

# constraints any single folded box must satisfy from the REAL photographed cells:
#   E on the row1 Top face ; F on the row1 Front face ;
#   A on the row2 Top face  ; C on the row2 (old Right) face
# but row2 top == row1 top (yaw keeps top), so E and A would have to be the SAME piece -> impossible
print("\nHard consistency check on the four real cells:")
print("  row1 top photo is E, row2 top photo is A, yet a yaw keeps ONE top face.")
print("  E != A as original cells -> the same folded box cannot put both on the top face.")

# verify against every feasible net: can E be top while F is front, and separately A top / C right?
print("\nPer-net feasibility of the real-cell slot demands:")
found_any = False
for combo in combinations(CELLS, 6):
    fr = is_valid(combo)
    if not fr:
        continue
    nm = {k: fr[k][0] for k in combo}
    cond_topE   = nm.get('E') == slot_face['top']
    cond_frontF = nm.get('F') == slot_face['front']
    cond_topA   = nm.get('A') == slot_face['top']
    cond_rightC = nm.get('C') == slot_face['right']
    if cond_topE or cond_frontF or cond_topA or cond_rightC:
        print(f"  {''.join(sorted(combo))}: E-top={cond_topE} F-front={cond_frontF} "
              f"A-top={cond_topA} C-right={cond_rightC}")
    if cond_topE and cond_frontF and cond_topA and cond_rightC:
        found_any = True
print("\nAny net satisfying ALL four real-cell demands at once:", found_any)

# specifically: is there ANY net where E and A are the same piece? (no - distinct cells)
print("E and A are distinct original cells:", 'E' != 'A',
      "-> top face cannot photograph both. Independent of color.")

print("\nIndependent conflict audit:")
Ffront = []
for combo in combinations(CELLS, 6):
    fr = is_valid(combo)
    if fr and fr.get('F', ((None,),))[0] == slot_face['front']:
        Ffront.append(''.join(sorted(combo)))
print("  feasible nets placing F on Front (row1-front demands F):", Ffront or "NONE")
Etop = [ ''.join(sorted(c)) for c in combinations(CELLS,6)
         if is_valid(c) and is_valid(c).get('E', ((None,),))[0] == slot_face['top']]
print("  feasible nets placing E on Top (row1-top demands E):", Etop)
Atop = [ ''.join(sorted(c)) for c in combinations(CELLS,6)
         if is_valid(c) and is_valid(c).get('A', ((None,),))[0] == slot_face['top']]
print("  feasible nets placing A on Top (row2-top demands A):", Atop or "NONE")
print("  -> E-top and A-top never co-occur (different pieces cannot share one face).")
