# Context management for coding agents

Long sessions degrade: older details get summarized away and mistakes become more likely. The rule we use is to compress the context at about **75 %** of the window, automatically where the client supports it and at natural checkpoints otherwise.

## Automatic compaction

| Client | Setting |
|---|---|
| Claude Code | Environment variable `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE=75`. Per project in `.claude/settings.json`: `{ "env": { "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE": "75" } }`; for every project, in the user settings file `~/.claude/settings.json`. Auto-compact must stay enabled. |
| Codex | `model_auto_compact_token_limit` in `~/.codex/config.toml`, in tokens: about 75 % of the model's context window. Check the key against your Codex version. |

Manual compaction is `/compact` in both clients; it accepts an optional focus, e.g. `/compact keep the open decisions and the file list`.

## Checkpoints

An agent can't see its exact usage percentage, so the rules (see [the Unity rules template](../Templates/UnityProject/AGENTS.md#context-management)) ask it to check at natural boundaries — a finished step, before a large new step, around long build or test logs. When the session is long, it stops at that boundary, writes a handoff note (`Docs/Sessions/<yyyy-MM-dd>-<topic>.md`: goal, decisions, done, left, open questions, resume commands) and asks the user to compact, then continues from the note. It never stops halfway through an edit.

Keeping the context small in the first place matters more than compacting it: delegate wide searches and log analysis to subagents that return only conclusions, read the needed lines of large files, and filter logs.
