#!/usr/bin/env python3
"""Agent-side client of the Unity Agent Bridge.

With an open Editor that has the package, jobs go through Temp/AgentBridge (no restart, no focus needed).
Without one, the same commands fall back to a Unity batch-mode run.

  python agent_bridge.py status
  python agent_bridge.py refresh
  python agent_bridge.py exec Code.Editor.MyMigration.Run
  python agent_bridge.py test --platform PlayMode --filter AllGamesSmokeTests
  python agent_bridge.py quit      # close the Editor (for a headless one started with -agentBridge)

Options: --project <path> (default: the nearest folder with Assets/ and ProjectSettings/ above the cwd),
--timeout <seconds>, --unity <Unity.exe> (or env UNITY_EDITOR_PATH), --batch to force batch mode.
Prints the result as JSON; exit code 0 = done, 1 = error, 2 = timeout / no Editor available.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path

HEARTBEAT_MAX_AGE = 15


def find_project(start):
    path = Path(start).resolve()
    for candidate in [path, *path.parents]:
        if (candidate / 'Assets').is_dir() and (candidate / 'ProjectSettings').is_dir():
            return candidate
    sys.exit('No Unity project found above ' + str(path))


def bridge_dir(project):
    return project / 'Temp' / 'AgentBridge'


def read_json(path):
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return None


def pid_alive(pid):
    if os.name == 'nt':
        out = subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/NH'], capture_output=True, text=True).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def live_heartbeat(project):
    beat = read_json(bridge_dir(project) / 'heartbeat.json')
    if not beat:
        return None
    if time.time() - beat.get('Time', 0) > HEARTBEAT_MAX_AGE or not pid_alive(beat.get('Pid', 0)):
        return None
    return beat


def editor_version(project):
    text = (project / 'ProjectSettings' / 'ProjectVersion.txt').read_text(encoding='utf-8')
    return re.search(r'm_EditorVersion: (\S+)', text).group(1)


def find_unity(project, explicit):
    if explicit:
        return explicit
    if os.environ.get('UNITY_EDITOR_PATH'):
        return os.environ['UNITY_EDITOR_PATH']
    version = editor_version(project)
    roots = []
    hub = Path(os.environ.get('APPDATA', '')) / 'UnityHub' / 'secondaryInstallPath.json'
    if hub.is_file():
        custom = read_json(hub)
        if custom:
            roots.append(Path(custom))
    roots += [Path('C:/Program Files/Unity/Hub/Editor'), Path('/Applications/Unity/Hub/Editor'), Path.home() / 'Unity/Hub/Editor']
    for root in roots:
        for exe in ('Editor/Unity.exe', 'Unity.app/Contents/MacOS/Unity', 'Editor/Unity'):
            candidate = root / version / exe
            if candidate.is_file():
                return str(candidate)
    sys.exit(f'Unity {version} not found; pass --unity or set UNITY_EDITOR_PATH')


def submit(project, job, timeout):
    root = bridge_dir(project)
    job['Id'] = job.get('Id') or uuid.uuid4().hex[:12]
    job['CreatedAt'] = int(time.time() * 1000)
    inbox = root / 'inbox'
    inbox.mkdir(parents=True, exist_ok=True)
    temporary = inbox / (job['Id'] + '.tmp')
    temporary.write_text(json.dumps(job), encoding='utf-8')
    temporary.rename(inbox / (job['Id'] + '.json'))
    answer = root / 'outbox' / (job['Id'] + '.json')
    deadline = time.time() + timeout
    while time.time() < deadline:
        result = read_json(answer) if answer.is_file() else None
        if result:
            return result
        if not live_heartbeat(project):
            return {'Id': job['Id'], 'Status': 'error', 'Error': 'The Editor stopped answering'}
        time.sleep(0.5)
    return {'Id': job['Id'], 'Status': 'timeout', 'Error': f'No answer in {timeout} s; the job may still be running'}


def run_batch(project, unity, job, timeout):
    logs = bridge_dir(project).parent / 'AgentBridgeBatch'
    logs.mkdir(parents=True, exist_ok=True)
    stamp = uuid.uuid4().hex[:8]
    log = logs / f'{job["Type"]}-{stamp}.log'
    command = [unity, '-batchmode', '-projectPath', str(project), '-logFile', str(log)]
    xml = None
    if job['Type'] == 'execute':
        command += ['-quit', '-executeMethod', job['Method']]
    elif job['Type'] == 'test':
        xml = logs / f'test-{stamp}.xml'
        command += ['-runTests', '-testPlatform', job.get('Platform') or 'EditMode', '-testResults', str(xml)]
        if job.get('Filter'):
            command += ['-testFilter', job['Filter']]
    else:
        command += ['-quit']
    started = time.time()
    try:
        code = subprocess.run(command, timeout=timeout).returncode
    except subprocess.TimeoutExpired:
        return {'Type': job['Type'], 'Status': 'timeout', 'Error': f'Batch run exceeded {timeout} s', 'Log': [str(log)]}
    text = log.read_text(encoding='utf-8', errors='replace') if log.is_file() else ''
    result = {'Type': job['Type'], 'Mode': 'batch', 'Seconds': round(time.time() - started, 1), 'Log': [str(log)]}
    result['CompileErrors'] = sorted(set(re.findall(r'^.*error CS\d+.*$', text, re.M)))[:50]
    if xml and xml.is_file():
        head = re.search(r'<test-run [^>]*', xml.read_text(encoding='utf-8', errors='replace'))
        if head:
            for key in ('passed', 'failed', 'skipped'):
                found = re.search(rf'\b{key}="(\d+)"', head.group(0))
                result[key.capitalize()] = int(found.group(1)) if found else 0
        result['ResultsPath'] = str(xml)
        failures = re.findall(r'<test-case [^>]*fullname="([^"]+)"[^>]*result="Failed"', xml.read_text(encoding='utf-8', errors='replace'))
        result['Failures'] = failures
    ok = code == 0 and not result['CompileErrors']
    result['Status'] = 'done' if ok else 'error'
    if not ok:
        result['Error'] = f'Unity exited with {code}' if code else 'Compile errors'
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('command', choices=['status', 'ping', 'refresh', 'exec', 'test', 'quit'])
    parser.add_argument('method', nargs='?', help='exec: Namespace.Class.Method')
    parser.add_argument('--platform', default='EditMode', choices=['EditMode', 'PlayMode'])
    parser.add_argument('--filter', default='')
    parser.add_argument('--project', default='.')
    parser.add_argument('--timeout', type=float, default=900)
    parser.add_argument('--unity')
    parser.add_argument('--batch', action='store_true', help='Use batch mode even if an Editor is open')
    args = parser.parse_args()

    project = find_project(args.project)
    beat = live_heartbeat(project)
    if args.command == 'status':
        print(json.dumps({'project': str(project), 'editor': beat}, indent=2))
        return 0 if beat else 2

    job = {'Type': {'exec': 'execute'}.get(args.command, args.command)}
    if args.command == 'exec':
        if not args.method:
            parser.error('exec needs a method name')
        job['Method'] = args.method
    if args.command == 'test':
        job['Platform'] = args.platform
        job['Filter'] = args.filter

    if beat and not args.batch:
        result = submit(project, job, args.timeout)
        result['Mode'] = 'bridge'
    elif args.command in ('ping', 'quit'):
        result = {'Status': 'error', 'Error': 'No open Editor with the Agent Bridge'}
    else:
        result = run_batch(project, find_unity(project, args.unity), job, args.timeout)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return {'done': 0, 'error': 1}.get(result.get('Status'), 2)


if __name__ == '__main__':
    sys.exit(main())
