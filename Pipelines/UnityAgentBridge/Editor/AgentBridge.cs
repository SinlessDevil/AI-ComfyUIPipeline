using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Reflection;
using UnityEditor;
using UnityEditor.Compilation;
using UnityEditor.TestTools.TestRunner.Api;
using UnityEngine;

namespace SinlessDevil.AgentBridge
{
    // Lets a local coding agent drive this open Editor through files in Temp/AgentBridge:
    // inbox/<id>.json in, outbox/<id>.json out, heartbeat.json while listening. One job at a time, oldest first.
    // Every job except ping first refreshes the AssetDatabase, so new or changed scripts compile before it runs.
    [InitializeOnLoad]
    public static class AgentBridge
    {
        private const double PollInterval = 0.25;
        private const double HeartbeatInterval = 2.0;
        // A refresh may start the compile a moment later; don't read results before this has passed.
        private const double RefreshSettleTime = 1.0;
        private const string BatchFlag = "-agentBridge";

        private static readonly string ProjectPath = Directory.GetParent(Application.dataPath).FullName;
        private static readonly string Root = Path.Combine(ProjectPath, "Temp", "AgentBridge");
        private static readonly string InboxPath = Path.Combine(Root, "inbox");
        private static readonly string OutboxPath = Path.Combine(Root, "outbox");
        private static readonly string ActivePath = Path.Combine(Root, "active.json");
        private static readonly string CompileErrorsPath = Path.Combine(Root, "compile-errors.json");
        private static readonly string HeartbeatPath = Path.Combine(Root, "heartbeat.json");
        private static readonly List<string> CompileErrors = new List<string>();

        private static double _nextPoll;
        private static double _nextHeartbeat;

        static AgentBridge()
        {
            if (Application.isBatchMode && !Environment.GetCommandLineArgs().Contains(BatchFlag))
                return;
            Directory.CreateDirectory(InboxPath);
            Directory.CreateDirectory(OutboxPath);
            CompilationPipeline.compilationStarted += OnCompilationStarted;
            CompilationPipeline.assemblyCompilationFinished += OnAssemblyCompilationFinished;
            CompilationPipeline.compilationFinished += OnCompilationFinished;
            AgentBridgeTestRunner.Register();
            EditorApplication.update += Update;
            EditorApplication.quitting += () => File.Delete(HeartbeatPath);
        }

        public static void FinishTests(ITestResultAdaptor run)
        {
            AgentBridgeJob job = LoadActive();
            if (job == null || job.Type != "test" || job.Stage != 2)
                return;

            AgentBridgeResult result = NewResult(job);
            List<string> failures = new List<string>();
            CountTests(run, result, failures);
            result.Failures = failures.ToArray();
            result.ResultsPath = Path.Combine(OutboxPath, job.Id + ".xml");
            File.WriteAllText(result.ResultsPath, run.ToXml().OuterXml);
            result.Status = result.Failed == 0 ? "done" : "error";
            result.Error = result.Failed == 0 ? null : $"{result.Failed} test(s) failed";
            Finish(job, result);
        }

        private static void Update()
        {
            double now = EditorApplication.timeSinceStartup;
            if (now >= _nextHeartbeat)
            {
                _nextHeartbeat = now + HeartbeatInterval;
                WriteHeartbeat();
            }
            if (now < _nextPoll)
                return;
            _nextPoll = now + PollInterval;
            if (EditorApplication.isCompiling || EditorApplication.isUpdating)
                return;

            AgentBridgeJob job = LoadActive() ?? TakeNext();
            if (job != null)
                Process(job);
        }

        private static void Process(AgentBridgeJob job)
        {
            if (job.Stage == 2)
                return;
            if (job.Type == "ping")
            {
                Finish(job, Done(job));
                return;
            }
            if (job.Type == "quit")
            {
                Finish(job, Done(job));
                EditorApplication.Exit(0);
                return;
            }
            if (job.Type != "refresh" && job.Type != "execute" && job.Type != "test")
            {
                Finish(job, Failed(job, $"Unknown job type '{job.Type}'"));
                return;
            }
            if (EditorApplication.isPlayingOrWillChangePlaymode && job.Stage == 0)
            {
                Finish(job, Failed(job, "The Editor is in Play Mode; stop it and send the job again"));
                return;
            }
            if (job.Stage == 0)
            {
                job.Stage = 1;
                job.RefreshedAt = EditorApplication.timeSinceStartup;
                SaveActive(job);
                AssetDatabase.Refresh();
                return;
            }
            if (EditorApplication.timeSinceStartup - job.RefreshedAt < RefreshSettleTime)
                return;

            string[] errors = ReadCompileErrors();
            if (errors.Length > 0)
            {
                AgentBridgeResult result = Failed(job, "Scripts have compile errors");
                result.CompileErrors = errors;
                Finish(job, result);
                return;
            }

            if (job.Type == "refresh")
                Finish(job, Done(job));
            else if (job.Type == "execute")
                Finish(job, Execute(job));
            else
                StartTests(job);
        }

        private static AgentBridgeResult Execute(AgentBridgeJob job)
        {
            MethodInfo method = FindMethod(job.Method);
            if (method == null)
                return Failed(job, $"Static method without parameters '{job.Method}' not found");

            List<string> log = new List<string>();
            bool loggedError = false;
            Application.LogCallback capture = (message, stackTrace, type) =>
            {
                bool isError = type == LogType.Error || type == LogType.Exception || type == LogType.Assert;
                loggedError |= isError;
                log.Add(isError ? $"[{type}] {message}\n{stackTrace}" : $"[{type}] {message}");
            };

            Application.logMessageReceived += capture;
            try
            {
                method.Invoke(null, null);
                AssetDatabase.SaveAssets();
            }
            catch (TargetInvocationException exception)
            {
                Exception inner = exception.InnerException ?? exception;
                AgentBridgeResult crashed = Failed(job, $"{inner.GetType().Name}: {inner.Message}\n{inner.StackTrace}");
                crashed.Log = log.ToArray();
                return crashed;
            }
            finally
            {
                Application.logMessageReceived -= capture;
            }

            AgentBridgeResult result = loggedError ? Failed(job, "The method logged errors") : Done(job);
            result.Log = log.ToArray();
            return result;
        }

