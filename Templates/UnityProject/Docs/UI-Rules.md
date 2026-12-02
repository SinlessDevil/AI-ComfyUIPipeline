# UI rules — screens, layout, anchors, naming

Project rules for uGUI art and prefabs: HUDs, windows, popups. Read this before you create or change any UI prefab. `AGENTS.md` (and through it `CLAUDE.md`) points here. List the project's reference prefabs once they exist:
- `<Assets/ResourcesAddresable/Games/<Game>/<Game>Hud.prefab>` — a game HUD layer with BG, Header, Body and Footer.
- `<Assets/ResourcesAddresable/Hud/GameHud.prefab>` — a HUD with its own Canvas.
- `<Assets/ResourcesAddresable/UI/Windows/<Name>Window.prefab>` — a popup.

## 1. Three kinds of screens

HUDs, windows and popups are three different things. Decide which one you are building before you start.

| Kind | Where it spawns | Own Canvas | What it is | Examples |
|---|---|---|---|---|
| **HUD** | Instantiated **without a parent**, straight into the scene (`UIFactory.CreateGameHud / CreateMenuHud / CreateJoystickHud`) | **Yes**: Canvas + CanvasScaler (Scale With Screen Size, 1920×1080, match 0.5) + GraphicRaycaster | The main, key screen of the scene. Navigation (TV focus too) starts from it. | `Hud/GameHud`, `Hud/MenuHud`, `Hud/JoystickHud` |
| **Window** | Under **UiRoot**, through `IWindowService.Open(WindowTypeId)` → `UIFactory.CreateWindow` | **No**: a plain stretched `RectTransform` | A screen of content opened over the scene | `GameMenuWindow`, `SettingWindow`, `WinWIndow` / `LoseWIndow` / `DrawWindow` |
| **Popup** | Also under **UiRoot**, but always **on top of** something already shown (a HUD or a window) | No; a nested Canvas with override sorting only when it must cover world or another canvas | A small modal panel over a full-screen dimmer that blocks input below it; closing it returns to what is underneath | A promotion or confirm popup (full-screen `CancelButton` dimmer + centred panel) |

Spawning rules:
- **UiRoot** (`UI/UiRoot`) is its own Canvas. It is created once and separately (`UIFactory.CreateUiRoot()`), with sort order 1, so it sits above the HUD. Windows and popups live only inside it.
- **Per-game HUD layer** (`Games/<Game>/<Game>Hud`): a stretched `RectTransform` without a Canvas. It is attached under `GameHud.LayerRoot` and laid out like a HUD (section 2).
- **Windows and popups** are registered in `WindowTypeId` + `WindowsStaticData` and follow MVVM: a View on the prefab and a ViewModel. A popup is built like a window; it differs only in placement and modality.
- **TV focus:** a window or popup that takes focus has a `TVScreen`. Each focusable element has a `TVSelectable` with a `Frame` child (`Property 1=focus.png`), as in the promotion popup.

## 2. Layout: BG, Header, Body, Footer

Every HUD, window and popup is assembled the same way. The direct children of the root come in this order:

```
<Root>            stretched (0,0)-(1,1)
  BG              stretched (0,0)-(1,1); always separate, never inside Header / Body / Footer
  Header          top strip:    (0, y)-(1, 1),   e.g. (0, 0.8)-(1, 1)
  Body            centre:       between Header and Footer, the full width or part of it
  Footer          bottom strip: (0, 0)-(1, y),   e.g. (0, 0)-(1, 0.18)
```

- **BG** — backgrounds, patterns and animated decor (floating icons, spinning rays, a breathing pattern). It comes first, so it is drawn below everything.
- **Header** — the top: game title, settings, skins and menu buttons, top panels.
- **Body** — the centre, or the whole canvas: gameplay panels, buttons, the dialog panel of a popup. It does not have to be the full width: e.g. Body `(0, 0.18)-(0.3, 0.8)` is a left column.
- **Footer** — the bottom strip: control hints (MOVE / SELECT / BACK) and bottom buttons.
- A section may be missing (only Body, Body + Footer, Header + Body…). The sections that exist keep these names and roles.
- Header, Body and Footer are empty `RectTransform`s without an `Image`. They only define regions.

