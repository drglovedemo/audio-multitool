"""The finishing step of an update (V7.45): a running program cannot replace its own files (Windows refuses), so a
small helper script replaces the app after it has closed. No Qt.

``start_helper`` (called as Audio Multitool quits after "Restart now") writes ``update-running.json`` next to
settings.json and starts the helper, detached: PowerShell on Windows, ``/bin/sh`` on a Mac. The helper:
1. waits for this copy of the app to close (at most ``CLOSE_S``);
2. renames the app's folder (or ``.app``) into the update's temporary folder, next to it (``old``);
3. moves the checked new copy into the app's place;
4. starts it and waits until the new copy confirms it started (``confirm_started`` writes the marker file named in
   ``update-running.json``), at most ``START_S``;
5. only then deletes the temporary folder with the old copy.
On any failure it puts the old copy back and starts it again. Either way it writes ``update-result.txt`` next to
settings.json (a code, the versions, and its log); the next start shows it (``take_result``). Settings, the programs
folder, the output folder and music are never touched: only the app's own folder is renamed.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from core import settings, system

from . import texts

RUNNING = 'update-running.json'     # next to settings.json while the finishing step works
RESULT = 'update-result.txt'        # what it reports, read (and deleted) at the next start
HELPER_START_S = 10                 # waiting for the helper to say it runs, before the app closes
CLOSE_S = 60                        # waiting for the old copy to close
MOVE_S = 30                         # retrying a rename (a virus scanner or Explorer may hold a file for a moment)
START_S = 90                        # waiting for the new copy to say it started
BUSY_S = 600                        # an ``update-running.json`` older than this is a leftover, not a running step
POWERSHELL = Path(os.environ.get('SystemRoot', r'C:\Windows')) / 'System32' / 'WindowsPowerShell' / 'v1.0' / \
    'powershell.exe'


def state_folder() -> Path:
    return settings.config_path().parent


def busy() -> bool:
    """Whether a finishing step may still be working (its ``update-running.json`` is recent)."""
    try:
        return time.time() - (state_folder() / RUNNING).stat().st_mtime < BUSY_S
    except OSError:
        return False


# ---------- the helper scripts ----------

WINDOWS_SCRIPT = r"""# Audio Multitool: finishes an update after the app has closed.
# Written by the app; deleted with its temporary folder.
$ErrorActionPreference = 'Stop'
$OldPid = __PID__
$Install = __INSTALL__
$New = __NEW__
$Work = __WORK__
$Old = Join-Path $Work 'old'
$Failed = Join-Path $Work 'failed'
$Marker = __MARKER__
$Result = __RESULT__
$Running = __RUNNING__
$From = __FROM__
$To = __TO__
$StartFile = __START_FILE__
$StartArgs = @(__START_ARGS__)
$CloseSeconds = __CLOSE_S__
$MoveSeconds = __MOVE_S__
$StartSeconds = __START_S__
$Log = New-Object System.Collections.Generic.List[string]
[System.IO.File]::WriteAllText((Join-Path $Work 'helper-started'), "$PID")

function Note([string]$Text) { $Log.Add((Get-Date -Format 'HH:mm:ss') + ' ' + $Text) }

function Finish([string]$Code, [string]$Kept) {
    $lines = @($Code, $From, $To, $Kept, $Install) + $Log.ToArray()
    $temp = $Result + '.tmp'
    [System.IO.File]::WriteAllLines($temp, [string[]]$lines, (New-Object System.Text.UTF8Encoding($false)))
    Move-Item -LiteralPath $temp -Destination $Result -Force
    Remove-Item -LiteralPath $Running -Force -ErrorAction SilentlyContinue
}

function Move-Folder([string]$Source, [string]$Target) {
    $until = (Get-Date).AddSeconds($MoveSeconds)
    while ($true) {
        try {
            [System.IO.Directory]::Move($Source, $Target)
            Note "moved $Source to $Target"
            return $true
        } catch {
            if ((Get-Date) -gt $until) {
                Note "could not move $Source to ${Target}: $($_.Exception.Message)"
                return $false
            }
            Start-Sleep -Milliseconds 500
        }
    }
}

