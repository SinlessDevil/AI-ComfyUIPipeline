# Puzzle Memories book — worked BlenderProps example

The scripts and `asset.json` of an accepted hero prop: a green leather hardcover book with gold trim that opens and closes. Use it as the starting point for hinged props with the [BlenderProps toolkit](../../Pipelines/BlenderProps/README.md).

## What it builds

| Part | Notes |
|---|---|
| `Book_Case` | Boards and spine as one closed slab; outer wrap texture (back, spine, front), plain leather inside. |
| `Pages_Left`, `Pages_Right` | Page blocks with rounded fore-edge corners; shape key `Pages_Open` (one smooth arch per half); second UV channel `UV_Page`, 0–1 per page, for a UI RenderTexture. |
| `Gold_Trim` | L-shaped corner caps, four spine bands, two headbands. |
| `Ribbon` | Bookmark with drape shape keys and a swinging bone. |
| `Book_Rig` | `Book_Root`, `Board_Back`, `Spine_01`–`Spine_08`, `Board_Front`, `Ribbon_Drape`; clip `Book_Open_Close`, 30 fps, frames 1–97 (closed 1, open 41–57, closed 97). |

About 9,520 triangles; leather atlas 2048², paper atlas 1024². The title and ornaments are texture plus normal map; only silhouette-breaking parts are geometry.

## Files

| File | Role |
|---|---|
| `asset.json` | Paths, review cameras and frames, comparisons, publish names, verify frames. |
| `Source/book_config.py` | Dimensions (metres) and atlas layout shared by both scripts. |
| `Source/make_textures.py` | Builds the leather and paper atlases from the references. |
| `Source/build_book.py` | Geometry, UVs, weights, shape keys, rig, pose solver, baked clip, review cameras, `.blend`. |

## References it expects

The images are the user's art and are not committed. Put these files into `References/`:

| File | Use |
|---|---|
| `open_spread_screen_home.png` | The game screen with the open book; governs the open view, paper colours and corners. |
| `closed_front.webp`, `closed_back.webp` | Generated closed views; the back view provides the frame and ornaments (the front is mirrored from it). |
| `logo.png` | Approved title sprite with alpha. |
| `bookmark.png` | Approved bookmark sprite with alpha. |

The rectify quads in `make_textures.py` are pixel corners in those particular images; measure new ones for other references.

## Run

```powershell
Copy-Item -Recurse Examples\PuzzleMemoriesBook D:\Art\PuzzleMemoriesBook
# add the reference files listed above, then:
.\Pipelines\BlenderProps\iterate.ps1 -Asset D:\Art\PuzzleMemoriesBook -Label it1 -Blender '<path to blender.exe>'
.\Pipelines\BlenderProps\iterate.ps1 -Asset D:\Art\PuzzleMemoriesBook -Label it1 -Steps export,publish -Blender '<path to blender.exe>'
```

## Recorded result

Built with Blender 5.3.0 on 2026-11-22. All five meshes closed (0 open edges). FBX round trip on 14 frames across the clip: maximum geometry error 0.0003 mm; 12 bones, 3 shape keys, `UV_Page` and 6 images present after import. Unity import was not verified. Rebuilding through this toolkit reproduced the earlier hand-run build exactly in geometry; textures matched except the bookmark sprite's edge pixels, where the toolkit now clamps resampled alpha.
