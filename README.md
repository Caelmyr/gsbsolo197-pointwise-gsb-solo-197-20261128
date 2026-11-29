# ProofAtlas

ProofAtlas documents registered printed sample cards. It retains original detector photos, measured support and saved measurements separately.

Open F-15 or import registered photos. **Print sampling ledger** shows a two-pass numeric overview and a native two-cell detail strip. It can save the selected sampling geometry with the original record. **Printed proof receipt** reopens that actual saved record on an independently imported print image and its support map. It reports the original positions and the measured status of the two printed cells. **Native proof row** shows original detector values and unavailable sites. Independent proof-stock tools measure the surface material.

F-15 is procedural. A numeric preview can show a background value at an unobserved detector site. Run docker compose and open http://127.0.0.1:8289/.

## Letterpress make-ready packing bench

The **Make-ready packing** group serves a seven-island type bed from an original bed photograph.

- **Letterpress make-ready order** reads each island's solid-square colour (red, blue or black), its original bite from the height rulers at y=118 (`0.10 × black ticks + 0.05`), and the two eight-tick original packing strips in the upper right. It enumerates every way of seating the two strips on two distinct coloured islands, solves the bed-felt contact model (`0.8/(1+r²/9)` cross-influence plus 0.2 self-sink) and lists which plans keep the red group, the blue group and the black islands inside the 0.18–0.85 normal-run pressure window. Plans retaining both coloured groups are listed first so the operator chooses which group to keep. The order, including its fixed geometry, is saved with the original record.
- **Returned make-ready strip check** opens the returned pressure-sensitive photograph against a saved order. It reads each island's actual packing thickness at y=134 (copper ticks of 0.05), inverts the common clamping zero offset (continuously variable between −0.18 and +0.18) from the shallow pass (feed −0.12, tested at island 2, row y=146) and deep pass (feed +0.12, tested at island 1, row y=154), where each black tick is `round(20 × pressure)`. It returns **accept**, **reject** or **retake**: a wholly missing strip asks for a retake, strips that cannot share one clamping zero are rejected, and an accepted return must print the retained group clear in the normal run. Rejected findings cannot be verified in the review trail.