## 3. Anchors — always relative to the parent

Anchor every element to the side of **its parent** that it is closest to:

| Element is near… | Anchor |
|---|---|
| the left edge | `x = 0` |
| the right edge | `x = 1` |
| the centre | `x = 0.5` / `y = 0.5` |
| the top | `y = 1` |
| the bottom | `y = 0` |
| a corner | that corner, e.g. `GameNameLabel` (0, 1) in Header, `Settings_Button` (1, 1) |

- What matters is the position inside the parent, not on the screen. A panel in the middle of a left-hand Body is anchored to the Body centre.
- An element that fills its parent (text inside a panel, an `Icon` inside a button, a focus `Frame`) uses stretch anchors with zero offsets. If it covers only part of the parent, use anchor fractions: `ScoreValue` (0, 0.06)-(1, 0.66) inside `ScorePanel`.
- A text that belongs to an icon is attached to the icon: anchor (1, 0.5) on the icon's right edge, pivot (0, 0.5). E.g. `MoveIcon/MoveText` in a Footer.
- Do not hang everything on the root centre with large offsets: the layout breaks on 4:3 and 21:9. Put the element in its section (Header / Body / Footer) and anchor it there.

## 4. Naming

PascalCase, the purpose first, then the type: `<Purpose><Type>`. Do not leave default names (`Image`, `Text (TMP)`, `GameObject`, `Button (1)`).

| What | Name | Example |
|---|---|---|
| Button | `…Button` | `BackButton`, `RestartButton`, `UndoButton` |
| TMP text | `…Text` | `PauseText`, `MoveText`, `TitleText` |
| Icon (an `Image` that only shows a picture) | `…Icon` | `MoveIcon`, `HintIcon` |
| Plate or group of elements without its own script | `…Panel` | `TimerPanel`, `MovementPanel` |
| Element with its own view script | after the script: `…View` / `…Display` | `MovementDisplay`, `CapturesView` |
| Background | `BG` | |
| Sections | `Header`, `Body`, `Footer` | |
| Prefab root | the prefab name, the same as its main script | `<Game>Hud` + `<Game>HudView` |

- Repeated decorative copies may keep Unity's index: `FoodIcon (1)`.
- **Do not rename existing objects** without checking the PlayMode tests: they may find objects by name. Older names such as `*Label`, `*Value` and `*Title` stay; new objects follow the table.

## 5. Look (shared UI art)

Fill this in per project. The list below is an example from a finished project; keep its shape: fonts by role, the panel effect, where shared sprites live.

- Fonts:
  - titles — `Bungee-Regular SDF`;
  - small titles and hints — `Bungee-Black SDF`;
  - numbers — `Anton-Regular SDF`.
- Panels get `UIOutlineShadow` (outline + shadow, optional rounding) with `UI_OutlineShadow.mat`. Vertical gradient — `UIVerticalGradient`.
- Shared sprites live in `Assets/ResourcesStatic/UI/General/`:
  - buttons — `Button Play Green Small.png` and similar;
  - footer hints — `Property 1=D-Pad Outline.png`, `Property 1=OK Outline.png`, `Property 1=light2.png`, `line.png`;
  - TV focus — `Property 1=focus.png`.
- Animations use DOTween, from the View, and the View kills them in `OnDestroy`. Reusable tweens go in `Code/Extensions/TweenExtensions`.

## 6. How prefabs are changed

Prefabs are owned by the Editor. Change them only when the user allows it, and only through a temporary editor script (`PrefabUtility`, `SerializedObject`, `AssetDatabase`) run through the Agent Bridge or the Unity CLI (see `AGENTS.md`): inside the open Editor, or in batch mode when none is open. Never hand-edit the prefab YAML. Delete the builder script once it has run.
