# Textures from painted references

Read this when a prop's surface design exists only as painted or generated images. All helpers named here are in `Pipelines/BlenderProps/lib/bpp_tex.py`.

## Flat maps from views

1. Pick the cleanest view of each surface. Generated views often disagree; note which detail comes from which image.
2. Mark the four corners of the surface in the image and rectify it to the texture's pixel size (`rectify`). Save the quad overlay as a debug image (`draw_quad`) and check it before going on.
3. Lay out one atlas per material in physical proportion: for a book, outer wrap (back | spine | front, read from outside) at a fixed pixels-per-metre, then a plain patch for inner faces and edges, then small sprites (ribbon). Keep the layout in a shared config read by both the texture and the build script.

## Clean up the paint

- **Baked light.** Measure the low-frequency luminance on a plain-material mask and divide it out (`flatten_light`). Leave small painted highlights; they suit stylised art.
- **Painted occluders.** Corner caps, clasps or text painted over the design must not survive under real geometry. If the design is symmetric, rebuild the occluded side from the clean side (`mirror_side`).
- **Clearance for geometry.** Detect the painted frame (`frame_bbox`) and scale the framed design so the frame sits clear of the caps (`fit_design`), filling the margin with a seamless tile of plain material (`mirrored_tile`, `tile_fill`). The book's frame moved from 6–8 mm to 20–21 mm off the edge, outside 16.5 mm L-shaped caps.
- **Text.** Replace placeholder titles with the user's approved logo sprite; place it with `paste_rgba`, then add a soft drop shadow so it reads as raised.

## Relief, metal and smoothness

- Height = small painted grain (`detail_height`) plus bevelled layers from masks (`bevel`): plaque, gold paint, letters, leaves. Letters highest, plaque lowest. Blur slightly, then `height_to_normal` (OpenGL, green up — what Blender and Unity expect).
- Metallic from the gold mask, damped (about 0.45 for painted gold); smoothness per layer. `save_metal_rough` writes Unity's MetallicSmoothness (R metallic, A smoothness) and separate Blender maps.
- Keep geometry for what breaks the silhouette (caps, bands, headbands) and normal maps for everything flat. A raised title in geometry looked heavier than the user wanted; the normal-map title matched the request.

## Procedural maps

For paper or similar, paint gradients from sampled reference colours: lighter centre, warmer edges, a darker gutter crease, thin page lines, an illustrated outline, and a painted page stack where the camera sees it in the reference. Use a fixed random seed.

## Check

Compare rendered colours with reference pixels after calibrating exposure. Diff rebuilt textures against the previous iteration when refactoring scripts: only intended regions may change.
