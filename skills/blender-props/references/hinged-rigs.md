# Hinged rigs: books, chests, folding props

Read this when a prop bends or opens around a hinge or a flexible spine. The numbers come from the Puzzle Memories book (hardcover, 300 × 222 mm, 8-bone spine); adapt them to the asset.

## Model in parameter space

Build each part in its own coordinates (s, y, n): s runs across the bend, y along the hinge axis, n through the thickness. One function `to_world(s, y, n)` places a point on the rest pose: it follows the mid-surface curve at s and offsets along that curve's normal by n. Thick parts (page blocks, boards) then wrap a curved spine without distortion. UVs, skin weights and shape keys are all computed from the parameters, before the mapping, so they do not depend on the bent shape.

- Build parts as closed slabs: a 2D grid, round the outline corners with a vertex bevel, then extrude through the thickness layers and delete inner layers. Beveling the vertical corner edges of a finished box left open edges in Blender 5.3; the normal recalculation then flipped part of a cover, and its outer texture showed on the inside.
- Check every part: zero non-manifold edges, then orient each shell by the sign of its volume. Classify UV regions by face normal in parameter space (outer, inner, edge).
- Put resolution where the part bends: the spine region got 6 columns per bone, flat boards only a few.

## Choose the rest pose

Use the most deformed pose that is easy to describe as rest: for a book, open flat with a slight spine sag. The closed pose is then a target the solver reaches, and bind pose, UVs and shape keys stay simple.

## Spine chain and weights

- A strip of width `S = closed_gap * N * sin(pi / (2N))` split into N bones that each turn pi/N spans exactly the gap between the closed boards (`bpp_math.semicircle_strip_width`).
- Weights blend linearly between control points at the bone centres (`bpp_math.ChainWeights`): the fixed board, each spine bone, the moving board. The board edge next to the hinge gets a little spine weight and bends like a real joint.
- Parts that ride on the hinge (page blocks near the gutter) use the same weights by s; when closed they fan into a rounded, D-shaped page block.

## Solve poses from one parameter

- Absolute bone angles interpolate between the rest chain and the curled chain by the open amount t; heads follow by chaining bone lengths (`bpp_math.chain_heads`). Each bone gets a rigid transform rest → target (`bpp_blender.hinge_rigid`), set parent-first.
- Lift the whole prop so its lowest outer point touches the table in every pose. The sagging open spine would otherwise go below the table.
- Keep the solver in the build script. The baked clip is one product of it; code that opens the prop to an arbitrary angle can reuse the same function.

## Shape keys for secondary shape

- Page arch: one key per page block. A smooth wave across the whole half of the spread — rise from the gutter crease, peak near the spine, gentle fall to the fore-edge — with no abrupt end. The first attempt ended the arch mid-page and switched the key on only in the last 45% of the motion; the user saw both immediately. Ramp keys from early in the motion (the book used t from 0.03 to 0.65) and keep them at 0 in the closed pose.
- Offset shape keys along the rest normal, scaled by the height within the block, so the base stays on the board.

## Secondary motion

A hanging ribbon: one bone at the exit point, counter-rotated to stay vertical, plus shape keys that lengthen or shorten the drape so its tail rests on the table. A damped pendulum driven by the pivot's sideways acceleration (`bpp_math.pendulum`) adds a few degrees of swing while the cover moves; it is applied only while the ribbon hangs. Chained bones did not fit here: the drape keys move geometry far from the rest bone positions.

## Check

Render the motion from a side camera and a three-quarter camera at frames that include early opening, vertical cover, near-open and closing. Look for intersections between the two halves at small opening angles, stretched joints, and parts leaving the table.
