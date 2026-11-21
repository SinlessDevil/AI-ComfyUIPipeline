# Blender Props — scripted 3D prop toolkit

Builds game props in Blender from Python scripts. Geometry, UVs, a rig and animation come from the script; textures are prepared from the user's painted or generated reference views. Every iteration is rendered next to the references and the FBX is checked by re-import. The toolkit is driven by the [`blender-props`](../../skills/blender-props/SKILL.md) skill. It does not use ComfyUI models; it only reuses the installed Python environment for image processing.

## Requirements

| Part | Needs |
|---|---|
| Build, render, export | A local Blender with Python (tested with 5.3.0 on Windows). Pass its path with `-Blender` or set `BLENDER_EXE`. Blender is not installed by this repository. |
| Texture scripts, review sheets | Python with numpy, scipy, Pillow and OpenCV. The installed `ComfyUI\.venv` has them; `BLENDER_PROPS_PYTHON` or `-Python` overrides it. |
| `iterate.ps1` | Windows PowerShell 5.1 or PowerShell 7. |

## Quick start

```powershell
# 1. Asset folder outside any Unity project, starting from the worked example
Copy-Item -Recurse Examples\PuzzleMemoriesBook D:\Art\DeskBook
#    Put the reference images into D:\Art\DeskBook\References, then adapt Source\ and asset.json.
# 2. One iteration: snapshot, textures, build, stills, motion frames, GIF, comparisons
.\Pipelines\BlenderProps\iterate.ps1 -Asset D:\Art\DeskBook -Label it1 -Blender '<path to blender.exe>'
# 3. Inspect D:\Art\DeskBook\Work\it1, change one thing, run it2 ...
# 4. Keep an iteration: export + round-trip check, then publish the review images to Previews\
.\Pipelines\BlenderProps\iterate.ps1 -Asset D:\Art\DeskBook -Label it3 -Steps export,publish -Blender '<path to blender.exe>'
```

Each build script prints the open-edge count (must be 0) and the triangle count of every part. `export` writes `Verification.json` with triangles, bones, shape keys, UV layers, embedded images and the per-frame geometry error after re-import.

## Algorithm

1. **Reference contract.** Decide which reference governs which view, sample colours from its pixels, measure proportions, record a triangle budget.
2. **Textures from references.** Rectify painted views into flat atlas regions, replace placeholder text with the approved logo, remove baked light, rebuild occluded symmetric halves, move painted ornaments clear of geometry, derive height → normal, metallic and smoothness maps.
3. **Geometry in parameter space.** Closed slabs in (s, y, n) mapped onto the rest pose by one `to_world` function; UVs, weights and shape keys from the parameters.
4. **Rig from one parameter.** Bone chain with linear weights, a pose solver driven by one value, early-ramped shape keys for secondary shape, simulated secondary motion, baked to one action.
5. **Calibrated review.** Exposure set so key colours match reference pixels; stills from the reference angles beside the references; motion contact sheets from two cameras; a GIF.
6. **Export and verify.** Rig and skinned meshes only; spatial comparison after re-import on frames across the clip. Unity is checked separately.
7. **Iteration hygiene.** `History/<label>` snapshot before every rebuild.

The skill references explain the decisions: [hinged rigs](../../skills/blender-props/references/hinged-rigs.md), [textures from references](../../skills/blender-props/references/textures-from-references.md), [Blender and FBX notes](../../skills/blender-props/references/blender-fbx.md).

## Files

| Path | Purpose |
|---|---|
| `lib/bpp_math.py` | Pure Python: ranges, path integration, chain geometry, linear chain weights, the half-polygon spine width, a damped pendulum. Unit-tested without Blender. |
| `lib/bpp_mesh.py` | bmesh helpers: `slab` (closed rounded-corner solids), `grid_box`, `extruded_outline`, `bevel_sharp`, `orient_outward`, `finish_object` (UVs, second UV channel, weights, shape keys, mapping to the rest pose). |
| `lib/bpp_blender.py` | Principled materials from texture files, studio lights, ground, cameras, armature creation, hinge transforms, pose setting and keying, scene save with triangle report. |
| `lib/bpp_tex.py` | Rectify, colour masks, light flattening, symmetric rebuild, frame detection and fitting, seamless tiles, sprite pasting, height to normal, metallic/smoothness packing. |
| `tools/render_views.py` | Blender: stills, per-camera motion frames and GIF frames from `asset.json`, without saving the `.blend`. |
| `tools/review.py` | Reference/render pairs, contact sheets, GIF; `--publish` copies them to `Previews/`. |
| `tools/export_verify.py` | Blender: FBX export of the rig and its meshes, re-import into a fresh scene, `Verification.json`. |
| `tools/snapshot.py` | Copies the listed asset files into `History/<label>`. |
| `iterate.ps1` | Runs the selected steps in order and sets `BLENDER_PROPS_LIB` for the asset scripts. |

## asset.json

| Key | Meaning |
|---|---|
| `blend`, `fbx`, `rig` | Paths inside the asset folder and the armature object name. |
| `textures_script`, `build_script` | Asset scripts run by the `textures` and `build` steps. |
| `verify_frames` | Frames compared after FBX re-import. |
| `render` | `exposure`, `resolution`, `samples`, `view_transform` for stills. |
| `shots` | `{name, camera, frame}`; optional `rig_rotate_y {degrees, pivot}` to show the underside (a book's back cover). |
| `anim` | `cameras`, `frames`, `resolution` for motion contact sheets. |
| `gif` | `name`, camera `location`, `target`, `lens`, `frames [start, end, step]`, `resolution`, `frame_ms`. |
| `compare` | `{reference, render, name}` pairs for side-by-side sheets. |
| `publish` | Render or sheet name → name in `Previews/`. |
| `snapshot` | Files and folders copied by the snapshot step. |

## Worked example

[`Examples/PuzzleMemoriesBook`](../../Examples/PuzzleMemoriesBook/README.md) is the full source of the Puzzle Memories hardcover book: 9.5k triangles, 12 bones, page and ribbon shape keys, a second UV channel per page for UI, and a 3.2 s open/close clip. Its reference images are the user's art and are not in the repository.