function Start-App {
    try {
        # Not Start-Process: it takes brackets in a folder's name for a pattern and then finds nothing.
        $start = New-Object System.Diagnostics.ProcessStartInfo($StartFile, ($StartArgs -join ' '))
        $start.WorkingDirectory = $Install
        $start.UseShellExecute = $false
        $start.CreateNoWindow = $true    # no console window (the tests' stand-in would open one; the app has none)
        $process = [System.Diagnostics.Process]::Start($start)
        $null = $process.Handle          # kept, so its exit code can be read later
        Note "started $StartFile (process $($process.Id))"
        return $process
    } catch {
        Note "could not start ${StartFile}: $($_.Exception.Message)"
        return $null
    }
}

try {
    Note "waiting for Audio Multitool $From (process $OldPid) to close"
    $closing = Get-Process -Id $OldPid -ErrorAction SilentlyContinue
    if ($closing -and -not $closing.WaitForExit($CloseSeconds * 1000)) {
        Note 'it did not close'
        Finish 'not-closed' ''
        exit 1
    }
    if (-not (Move-Folder $Install $Old)) {
        Finish 'in-use' ''
        Start-App | Out-Null
        exit 1
    }
    if (-not (Move-Folder $New $Install)) {
        if (Move-Folder $Old $Install) {
            Finish 'move-new' ''
            Start-App | Out-Null
        } else {
            Finish 'rollback-failed' $Old
        }
        exit 1
    }
    $app = Start-App
    $deadline = (Get-Date).AddSeconds($StartSeconds)
    while ($app -and -not (Test-Path -LiteralPath $Marker) -and -not $app.HasExited -and (Get-Date) -lt $deadline) {
        Start-Sleep -Milliseconds 250
    }
    if (Test-Path -LiteralPath $Marker) {
        Note "version $To started"
        Finish 'ok' ''
        Start-Sleep -Milliseconds 500
        Remove-Item -LiteralPath $Work -Recurse -Force -ErrorAction SilentlyContinue
        exit 0
    }
    if ($app -and -not $app.HasExited) {
        Note "version $To is running but did not confirm; the old version is kept"
        Finish 'unconfirmed' $Old
        exit 0
    }
    if ($app) { Note "version $To closed at once (exit code $($app.ExitCode))" }
    if (Move-Folder $Install $Failed) {
        if (Move-Folder $Old $Install) {
            Finish 'did-not-start' ''
            Start-App | Out-Null
            exit 1
        }
        Move-Folder $Failed $Install | Out-Null
    }
    Finish 'rollback-failed' $Old
    exit 1
} catch {
    Note "unexpected problem: $($_.Exception.Message)"
    if (-not (Test-Path -LiteralPath $Install) -and (Test-Path -LiteralPath $Old)) {
        if (Move-Folder $Old $Install) {
            Finish 'error' ''
            Start-App | Out-Null
            exit 1
        }
        Finish 'rollback-failed' $Old
        exit 1
    }
    Finish 'error' ''
    exit 1
}
"""

MAC_SCRIPT = r"""#!/bin/sh
# Audio Multitool: finishes an update after the app has closed.
# Written by the app; deleted with its temporary folder.
OLD_PID=__PID__
INSTALL=__INSTALL__
NEW=__NEW__
WORK=__WORK__
OLD="$WORK/old"
FAILED="$WORK/failed"
MARKER=__MARKER__
RESULT=__RESULT__
RUNNING=__RUNNING__
FROM=__FROM__
TO=__TO__
CLOSE_S=__CLOSE_S__
MOVE_S=__MOVE_S__
START_S=__START_S__
LOG=''
APP_PID=''
echo "$$" > "$WORK/helper-started"

note() {
    LOG="$LOG$(date +%H:%M:%S) $1
"
}

finish() {
    printf '%s\n%s\n%s\n%s\n%s\n%s' "$1" "$FROM" "$TO" "$2" "$INSTALL" "$LOG" > "$RESULT.tmp" &&
        mv -f "$RESULT.tmp" "$RESULT"
    rm -f "$RUNNING"
}

move() {
    tries=0
    while [ "$tries" -lt $((MOVE_S * 4)) ]; do
        if [ ! -e "$2" ] && mv "$1" "$2" 2>/dev/null; then
            note "moved $1 to $2"
            return 0
        fi
        sleep 0.25
        tries=$((tries + 1))
    done
    note "could not move $1 to $2"
    return 1
}

