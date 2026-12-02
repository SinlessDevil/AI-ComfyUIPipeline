# Unity project rules template

Standing rules for coding agents in our Unity projects, taken from a production project (mobile + Android TV, Zenject, UniTask, DOTween, Addressables, uGUI) and made project-neutral.

| File | Purpose |
|---|---|
| [AGENTS.md](AGENTS.md) | The rules: git workflow and commit prefixes, architecture, code style, core patterns, UI, shaders, testing, filesystem limits, documentation, context management |
| [CLAUDE.md](CLAUDE.md) | One line, `@AGENTS.md`: Claude Code imports the same rules, so there is one source |
| [Docs/UI-Rules.md](Docs/UI-Rules.md) | uGUI rules: HUD / window / popup, `BG` / `Header` / `Body` / `Footer`, parent-relative anchors, naming, shared art |
| `.claude/settings.json` | Claude Code project settings: compact the context at 75 % |

## Use

1. Copy the folder's contents into the Unity project root (next to `Assets/`). Merge with an existing `AGENTS.md`, `CLAUDE.md` or `.claude/settings.json` instead of overwriting it.
2. Replace every `<placeholder>` in `AGENTS.md` and `Docs/UI-Rules.md`; delete sections that don't apply (TV, a pipeline the project doesn't use).
3. Add project-only facts under the matching section: compile symbols, editor tools, reference prefabs, shared fonts and sprites.
4. For Codex, set the compaction limit in `config.toml` as described in [Docs/CONTEXT.md](../../Docs/CONTEXT.md).

Agent prompt:

```text
Apply Templates/UnityProject from https://github.com/SinlessDevil/AI-ComfyUIPipeline to this
Unity project. Merge with the existing AGENTS.md / CLAUDE.md / .claude/settings.json, fill the
placeholders from the project itself (ProjectVersion.txt, git remote, scenes, folders) and list
what you could not determine.
```