        private static void StartTests(AgentBridgeJob job)
        {
            job.Stage = 2;
            SaveActive(job);
            AgentBridgeTestRunner.Run(job);
        }

        private static MethodInfo FindMethod(string fullName)
        {
            int dot = fullName?.LastIndexOf('.') ?? -1;
            if (dot <= 0)
                return null;
            string typeName = fullName.Substring(0, dot);
            string methodName = fullName.Substring(dot + 1);
            foreach (System.Reflection.Assembly assembly in AppDomain.CurrentDomain.GetAssemblies())
            {
                Type type = assembly.GetType(typeName);
                MethodInfo method = type?.GetMethod(methodName, BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static, null, Type.EmptyTypes, null);
                if (method != null)
                    return method;
            }
            return null;
        }

        private static void CountTests(ITestResultAdaptor node, AgentBridgeResult result, List<string> failures)
        {
            if (node.HasChildren)
            {
                foreach (ITestResultAdaptor child in node.Children)
                    CountTests(child, result, failures);
                return;
            }
            if (node.TestStatus == TestStatus.Passed)
                result.Passed++;
            else if (node.TestStatus == TestStatus.Failed)
            {
                result.Failed++;
                failures.Add($"{node.FullName}: {node.Message}");
            }
            else
                result.Skipped++;
        }

        private static AgentBridgeJob TakeNext()
        {
            string next = Directory.GetFiles(InboxPath, "*.json").OrderBy(File.GetCreationTimeUtc).FirstOrDefault();
            if (next == null)
                return null;

            AgentBridgeJob job;
            try
            {
                job = JsonUtility.FromJson<AgentBridgeJob>(File.ReadAllText(next));
            }
            catch (Exception exception)
            {
                job = new AgentBridgeJob { Id = Path.GetFileNameWithoutExtension(next), Type = "invalid" };
                File.Delete(next);
                Finish(job, Failed(job, "Invalid job JSON: " + exception.Message));
                return null;
            }

            File.Delete(next);
            if (string.IsNullOrEmpty(job.Id))
                job.Id = Path.GetFileNameWithoutExtension(next);
            if (job.CreatedAt == 0)
                job.CreatedAt = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            job.Stage = 0;
            SaveActive(job);
            return job;
        }

        private static AgentBridgeJob LoadActive() =>
            File.Exists(ActivePath) ? JsonUtility.FromJson<AgentBridgeJob>(File.ReadAllText(ActivePath)) : null;

        private static void SaveActive(AgentBridgeJob job) => WriteAtomic(ActivePath, JsonUtility.ToJson(job, true));

        private static void Finish(AgentBridgeJob job, AgentBridgeResult result)
        {
            result.Seconds = job.CreatedAt == 0 ? 0 : (DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() - job.CreatedAt) / 1000.0;
            WriteAtomic(Path.Combine(OutboxPath, job.Id + ".json"), JsonUtility.ToJson(result, true));
            File.Delete(ActivePath);
        }

        private static AgentBridgeResult NewResult(AgentBridgeJob job) => new AgentBridgeResult { Id = job.Id, Type = job.Type };

        private static AgentBridgeResult Done(AgentBridgeJob job)
        {
            AgentBridgeResult result = NewResult(job);
            result.Status = "done";
            return result;
        }

        private static AgentBridgeResult Failed(AgentBridgeJob job, string error)
        {
            AgentBridgeResult result = NewResult(job);
            result.Status = "error";
            result.Error = error;
            return result;
        }

        private static void WriteHeartbeat()
        {
            AgentBridgeJob active = LoadActive();
            AgentBridgeHeartbeat heartbeat = new AgentBridgeHeartbeat
            {
                Pid = System.Diagnostics.Process.GetCurrentProcess().Id,
                Project = ProjectPath,
                UnityVersion = Application.unityVersion,
                Time = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                Compiling = EditorApplication.isCompiling,
                Playing = EditorApplication.isPlaying,
                ActiveJob = active?.Id,
                CompileErrors = ReadCompileErrors(),
            };
            WriteAtomic(HeartbeatPath, JsonUtility.ToJson(heartbeat, true));
        }

        private static void OnCompilationStarted(object context) => CompileErrors.Clear();

        private static void OnAssemblyCompilationFinished(string assembly, CompilerMessage[] messages)
        {
            foreach (CompilerMessage message in messages)
            {
                if (message.type == CompilerMessageType.Error)
                    CompileErrors.Add($"{message.file}({message.line}): {message.message}");
            }
        }

        private static void OnCompilationFinished(object context) =>
            WriteAtomic(CompileErrorsPath, JsonUtility.ToJson(new AgentBridgeHeartbeat { CompileErrors = CompileErrors.ToArray() }));

        private static string[] ReadCompileErrors() =>
            File.Exists(CompileErrorsPath)
                ? JsonUtility.FromJson<AgentBridgeHeartbeat>(File.ReadAllText(CompileErrorsPath)).CompileErrors
                : Array.Empty<string>();

        private static void WriteAtomic(string path, string text)
        {
            string temporary = path + ".tmp";
            File.WriteAllText(temporary, text);
            if (File.Exists(path))
                File.Delete(path);
            File.Move(temporary, path);
        }
    }
}
