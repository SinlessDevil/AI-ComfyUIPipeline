using System;

namespace SinlessDevil.AgentBridge
{
    // A request the agent drops into Temp/AgentBridge/inbox as <id>.json.
    [Serializable]
    public class AgentBridgeJob
    {
        public string Id;
        // ping | refresh | execute | test | quit
        public string Type;
        // execute: full static method name, e.g. "Code.Editor.MyMigration.Run".
        public string Method;
        // test: EditMode | PlayMode.
        public string Platform;
        // test: regex over full test names; empty runs the whole platform.
        public string Filter;
        // Internal: 0 = new, 1 = refresh requested, waiting for the import / compile to settle.
        public int Stage;
        // Internal: EditorApplication.timeSinceStartup when the refresh was requested.
        public double RefreshedAt;
        public long CreatedAt;
    }

    // The answer the bridge writes to Temp/AgentBridge/outbox/<id>.json.
    [Serializable]
    public class AgentBridgeResult
    {
        public string Id;
        public string Type;
        // done | error
        public string Status;
        public string Error;
        public string[] Log = Array.Empty<string>();
        public string[] CompileErrors = Array.Empty<string>();
        public int Passed;
        public int Failed;
        public int Skipped;
        public string[] Failures = Array.Empty<string>();
        public string ResultsPath;
        public double Seconds;
    }

    // Written every few seconds so the agent knows an Editor is listening.
    [Serializable]
    public class AgentBridgeHeartbeat
    {
        public int Pid;
        public string Project;
        public string UnityVersion;
        public long Time;
        public bool Compiling;
        public bool Playing;
        public string ActiveJob;
        public string[] CompileErrors = Array.Empty<string>();
    }
}