start_app() {
    # Started from a subshell that ends at once, so the app is not this script's child (its end is then seen), with
    # nothing of the subshell's output kept open (else the subshell would wait for the app to end).
    APP_PID=$( (cd / && exec __START__) >/dev/null 2>&1 </dev/null & echo $! )
    note "started $INSTALL (process $APP_PID)"
}

alive() {
    [ -n "$1" ] && kill -0 "$1" 2>/dev/null
}

note "waiting for Audio Multitool $FROM (process $OLD_PID) to close"
tries=0
while alive "$OLD_PID"; do
    if [ "$tries" -ge $((CLOSE_S * 4)) ]; then
        note 'it did not close'
        finish not-closed ''
        exit 1
    fi
    sleep 0.25
    tries=$((tries + 1))
done
if ! move "$INSTALL" "$OLD"; then
    finish in-use ''
    start_app
    exit 1
fi
if ! move "$NEW" "$INSTALL"; then
    if move "$OLD" "$INSTALL"; then
        finish move-new ''
        start_app
    else
        finish rollback-failed "$OLD"
    fi
    exit 1
fi
start_app
tries=0
while [ ! -e "$MARKER" ] && alive "$APP_PID" && [ "$tries" -lt $((START_S * 4)) ]; do
    sleep 0.25
    tries=$((tries + 1))
done
if [ -e "$MARKER" ]; then
    note "version $TO started"
    finish ok ''
    sleep 0.5
    rm -rf "$WORK"
    exit 0
fi
if alive "$APP_PID"; then
    note "version $TO is running but did not confirm; the old version is kept"
    finish unconfirmed "$OLD"
    exit 0
fi
note "version $TO closed at once"
if move "$INSTALL" "$FAILED"; then
    if move "$OLD" "$INSTALL"; then
        finish did-not-start ''
        start_app
        exit 1
    fi
    move "$FAILED" "$INSTALL"
