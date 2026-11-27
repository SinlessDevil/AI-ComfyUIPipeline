# Edit route — mockup crop → clean sprite (proven on Puzzle Memories V6, 2026-11-21)

This folder holds the reusable tools of the route that produced the accepted Puzzle Memories V6 set
(43 regenerated sprites, all accepted by the user after review, most on the first or second attempt).
It is the default route for UI elements cut from a flattened mockup. Run every attempt in a new folder
under `../runs/`; never write into these tools from a run.

## Run folder layout

```
runs/<run-name>/
  run.json        {"ref_dir": ".../References", "baseline_manifest": ".../manifest.json", "baseline_root": ".../V5"}
  tasks.json      one entry per asset (below)
  Attempts/<id>/a<N>/  graph_api.json, record.json (seed, prompt id), raw.png, final.png, [final_hires.png]
  Review/         review sheets and lists
  selection.json  {id: [attempt, note]} — the chosen attempt per asset
```

`run.json` paths may be absolute or relative to the run folder. `baseline_*` point at the previous pack and are
used only by `fit: alpha_from` tasks. Optional `"style"` replaces the default style sentence of the FLUX route.

`tasks.json` entry:

```json
{"id": "home_button", "engine": "qwen", "ref": "Screens/01-map.png", "crop": [x, y, w, h],
 "subject": "the round home button", "geometry": "exact colours, rim, glyph...", "target": [110, 112],
 "match": false | true | "flat", "colors_from": "optional accepted sibling sprite for the colour match",
 "edit": "optional full prompt instead of subject+geometry",
 "ref_abs": "optional input image instead of ref (absolute or relative to the run), e.g. an earlier raw.png",
 "fit": "alpha_from", "alpha_from": "Unity/Museum/Art/painting.png",
 "key_args": ["--t1", "8", "--t2", "30"], "steps": 30, "cfg": 4.0, "mp": 1.0,
 "fast": false, "pre_upscale": "seedvr2", "graph": "c30" | "legacy", "size": [w, h]}
```

| Field | Meaning |
|---|---|
| `crop` | `[x, y, width, height]` in the reference's native pixels, with a small margin around the element |
| `subject` + `geometry` | Become the prompt: isolate the subject, remove neighbours and text, complete hidden parts, keep colours, flat gray background |
| `target` | Exact runtime size of the sprite. A short side under 256 px also produces `final_hires.png` (short side >= 256, at least 4x when the long side is under 128, long side capped at 1024) |
| `match` | `true`: Lab colour transfer from the reference crop; `"flat"`: reference hue for monochrome glyphs, own shading |
| `fit: alpha_from` | Paintings: resize the edited raw to an existing sprite (relative to `baseline_root`) and reuse its alpha |
| `engine` | `qwen` (default). `flux` uses Flux 2 Klein (`GameArt_UI_Asset_Extract`, 4 steps, ~3 s): strong on flat icons, weaker on painted volumes. `size` overrides its ~1 MP crop-aspect size |
| `fast` | Qwen + Lightning 4-step LoRA, cfg 1 (~14 s instead of ~100 s). Cleaner, but flatter and more vector-like: drafts and many attempts |
| `pre_upscale` | `seedvr2`: SeedVR2 3B restores the enlarged crop before Qwen. Optional, for tiny crops the model misreads |
| `graph` | `c30` (default): reference latent + index_timestep_zero. `legacy`: the V6 graph |
| `unet` | Editor weights, default `qwen_image_edit_2511_nvfp4.safetensors`. `qwen_image_edit_2511_fp8mixed.safetensors` was slightly cleaner (noise 0.42 vs 0.62) at the same style, but on a 16 GB GPU it runs about 1.9x slower (143 vs 74 s) and uses about 10 GB more RAM (runs/fp8-vs-nvfp4-01): use it for final hero assets only |

## Tools

