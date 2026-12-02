# AGENTS.md

Guidance for coding agents (Claude Code, Codex and others) working in this Unity project. `CLAUDE.md` imports this file, so both clients read the same rules. Replace every `<placeholder>` when you copy the template into a project, and delete sections that do not apply.

## Project

`<ProjectName>` — `<one line: genre, platforms>`. Built on **Zenject** DI and **Unity Addressables**. `README.md` is authoritative on architecture; read it before large changes and keep it in sync with the code (see [Documentation](#documentation)). The editor version is pinned in `ProjectSettings/ProjectVersion.txt` (**`<2022.3.x>`**).

## Git workflow and commit messages

### Branches and integration

- **`dev` is the main development and integration branch.** Start each feature from `dev` in its own **`feature/<short-name>`** branch.
- Keep a feature's work in its branch and integrate it into `dev` with a **squash merge**, so `dev` gets one commit per feature.
- **`master` is the release branch.** Releases are prepared from `dev` and named by platform and version, e.g. **Android 1.0.0**.
- Remote: `origin` → `<remote URL>`. Binary assets go through **Git LFS** (`.gitattributes`); install `git lfs` before cloning or committing, or LFS pointer files end up in the project.
- Check the real local and remote branches before branch operations.
- Commit, push or merge only when the user asks.

### Commit titles

**`<prefix>: <short description>`** — lowercase prefix, concise English description.

| Prefix | Meaning | Example |
|---|---|---|
| `feat:` | A new feature or capability | `feat: save level progress` |
| `add:` | Added files or supporting content: tests, docs, assets | `add: input tests` |
| `edit:` | Changes to existing code, config or docs, including cleanup and refactoring | `edit: unify input services` |
| `fix:` | Bug fixes or optimizations | `fix: reduce input allocations` |

The same prefixes apply inside feature branches and to the final squash commit, whose title describes the combined result.

## Commands

There is no CLI build/test wrapper; everything runs through the Unity Editor or `Unity.exe -batchmode`.

- **Run:** open `<Assets/Scenes/Initial.unity>` (the only scene in Build Settings) and enter Play Mode. Other scenes load via Addressables.
- **Addressables:** *Window → Asset Management → Addressables → Groups* → *Build → New Build → Default Build Script*. To iterate without rebuilding bundles, set **Play Mode Script** to *Use Asset Database*.
- **Tests:** *Window → General → Test Runner*. Batch mode: `Unity.exe -runTests -batchmode -projectPath . -testPlatform EditMode -testResults results.xml` (or `PlayMode`); one test: `-testFilter "Namespace.ClassName.TestName"`.

## Architecture

Strict dependency direction: **Infrastructure → Services → Game Logic**. Namespace root `Code`; runtime code in the `Game` asmdef, editor code in `GameEditor`.

- **Composition root — `BootstrapInstaller`** (`Assets/Code/Infrastructure/Installers/`). Every service, factory, static-data service and game state is bound here; a new service goes into the matching `Bind*` method.
- **State machine.** Flow runs through `IStateMachine<IGameState>` states in `Infrastructure/StateMachine/Game/States/` (Bootstrap → LoadProgress → … → Menu → LoadLevel → GameLoop → Win/Lose). Don't bypass it for navigation.
- **Assets — `AssetProvider`.** Addressables cache with a **temp** store cleared on scene change and a **persistence** store that is never cleared.
- **Static data.** ScriptableObjects in `Assets/Resources/StaticData/`, loaded synchronously at boot.
- **Save system.** `ISaveLoadFacade` over PlayerPrefs / JSON backends; progress through `IPersistenceProgressService`.
- **TV (if the project targets Android TV).** One UI asset tree for every platform; the `IsTv` flag drives TV input and navigation services only. TV MonoBehaviours (`TVScreen`, `TVSelectable`) reach services through the static `TVPlatformBootstrap` locator because they can't be injected.

## Development rules

### Stack

**Zenject** (DI), **UniTask** (async), **DOTween** (tweens), **Addressables**, **uGUI** (runtime UI), **UI Toolkit** (editor windows only). These are trusted; don't audit or second-guess them. Write code against the pinned Unity version, not newer APIs.

### Code style

- **Strict Microsoft C# style.** Private fields `_camelCase`; `readonly` wherever possible; Allman braces. Explicit types for locals, loop variables and `out` declarations — **no `var`**, even for obvious types. Expression-bodied members (`=>`) for one-liners.
- **Member order:** constants / `static readonly` → serialized and private fields → properties → events → constructor (or Zenject `Constructor()` init) → public methods → private methods. Mirror a neighbouring class.
- **No defensive null-checks.** Don't guard serialized or injected references "just in case": a missing asset, unassigned field or forgotten binding must throw a loud `NullReferenceException`. Check for `null` only where it is a real state the logic branches on.
- **Extensions** go in `Assets/Code/Extensions` as `*Extensions` classes.
- **`Constructor()` init idiom.** Plain C# classes created manually use `public void Constructor(...)`; this is the project convention, not something to "fix" into a real constructor.
- **Paths via `ResourcePath`.** Addressables / Resources addresses are constants in `Code.Services.Factories.ResourcePath`; add a constant instead of an inline string.

### Core patterns

- **Service per feature:** `IFooService` + `FooService`, bound with `Container.BindInterfacesTo<FooService>().AsSingle()`. Per-frame work uses `ITickable`.
- **Factories:** a complex entity gets its own factory deriving from `Factory` — loads the prefab via `IAssetProvider`, instantiates via `IInstantiator`, async `UniTask`. Trivial UI goes through a general factory such as `UIFactory`. Ask when unsure.
- **OOP / SOLID** strictly: no service locators and no static singletons for runtime logic.
- **Async = UniTask**, not `Task` or coroutines, in new code.

### UI

- **MVVM for new UI:** the View only displays (and may animate); the ViewModel pulls model data and computes presentation values; the Model owns the data. Leave legacy windows as they are unless asked.
- **Read [`Docs/UI-Rules.md`](Docs/UI-Rules.md) before creating or changing any UI prefab:** HUD vs window vs popup, the `BG` / `Header` / `Body` / `Footer` layout, parent-relative anchors, naming, shared art.

### Shaders

- Target the project's **active** pipeline (check `GraphicsSettings` → `m_CustomRenderPipeline`); don't switch pipelines or assign a pipeline asset unless asked.
- **Built-in:** `CGPROGRAM` / `UnityCG.cginc`. **URP:** `Custom/URP/<Name>`, `"RenderPipeline" = "UniversalPipeline"`, `HLSLPROGRAM`, URP includes, properties in `CBUFFER_START(UnityPerMaterial)`, no `MaterialPropertyBlock` for per-instance values.
- **Mobile / TV hardware** (tile-based GPUs, fill rate is the limit): `half` / `fixed` by default and `float` only where range matters; `#pragma target 3.0` for world, `2.0` for UI; UV math in the vertex stage; `shader_feature_local` / `multi_compile_local` only.
- **Ask first** before: screen grab or depth sampling, HDR or real-time shadows, new full-screen passes (ask whether it can be baked), `clip()` / `discard` outside UI masking, variable-count loops or non-uniform branching in the fragment stage, per-pixel procedural full-screen backgrounds.
- **Hand-written shaders only;** Shader Graph only when asked.
- Shaders aren't compiled from the agent's side: tell the user to recompile and check the Frame Debugger / GPU profiler; never claim a shader works.

### Testing

Unit tests are **optional and per task.** After a feature, **ask** whether tests are wanted. Tests live in `Assets/Tests/{EditMode,PlayMode}`.

### Folders

- `Assets/Code` — runtime and editor code.
- `Assets/Tests` — EditMode and PlayMode tests.
- `Assets/Resources/StaticData` — ScriptableObject configs.
- `Assets/ResourcesAddresable` — prefabs and scenes loaded through Addressables.
- `Docs/` — `UI-Rules.md` and other standing project rules.

## Working through the filesystem

- **Edit only code files by default:** `.cs`, `.shader`, `.hlsl`. Read anything else freely, but change `.prefab`, `.unity`, `.asset`, `.mat` or `.meta` only when the user allows it, and then as described below — never by hand-editing YAML.
- **`.meta` / GUID hygiene.** Never hand-author `.meta` files or invent GUIDs. When moving or deleting a file, move or delete its `.meta` with it. A new `.cs` has no `.meta` until Unity recompiles.
- **Drive Unity through a tool, not the user.**
  - **Unity 6+:** install `com.unity.pipeline` and use the Unity CLI (`unity command`, `script eval`) against the open Editor.
  - **Unity 2021.3–2023:** install the Agent Bridge (`Pipelines/UnityAgentBridge` of AI-ComfyUIPipeline) and use its client: `agent_bridge.py status | refresh | exec <Namespace.Class.Method> | test --platform EditMode|PlayMode [--filter <regex>] | quit`. Jobs run in the user's open Editor; with none open the client runs the same command in batch mode. Never start a batch run while the project is open in an Editor.
  - After code changes run at least `refresh` (compile errors come back in the result); after gameplay or UI changes run the relevant tests. Report actual results; visuals and devices stay the user's to check.
  - Without either tool: write carefully and tell the user to recompile and run the Test Runner; say "written, needs an in-Editor build/test", never "works".
- **Changing prefabs, scenes and `.asset` files** (with the user's permission): a temporary `public static void Run()` editor script using `PrefabUtility.LoadPrefabContents` / `SerializedObject` / `AssetDatabase`, safe to run twice, logging `[<ScriptName>] Done`. Run it through the bridge or CLI, read the log, check that `git diff` touches only the intended objects, then delete the script and its `.meta` at once.

## Documentation

- After a feature changes architecture, flow, controls, assets or rules, update `README.md` and these rules in the same branch. Remove references to files that no longer exist.
- Docs are in English; per-feature reports may be in the user's language.

## Context management

Long sessions degrade: older details get summarized away and mistakes become more likely. Keep the context lean and compress it before it fills up.

- **Automatic threshold.** The client should compact at about **75 %** of the context window. Claude Code: `"env": { "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": "75" }` in `.claude/settings.json` (shipped with this template). Codex: `model_auto_compact_token_limit` in `config.toml`, set to about 75 % of the model's window. See the pipeline's `Docs/CONTEXT.md`.
- **Checkpoints.** Agents can't see an exact usage percentage, so check at natural boundaries: a finished step, before a large new step, before or after a long build or test log. If the session is long (many files read, long logs, several finished steps), stop at that boundary instead of starting the next step:
  1. Write a handoff note to `Docs/Sessions/<yyyy-MM-dd>-<topic>.md`: goal, decisions, what is done (files, commits), what is left, open questions, commands to resume.
  2. Ask the user to run `/compact` (Claude Code, Codex), or compact yourself if the client lets the agent do it, then continue from the note.
- **Delegate wide reads.** Broad searches, log analysis and long reviews go to a subagent that returns only its conclusion.
- **Read narrowly.** Read the needed lines of a large file rather than the whole file; filter logs (`grep`, `-level error`) instead of dumping them.
- Never stop in the middle of an edit that leaves the project uncompilable; finish the step first.
