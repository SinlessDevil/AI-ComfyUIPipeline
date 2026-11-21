# Local BlenderProps toolkit

Use this when the configured installation has `Pipelines/BlenderProps` next to ComfyUI. The toolkit README documents every file; this note covers how an agent drives it.

## Asset folder

One folder per prop, outside any Unity project:

| Path | Contents |
|---|---|
| `References/` | The user's images. Never edit or move them. |
| `Source/` | Asset scripts: a shared config, an optional texture script, the Blender build script. They import the toolkit library through `BLENDER_PROPS_LIB`. |
| `asset.json` | Blend and FBX paths, rig name, scripts, review cameras and frames, comparisons, publish names, verify frames. |
| `Textures/`, `Blender/`, `Exports/` | Generated maps, the `.blend`, the FBX. |
| `Work/<label>/` | Renders and sheets of one iteration. |
| `Previews/` | Published review images for the user. |
| `History/<label>/` | Snapshot taken before that iteration's rebuild. |

Start a new prop from `Examples/PuzzleMemoriesBook` (scripts and `asset.json`) rather than from scratch.

## Iterate

```powershell
.\Pipelines\BlenderProps\iterate.ps1 -Asset <asset folder> -Label it3 -Blender <path to blender.exe>
.\Pipelines\BlenderProps\iterate.ps1 -Asset <asset folder> -Label it3 -Steps export,publish -Blender <path to blender.exe>
```

The default steps are snapshot, textures, build, shots, anim, gif and review; `export` and `publish` run when the iteration is worth keeping. `BLENDER_EXE` may replace `-Blender`. The image Python defaults to the installed `ComfyUI\.venv`.

## Agent rules

- Snapshot before every rebuild. The user asked for every accepted iteration to stay recoverable.
- Read the build output: each part prints its open-edge count (must be 0) and triangle count.
- Look at every comparison and contact sheet before reporting; describe differences from the reference honestly.
- When refactoring asset scripts onto the library, rebuild and compare evaluated geometry and texture pixels with the previous snapshot; only intended changes may remain.
- Report FBX round-trip results from `Verification.json`, and Unity verification separately.