fi
finish rollback-failed "$OLD"
exit 1
"""


def _ps(value) -> str:
    """A text for PowerShell, which takes curly quotes for plain ones (a folder called O’Brien): each is doubled."""
    return "'" + re.sub("(['\u2018-\u201b])", r'\1\1', str(value)) + "'"


def _sh(value) -> str:
    return "'" + str(value).replace("'", "'\\''") + "'"


@dataclass(frozen=True)
class Plan:
    """Everything the helper needs. ``start``: the command that starts the app at ``install`` (the same for the new
    copy and, after a failure, the old one)."""
    pid: int
    install: Path
    new: Path
    work: Path
    old_version: str
    new_version: str
    start: tuple[str, ...]
    windows: bool = system.IS_WINDOWS

    @property
    def marker(self) -> Path:
        return self.work / 'started'

    @property
    def script(self) -> Path:
        return self.work / ('finish-update.ps1' if self.windows else 'finish-update.sh')


def script_text(plan: Plan, close_s: int = CLOSE_S, move_s: int = MOVE_S, start_s: int = START_S) -> str:
    quote = _ps if plan.windows else _sh
    values = {'__PID__': str(int(plan.pid)), '__INSTALL__': quote(plan.install), '__NEW__': quote(plan.new),
              '__WORK__': quote(plan.work), '__MARKER__': quote(plan.marker),
              '__RESULT__': quote(state_folder() / RESULT), '__RUNNING__': quote(state_folder() / RUNNING),
              '__FROM__': quote(plan.old_version), '__TO__': quote(plan.new_version),
              '__CLOSE_S__': str(int(close_s)), '__MOVE_S__': str(int(move_s)), '__START_S__': str(int(start_s))}
    if plan.windows:
        values['__START_FILE__'] = quote(plan.start[0])
        # The script joins the arguments with spaces, so each is quoted the Windows way first (paths have spaces).
        values['__START_ARGS__'] = ', '.join(quote(subprocess.list2cmdline([arg])) for arg in plan.start[1:])
        text = WINDOWS_SCRIPT
    else:
        values['__START__'] = ' '.join(quote(arg) for arg in plan.start)
        text = MAC_SCRIPT
    for key, value in values.items():
        text = text.replace(key, value)
    return text


def write_script(plan: Plan, **timeouts) -> Path:
    """Write the helper into the update's temporary folder. PowerShell 5 reads a file without a byte-order mark in
    the old Windows code page, so the Windows script gets one (paths may hold any letter)."""
    text = script_text(plan, **timeouts)
    data = ('\ufeff' + text.replace('\n', '\r\n')).encode('utf-8') if plan.windows else text.encode('utf-8')
    plan.script.write_bytes(data)
    if not plan.windows:
        os.chmod(plan.script, 0o700)
    return plan.script


def command(plan: Plan) -> list[str]:
    if plan.windows:
        return [str(POWERSHELL), '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-File',
                str(plan.script)]
    return ['/bin/sh', str(plan.script)]


def launch(plan: Plan, env: dict | None = None) -> subprocess.Popen:
    """Start the helper so that it outlives this program (no console window; on a Mac its own session)."""
    options = dict(stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True,
                   cwd=str(plan.work.parent), env=env)
    if not plan.windows:
        return subprocess.Popen(command(plan), start_new_session=True, **options)
    flags = subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP
    try:                    # leave a job the app may run in (some launchers end their job's programs when they close)
        return subprocess.Popen(command(plan), creationflags=flags | subprocess.CREATE_BREAKAWAY_FROM_JOB, **options)
    except OSError:
        return subprocess.Popen(command(plan), creationflags=flags, **options)


def start_helper(plan: Plan, env: dict | None = None, **timeouts) -> subprocess.Popen:
    """Write ``update-running.json`` and the helper, and start it. If it cannot start, nothing is left behind and
    UpdateFailed says why."""
    from .prepare import UpdateFailed
    running = state_folder() / RUNNING
    try:
        running.parent.mkdir(parents=True, exist_ok=True)
        running.write_bytes(json.dumps({'from': plan.old_version, 'to': plan.new_version, 'marker': str(plan.marker),
                                        'install': str(plan.install)}).encode())
        for left in (plan.work / 'helper-started', plan.marker):    # from an earlier try: they would answer for this one
            left.unlink(missing_ok=True)
        write_script(plan, **timeouts)
        helper = launch(plan, env)
        problem = _wait_until_running(plan, helper)
    except OSError as error:
        problem = error.strerror or str(error)
    if problem:
        try:
            running.unlink()
        except OSError:
            pass
        raise UpdateFailed(texts.HELPER_FAILED.format(reason=problem))
    return helper


def _wait_until_running(plan: Plan, helper: subprocess.Popen) -> str | None:
    """The helper's first step writes ``helper-started``. A helper that ends before that was refused (for example
    a computer whose rules allow only signed PowerShell scripts): then the app must stay open. Returns the problem."""
    deadline = time.time() + HELPER_START_S
    while time.time() < deadline:
        if (plan.work / 'helper-started').exists():
            return None
        if helper.poll() is not None:
            return texts.HELPER_ENDED.format(code=helper.returncode)
        time.sleep(0.05)
    return None                         # slow to start, but running: it carries on


# ---------- the next start ----------

def confirm_started(version: str) -> dict | None:
    """Called as a copy of the app starts: if a finishing step is waiting for this version, write its marker (the
    helper then deletes the old copy) and return what was updated ({'from', 'to', ...}); else None. Quick: one small
    file is looked at."""
    try:
        data = json.loads((state_folder() / RUNNING).read_bytes())
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or data.get('to') != version or not data.get('marker'):
        return None
    try:
        Path(data['marker']).write_bytes(version.encode())
    except OSError:
        return None
    return data


@dataclass(frozen=True)
class Result:
    code: str
    old_version: str
    new_version: str
    kept: str
    install: str
    log: tuple[str, ...]

    @property
    def ok(self) -> bool:
        return self.code == 'ok'

    @property
    def message(self) -> str:
        template = texts.RESULTS.get(self.code)
        if template is None:
            return texts.RESULT_UNKNOWN.format(code=self.code)
        return template.format(old=self.old_version, new=self.new_version, kept=self.kept, folder=self.install)


def take_result() -> Result | None:
    """What the last finishing step reported (the file is deleted once read), or None."""
    path = state_folder() / RESULT
    try:
        text = path.read_bytes().decode('utf-8-sig', 'replace')
    except OSError:
        return None
    try:
        path.unlink()
    except OSError:
        pass
    lines = text.splitlines()
    if not lines:
        return None
    lines += [''] * (5 - len(lines))
    return Result(lines[0].strip(), lines[1].strip(), lines[2].strip(), lines[3].strip(), lines[4].strip(),
                  tuple(line for line in lines[5:] if line.strip()))
