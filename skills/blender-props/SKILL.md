---
name: blender-props
description: Create or revise simple 3D game props in Blender from descriptions or visual references, including materials, basic mechanical rigs, preview renders, and FBX delivery for Unity. Use for furniture, books, lamps, and similar props; Unity scene integration is a separate step when requested.
---

# Blender Props

This skill is maintained in AI-ComfyUIPipeline. Keep the existing skill name when installing; use one active copy per agent.

Produce editable models and inspectable exports from the user's references. Use Blender's Python API through its executable when shell access is available; no Blender MCP server or paid generation service is required for this workflow.

## Establish the asset contract

- Read the project's asset conventions and inspect the supplied images. Separate shape, colour, material, and logo references; identify which surface should receive each graphic.
- Decide which reference governs which view. The in-game view (for example a game screen) wins over generated concept views when they disagree; record that choice. Ask for extra views (front, back, side, three-quarter) before modelling when a visible surface has no reference.
- Determine real-world scale, pivots, intended viewing distance, moving parts, triangle budget, and delivery formats from the request and project. State reasonable assumptions for unspecified visual details and proceed; ask only when missing information materially changes the model.
- Honour the user's Blender executable path. Otherwise check PATH and plausible installations, then run `--version`. Record the actual version; do not install or upgrade Blender as a side effect of modeling.
- Work in an asset-specific directory. A useful default is `ArtSource/<AssetSet>/` with a build script, `.blend`, `Textures/`, `Exports/`, and `Previews/`. Keep `.blend` outside Unity's `Assets` unless direct Blender import is intentional. Avoid overwriting an artist-edited source with a procedural rebuild.

## Build and shade

Create a reproducible `bpy` script for procedural props, resolving paths relative to the script and using a fixed seed when randomness affects geometry. For revisions to an existing hand-authored `.blend`, preserve its contents and work on a copy instead of rebuilding unrelated objects. Run scripts with `--python-exit-code 1` before `--python` so Python failures are visible to the caller. See [Blender execution and FBX notes](references/blender-fbx.md) for tested commands and export details.

Use named objects/collections, intentional pivots, consistent metre units, applied mesh scale before beveling, and enough geometry for the actual camera distance. Prefer a small number of material slots and mesh objects; do not join meshes at the cost of losing independent animation or editing controls. Report triangle and material counts rather than claiming mobile performance from polycount alone.

Match silhouette and proportions first, then material colour and surface detail. Inspect wood grain at the scale of the whole prop: grain should follow planks and legs, UV repetition should not introduce obvious seams, and contrast should match the reference. Prevent overlapping coplanar layers and inspect bevel/cap normals, especially around reflective metal and thin lamp shades.

Procedural Blender shaders do not automatically become Unity materials. Bake important procedural colour detail to image textures with UVs; include normal/roughness maps only when needed. Pack textures in the `.blend` and deliver image files alongside FBX. Use supplied logos as supplied when appropriate; disclose whether they sit on an inset or have transparency. Never silently stretch a reference screenshot containing unrelated UI into a texture. Give every mesh UVs, including parts that are plain today.

## Rig only the requested motion

For a hinged prop, use meaningful root/hinge bones and explicit skin weights. Make the rotation axis and pivot intentional. A book may need page flattening and a deforming spine as well as a cover rotation; verify their combination instead of assuming a rigid hinge alone closes correctly.

Bake the intended motion to a named action. Keep FPS, duration, start/end poses, and manual controls documented. If closure uses shape keys, export and verify their animation together with the bones. Check intermediate poses for intersections, gaps, detached parts, and unnatural stretching. Do not add page turning or character-rig complexity to a request for simple opening/closing.

## Proven algorithm (Puzzle Memories book, 2026-11)

This sequence produced a hinged hero prop the user rated far closer to its reference than an earlier attempt: 9.5k triangles, a rig driven by one open amount, and an FBX that re-imports to within 0.0003 mm on every checked frame. Follow it for props with bending or hinged parts.

1. **Reference contract.** Name the reference for each view, sample colours from its pixels, and measure proportions from the governing view. Keep a numbered comparison of every render with its reference.
2. **Textures from the references.** Rectify painted views to flat maps, replace placeholder text with the approved logo, flatten the baked studio light, rebuild a side hidden by painted parts from the symmetric side, and pull painted ornaments clear of geometry that will cover them (corner caps, clasps). Derive height from layer masks (gold, letters, plaque, grain), then normal, metallic and smoothness maps. See [textures from references](references/textures-from-references.md).
3. **Geometry in parameter space.** Model each part as a closed slab in (s, y, n) — along the bend, across it, through the thickness — and map it onto the rest pose with one `to_world(s, y, n)`. UVs and weights come from the parameters, so a curved spine stays exact. Round outline corners before extruding; check that every mesh has zero open edges and outward normals.
4. **Rig from one parameter.** Use the most deformed pose that is easy to model (the open book) as rest. Bend with a bone chain whose weights blend linearly along s, solve every bone pose from one open amount, and let shape keys handle secondary shape (page arch, ribbon length) on ramps that start early in the motion, not at the end. Simulate small secondary motion (a hanging ribbon) and bake it. See [hinged rigs](references/hinged-rigs.md).
5. **Calibrate the render, then review.** Lights for metre-scale props need far less power than defaults; set exposure so rendered key colours match reference pixels. Render the reference angles side by side with the references, contact sheets of the motion from two cameras, and a GIF.
6. **Export and verify.** Export rig plus skinned meshes, re-import into a fresh scene and compare evaluated geometry spatially on frames across the whole clip; record UV layers, shape keys, bones and images. Unity verification stays separate.
7. **Iterate safely.** Snapshot the asset folder into `History/<label>` before every rebuild, change one diagnosed thing, and keep the user's accepted iteration recoverable.

With the configured local toolkit (`Pipelines/BlenderProps`), use its library and `iterate.ps1` for these steps; read [local toolkit](references/local-blender-toolkit.md). Local image-to-3D graphs (TRELLIS.2, Pixal3D) are not part of this route: scripted geometry gives clean topology, UVs and rigs for hard-surface props. Treat generated meshes as untested blockouts for organic shapes unless a run proves otherwise.

## Export and verify

Export each requested prop from its intended origin, before applying presentation-only placement. Include only the needed meshes and armature; keep studio lights, cameras, floor, and other props out of an individual asset's FBX. Use explicit axis/unit settings and disable unwanted leaf bones or unrelated animation takes. Preserve shape keys when choosing modifier/export settings.

Verification has three separate levels:

1. **Source and visuals:** open/save the `.blend`, render the whole prop and relevant details/states, inspect the images, and correct visible issues. Check external files or packed textures actually resolve.
2. **FBX round trip:** import each export into a fresh Blender scene. Verify scale, geometry, materials/textures, and, when animated, bones plus deformed geometry at the endpoints and representative intermediate times. Match FPS and time origin before comparing poses; FBX import can add a frame offset. UV seams may split vertices, so raw vertex-count equality alone is insufficient.
3. **Unity integration:** when requested and authorized by project rules, use the Editor to import, configure the appropriate rig and render-pipeline materials, and inspect playback. Let Unity own `.meta`, `.mat`, `.prefab`, and `.unity` serialization. A successful Blender round trip does not verify Unity's importer or shaders; report Unity verification as pending when it was not performed.

After the relevant checks pass, deliver links to the `.blend`, exports, textures, previews, and a short asset-specific usage note. Explain the animation controls and any material remapping still needed. Report what was checked and what remains unverified. Do not modify gameplay, Addressables, or scene flow merely to deliver a model.
