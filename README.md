# ProofAtlas

ProofAtlas documents registered printed sample cards. It retains original detector photos, measured support and saved measurements separately.

Open F-15 or import registered photos. **Print sampling ledger** shows a two-pass numeric overview and a native two-cell detail strip. It can save the selected sampling geometry with the original record. **Printed proof receipt** reopens that actual saved record on an independently imported print image and its support map. It reports the original positions and the measured status of the two printed cells. **Native proof row** shows original detector values and unavailable sites. Independent proof-stock tools measure the surface material.

F-15 is procedural. A numeric preview can show a background value at an unobserved detector site. Run docker compose and open http://127.0.0.1:8289/.

## Animated wordmark proofing station

Open **Wordmark station** (or `/wordmark`) to drive an animated wordmark proof from one registered photograph. The photograph holds two 36×34 original plates at `(8,8)` (light) and `(52,8)` (heavy), right/down positive. Each plate is an outer ring around a white eye with eight straight corners each; vivid red marks the outer corners and bright blue the eye corners.

* **Open order** detects the eight red and eight blue corners per plate, orders each contour clockwise, and pairs the light corners to same-colour heavy corners in original contour order — no added corners, no reverse walk — using an order-preserving cyclic alignment. Every actual pair and every corner let go is written to the order sheet, in local grid and photograph coordinates. It emits one `fill-rule="evenodd"` path (outer subpath first, eye second, absolute `M`/`L`/`Z`) whose `animate` `d` interpolates linearly through `keyTimes`/`values`, and self-verifies before returning.
* **Reopen/verify** reads an actually returned SVG plus the original order sheet JSON. A different start point (cyclic rotation) and added intermediate shaping keyframes are accepted when the end shapes still match the signed light/heavy corners, the contour orientation never reverses, and every keyframe and sampled linear-interpolation frame keeps both contours simple with the white eye strictly inside the outer ring. A failure reports the stage and the concrete `progress` where it first occurs (with a bisected bracket for in-segment failures).

The same operations are available over the API at `POST /api/wordmark/open` and `POST /api/wordmark/verify`, with a procedural specimen at `GET /api/wordmark/specimen.png`, and on the command line through `python -m proofatlas.wordmark_cli {specimen,open,verify}`.