| Script | What it does |
|---|---|
| `comfy_run.py tasks.json id... [--attempt N] [--seed S] [--batch] [--fast] [--engine flux] [--pre-upscale seedvr2]` | Builds the Qwen Image Edit 2511 graph (or the Flux 2 Klein Extract graph when `engine` is not `qwen`); the switches override the task fields for every listed id; uploads the reference, submits to ComfyUI, downloads `raw.png`, then keys, colour-matches and writes `final.png` (+ `final_hires.png` for small assets). `--batch` submits all jobs first and collects afterwards, so the GPU never idles between jobs. Default seed is deterministic per asset and attempt. |
| `qwen_edit_graph.py` | The API graph "C30": crop → (optional SeedVR2) → Qwen edit with the crop latent as ReferenceLatent (index_timestep_zero), 30 steps, cfg 4, CFGNorm, AuraFlow shift 3.1, euler/simple → raw PNG. Optional Lightning LoRA. Only installed models and core nodes. |
| `key_bg.py raw out W H` | Removes the flat gray generation background: border-connected flood region + enclosed key-coloured holes, PyMatting alpha and foreground colours, trim, aspect-preserving fit (premultiplied float Lanczos to 2x, then area average: no edge halos). Use instead of BiRefNet for UI objects: BiRefNet dropped badge bodies and kept only the glyph. Softer `--t1 8 --t2 30` for pale objects (cream borders, beige silhouettes). |
| `color_match.py final ref x y w h [--flat] [--colors-from sprite.png]` | Lab mean/std transfer onto opaque pixels, chroma gain capped so thin icons do not turn pink. `--flat` for monochrome glyphs (reference hue, own shading). `--colors-from` when the reference crop is contaminated by a neighbouring plate: take colours from an accepted sibling sprite. |
| `fit_alpha.py raw out alpha.png` | Paintings: resize the edited raw to an existing sprite and reuse its alpha. |
| `reprocess.py tasks.json id:aN [key args]` | Re-key / re-match from `raw.png` without the GPU. |
| `merge_double_stroke.py raw out radius` | When the model draws a doubled outline for a line icon, closes the gap into one stroke. |
| `outline_glyph.py raw out W H ring --fill #fff --outline #4a7010` | Recolours a glyph and adds an outline ring at 4x, then downsizes; also writes `_hires`. |
| `reconstruct_plate.py ref out x y w h col0 col1 W H` | RECONSTRUCT for stretchable plates: stadium of the exact sprite size from the vertical colour profile of the reference plate. Rims stay equal thickness around the caps. |
| `make_review.py tasks.json out.txt id[:a1,a2]...` + `review_sheet.ps1 list out.png [cell]` | Review sheet: reference crop, then each attempt on dark / light / contrasting mattes. |

## Environment

- Python for the image tools: the installation's `ComfyUI/.venv` (numpy, Pillow, scipy, pymatting). `comfy_run.py`,
  `make_review.py` and `reprocess.py` run with any Python 3 and call that interpreter for image work.
- `COMFY_HOST` overrides the backend address (default `http://127.0.0.1:8188`); `COMFY_PIPELINE_ROOT` the
  installation root (default: three folders above `edit/`); `UNITY_UI_ASSETS_PYTHON` the image-tool interpreter.
- Models: `qwen_image_edit_2511_nvfp4`, `qwen_2.5_vl_7b_nvfp4`, `qwen_image_vae` (profile `uiassets` or `qwen`).
  Optional: `Qwen-Image-Edit-2511-Lightning-4steps-V1.0-bf16` (loras, `--fast`), `seedvr2_3b_int8_convrot` +
  `seedvr2_ema_vae_fp16` (`--pre-upscale seedvr2`), the Flux 2 Klein set of `GameArt_UI_Asset_Extract` (`--engine flux`).

## What to watch for

- Follow the user rules in `config/pipeline.json` → `user_rules`: style match first, never generate small,
  generate by default, cut out only clean objects, otherwise report `NOT DONE` and keep the old sprite.
- Long batches: `comfy_run.py` waits for queued jobs without a time limit, so a batch queued behind other
  work no longer reports false timeouts.

- Tiny crops (under ~60 px) make the editor guess colour; describe colours explicitly and colour-match.
- If the model keeps drawing the whole parent element (e.g. a badge instead of its check mark), feed an earlier
  clean raw as `ref_abs` and ask for the part only.
- Pale objects on gray key poorly with default thresholds; use `key_args` `--t1 8 --t2 30`.
- A plate can have the right colour and still the wrong thickness for its fill: check dependent layers assembled.
