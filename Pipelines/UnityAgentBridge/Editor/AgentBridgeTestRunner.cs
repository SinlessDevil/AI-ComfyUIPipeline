using UnityEditor.TestTools.TestRunner.Api;
using UnityEngine;

namespace SinlessDevil.AgentBridge
{
    // Runs a test job through the Test Runner API. Callbacks are registered again after every domain reload,
    // so a PlayMode run that reloads the domain still reports back.
    internal static class AgentBridgeTestRunner
    {
        private static TestRunnerApi _api;

        public static void Register()
        {
            _api = ScriptableObject.CreateInstance<TestRunnerApi>();
            _api.RegisterCallbacks(new Callbacks());
        }

        public static void Run(AgentBridgeJob job)
        {
            Filter filter = new Filter
            {
                testMode = job.Platform == "PlayMode" ? TestMode.PlayMode : TestMode.EditMode,
            };
            if (!string.IsNullOrEmpty(job.Filter))
                filter.groupNames = new[] { job.Filter };
            _api.Execute(new ExecutionSettings(filter));
        }

        private sealed class Callbacks : ICallbacks
        {
            public void RunStarted(ITestAdaptor testsToRun)
            {
            }

            public void RunFinished(ITestResultAdaptor result) => AgentBridge.FinishTests(result);

            public void TestStarted(ITestAdaptor test)
            {
            }

            public void TestFinished(ITestResultAdaptor result)
            {
            }
        }
    }
}
