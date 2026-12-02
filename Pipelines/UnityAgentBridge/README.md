# Agent Bridge

Lets a local coding agent (Claude Code, Codex…) drive a Unity Editor without the user clicking anything: refresh and recompile, run a static editor method, run EditMode / PlayMode tests. Works on Unity 2021.3+, where the official `com.unity.pipeline` / `unity command` live control (Unity 6+) is not available. Editor only; nothing ships in a player build.

## How it works

The package listens in every open Editor of the project. The agent talks to it through files in `<project>/Temp/AgentBridge/`:

| File | Writer | Meaning |
|---|---|---|
| `heartbeat.json` | Editor, every 2 s | PID, Unity version, compiling / playing, active job, current compile errors |
| `inbox/<id>.json` | agent | a job: `ping`, `refresh`, `execute` (static method), `test`, `quit` |
| `outbox/<id>.json` | Editor | the result: status, error, captured log, compile errors, test counts and failures |
| `outbox/<id>.xml` | Editor | NUnit XML of a test job |

Every job except `ping` and `quit` first calls `AssetDatabase.Refresh()`, so scripts the agent has just written compile before the job runs; compile errors come back in the result instead of a hang. Jobs run one at a time and survive domain reloads (a PlayMode test run reports back after the reload). `Temp/` is not under version control and is cleared when the Editor closes.

## Agent client

`Tools~/agent_bridge.py` (Python 3, no dependencies). With an open Editor it uses the bridge; with none it falls back to a batch-mode run of the same command.

```text
python Packages/com.sinlessdevil.agent-bridge/Tools~/agent_bridge.py status
python Packages/com.sinlessdevil.agent-bridge/Tools~/agent_bridge.py exec Code.Editor.MyMigration.Run
python Packages/com.sinlessdevil.agent-bridge/Tools~/agent_bridge.py test --platform PlayMode --filter AllGamesSmokeTests
python Packages/com.sinlessdevil.agent-bridge/Tools~/agent_bridge.py refresh
python Packages/com.sinlessdevil.agent-bridge/Tools~/agent_bridge.py quit
```

It prints the result as JSON. Exit code: 0 done, 1 error, 2 timeout or no Editor. Batch mode needs the Editor executable: found through Unity Hub's install folder, or pass `--unity` / set `UNITY_EDITOR_PATH`. When the package is installed from Git, the script is in `Library/PackageCache/com.sinlessdevil.agent-bridge@<hash>/Tools~/`.

**Headless Editor.** `Unity.exe -batchmode -projectPath <project> -agentBridge` starts an Editor without a window that keeps the bridge open, so a series of jobs avoids a full batch start each time; end it with `quit`. Without `-agentBridge` the bridge stays off in batch mode.

## Install

Embedded: copy this folder into `<project>/Packages/`. From Git, add to `Packages/manifest.json`:

```json
"com.sinlessdevil.agent-bridge": "https://github.com/SinlessDevil/AI-ComfyUIPipeline.git?path=/Pipelines/UnityAgentBridge"
```

## Safety

The bridge runs any parameterless static method named in a job file under the project's `Temp/` folder: the same power as the Editor itself, limited to whoever can write to the project folder on this machine. It refuses `execute` and `test` while the Editor is in Play Mode. If the user has a prefab open in Prefab Mode, a method that saves that prefab can conflict with unsaved edits there.
