"""Per-user OS scheduling; configuration is separate from activation.

No subprocess output is returned: system errors may contain credentials or
untrusted text. Tests inject the subprocess boundary and a temporary home.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import ntpath
import os
from pathlib import Path
import platform
import plistlib
import shlex
import shutil
import subprocess
import xml.etree.ElementTree as ET


LABEL = 'cn.daliu.workbuddy-credits'
INTERVALS = (5, 10, 15, 20, 30, 60)
WINDOWS_NOTE = 'Windows 任务仅在当前用户登录时执行；电脑睡眠期间不保证执行。'


def _system(system):
    value = system or platform.system()
    if value not in ('Darwin', 'Windows'):
        raise ValueError('仅支持 macOS 与 Windows 用户调度。')
    return value


def _paths(state_dir, system, home=None):
    state = Path(state_dir).expanduser().resolve()
    base = state / 'scheduler'
    home_dir = Path(home).expanduser().resolve() if home is not None else Path.home()
    return {
        'state_dir': str(state), 'platform': system, 'service_label': LABEL,
        'manifest_path': str(base / 'manifest.json'),
        'service_path': str(base / (LABEL + '.plist' if system == 'Darwin' else 'task.xml')),
        'installed_service_path': str(home_dir / 'Library' / 'LaunchAgents' / (LABEL + '.plist'))
            if system == 'Darwin' else LABEL,
        'activation_script': str(base / ('install.command' if system == 'Darwin' else 'install.cmd')),
        'requires_logged_in_user': True,
    }


def _error(message, **details):
    return dict(details, status='error', message=message)


def _write(path, data, mode=0o600):
    path = Path(path)
    if path.is_symlink():
        raise ValueError('目标文件不能是符号链接。')
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    if temporary.is_symlink():
        raise ValueError('临时文件不能是符号链接。')
    try:
        with open(temporary, 'wb') as stream:
            os.chmod(temporary, mode)
            stream.write(data)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _runtime_paths(state):
    """Pin local dependency paths, never key material or token values."""
    destination = state / 'runtime.json'
    if destination.is_symlink():
        raise ValueError('运行配置不能是符号链接。')
    previous = {}
    if destination.is_file():
        try:
            previous = json.loads(destination.read_text(encoding='utf-8'))
        except (ValueError, UnicodeError):
            previous = {}
    if not isinstance(previous, dict):
        previous = {}

    def valid_path(value, executable=False):
        if not isinstance(value, str) or not value or not Path(value).is_absolute():
            return None
        path = Path(value)
        if not executable and path.is_symlink():
            return None
        if not path.is_file() or (executable and not os.access(path, os.X_OK)):
            return None
        return str(path.resolve())

    settings = {}
    for field, executable in (('node_path', True), ('atrest_key_file', False)):
        saved = valid_path(previous.get(field), executable)
        if saved:
            settings[field] = saved
    if 'node_path' not in settings:
        node = shutil.which('node')
        if node:
            resolved = valid_path(str(Path(node).resolve()), True)
            if resolved:
                settings['node_path'] = resolved
    key_file = os.environ.get('WORKBUDDY_ATREST_KEY_FILE')
    if key_file is not None:
        normalized = os.path.abspath(os.path.expanduser(key_file)) if key_file else ''
        resolved = valid_path(normalized)
        if not resolved:
            raise ValueError('显式密钥文件路径不可用。')
        settings['atrest_key_file'] = resolved
    _write(destination, json.dumps(settings, ensure_ascii=False, indent=2).encode('utf-8'))


def _xml(command, state, interval):
    ns = 'http://schemas.microsoft.com/windows/2004/02/mit/task'
    ET.register_namespace('', ns)
    def child(parent, name, value=None, **attributes):
        node = ET.SubElement(parent, '{' + ns + '}' + name, attributes)
        if value is not None:
            node.text = str(value)
        return node
    root = ET.Element('{' + ns + '}Task', {'version': '1.2'})
    info = child(root, 'RegistrationInfo')
    child(info, 'Description', 'WorkBuddy 本地积分后台；仅当前登录用户，不提权。')
    triggers = child(root, 'Triggers')
    trigger = child(triggers, 'TimeTrigger')
    repetition = child(trigger, 'Repetition')
    child(repetition, 'Interval', f'PT{interval}M')
    child(repetition, 'StopAtDurationEnd', 'false')
    start = (datetime.now().replace(second=0, microsecond=0) + timedelta(minutes=1)).isoformat()
    child(trigger, 'StartBoundary', start)
    child(trigger, 'Enabled', 'true')
    logon = child(triggers, 'LogonTrigger')
    child(logon, 'Enabled', 'true')
    principals = child(root, 'Principals')
    principal = child(principals, 'Principal', id='CurrentUser')
    child(principal, 'LogonType', 'InteractiveToken')
    child(principal, 'RunLevel', 'LeastPrivilege')
    settings = child(root, 'Settings')
    child(settings, 'MultipleInstancesPolicy', 'IgnoreNew')
    child(settings, 'DisallowStartIfOnBatteries', 'false')
    child(settings, 'StopIfGoingOnBatteries', 'false')
    child(settings, 'StartWhenAvailable', 'true')
    child(settings, 'RunOnlyIfNetworkAvailable', 'true')
    child(settings, 'Enabled', 'true')
    child(settings, 'WakeToRun', 'false')
    child(settings, 'ExecutionTimeLimit', 'PT15M')
    actions = child(root, 'Actions', Context='CurrentUser')
    action = child(actions, 'Exec')
    child(action, 'Command', command[0])
    child(action, 'Arguments', subprocess.list2cmdline(command[1:]))
    child(action, 'WorkingDirectory', state)
    return ET.tostring(root, encoding='utf-16', xml_declaration=True)


def _activation_script(paths):
    if paths['platform'] == 'Windows':
        # %~dp0 is evaluated by cmd itself, so user-controlled paths never
        # become interpolated batch source. Delayed expansion stays disabled.
        return ('@echo off\r\nsetlocal DisableDelayedExpansion\r\n'
                'schtasks /Create /TN "' + LABEL + '" /XML "%~dp0task.xml" /F >nul 2>&1\r\n'
                'if errorlevel 1 (echo Activation failed. Open this file in your normal Windows session.) '
                'else (echo Task registered. The current user must remain logged in.)\r\npause\r\n').encode('utf-8')
    source = shlex.quote(paths['service_path'])
    dest = shlex.quote(paths['installed_service_path'])
    parent = shlex.quote(str(Path(paths['installed_service_path']).parent))
    text = ('#!/bin/sh\nset -eu\n'
            f'mkdir -p {parent}\ncp {source} {dest}\nchmod 600 {dest}\n'
            f'/bin/launchctl bootout "gui/$(id -u)/{LABEL}" >/dev/null 2>&1 || true\n'
            f'if /bin/launchctl bootstrap "gui/$(id -u)" {dest} >/dev/null 2>&1; then\n'
            '  echo "WorkBuddy 调度已注册。"\nelse\n'
            '  echo "调度未激活。请在正常系统会话中检查系统授权后重试。"\n  exit 1\nfi\n')
    return text.encode('utf-8')


def prepare(package_dir: Path, state_dir: Path, python_executable: str,
            interval_minutes: int = 30, system: str | None = None,
            home: Path | None = None) -> dict:
    """Copy Python source into stable state storage and write reviewed configs.

    Does not write ~/Library/LaunchAgents or register a task. Only *.py regular
    source files and the bundled decrypt-envelope.js helper are copied,
    excluding credentials, tests, caches and symlinks.
    """
    paths = {}
    try:
        system = _system(system)
        paths = _paths(state_dir, system, home)
        if interval_minutes not in INTERVALS or isinstance(interval_minutes, bool):
            return _error('调度间隔仅支持 5、10、15、20、30、60 分钟。', **paths)
        if not (Path(python_executable).is_absolute() or
                (system == 'Windows' and ntpath.isabs(python_executable))):
            return _error('Python 解释器必须使用绝对路径。', **paths)
        if any(c in python_executable for c in '\x00\r\n'):
            return _error('Python 路径包含无效字符。', **paths)
        source = Path(package_dir).expanduser().resolve() / 'scripts'
        if not (source / 'credits.py').is_file() or (source / 'credits.py').is_symlink():
            return _error('技能包缺少 scripts/credits.py。', **paths)
        state = Path(paths['state_dir'])
        _runtime_paths(state)
        runtime = state / 'runtime' / 'scripts'
        if runtime.is_symlink():
            return _error('运行目录不能是符号链接。', **paths)
        runtime.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Sibling modules are the package runtime. Never copy the containing
        # state tree recursively; this also permits updating an installed copy.
        for file in [*source.glob('*.py'), source / 'decrypt-envelope.js']:
            if file.is_file() and not file.is_symlink():
                _write(runtime / file.name, file.read_bytes())
        logs = state / 'logs'
        logs.mkdir(mode=0o700, parents=True, exist_ok=True)
        command = [python_executable, str(runtime / 'credits.py'), 'run',
                   '--state-dir', str(state), '--background']
        paths.update(command=command, interval_minutes=interval_minutes,
                     stdout_log=str(logs / 'scheduler.stdout.log'),
                     stderr_log=str(logs / 'scheduler.stderr.log'))
        if system == 'Darwin':
            minutes = [0] if interval_minutes == 60 else list(range(0, 60, interval_minutes))
            config = {'Label': LABEL, 'ProgramArguments': command, 'RunAtLoad': True,
                      'StartCalendarInterval': [{'Minute': minute} for minute in minutes],
                      'EnvironmentVariables': {'PYTHONUTF8': '1', 'WORKBUDDY_ATREST_CDP': '0'},
                      'WorkingDirectory': str(state), 'StandardOutPath': paths['stdout_log'],
                      'StandardErrorPath': paths['stderr_log']}
            content = plistlib.dumps(config)
        else:
            content = _xml(command, str(state), interval_minutes)
        _write(paths['service_path'], content)
        _write(paths['activation_script'], _activation_script(paths), 0o700)
        _write(paths['manifest_path'], json.dumps(paths, ensure_ascii=False, indent=2).encode('utf-8'))
        message = '调度配置已准备，尚未激活；可在系统授权后运行安装脚本。'
        if system == 'Windows':
            message += WINDOWS_NOTE
        return dict(paths, status='ok', message=message, registered=False)
    except (OSError, ValueError, TypeError):
        return _error('无法准备调度配置，请检查路径、文件权限和受支持的系统。', **paths)


def _run(argv, runner):
    try:
        completed = (runner or subprocess.run)(argv, capture_output=True, text=True,
                                               check=False, timeout=30)
        return completed.returncode, (completed.stdout or '') + '\n' + (completed.stderr or '')
    except (OSError, subprocess.SubprocessError):
        return -1, ''


def _absent(code, output, system):
    # Only recognized absence is idempotent success. A permission error must
    # never be relabeled as "not installed". Raw output is not exposed.
    text = output.lower()
    if system == 'Darwin':
        return code in (3, 113) or any(s in text for s in (
            'could not find service', 'no such process', 'service not found'))
    return any(s in text for s in ('cannot find the file specified',
        'specified task name does not exist', '找不到指定的文件', '指定的任务不存在'))


def _target():
    return f'gui/{os.getuid()}/{LABEL}'


def install(package_dir: Path, state_dir: Path, python_executable: str,
            interval_minutes: int = 30, system: str | None = None,
            home: Path | None = None, runner=None) -> dict:
    prepared = prepare(package_dir, state_dir, python_executable, interval_minutes, system, home)
    if prepared['status'] != 'ok':
        return prepared
    system = prepared['platform']
    try:
        if system == 'Darwin':
            installed = Path(prepared['installed_service_path'])
            _write(installed, Path(prepared['service_path']).read_bytes())
            code, output = _run(['/bin/launchctl', 'bootout', _target()], runner)
            if code != 0 and not _absent(code, output, system):
                return dict(prepared, status='partial', message='准备成功但未激活；系统拒绝停用旧服务。请在正常系统会话中双击安装脚本。')
            code, _ = _run(['/bin/launchctl', 'bootstrap', f'gui/{os.getuid()}', str(installed)], runner)
        else:
            code, _ = _run(['schtasks', '/Create', '/TN', LABEL, '/XML', prepared['service_path'], '/F'], runner)
        if code != 0:
            return dict(prepared, status='partial', message='准备成功但未激活；请检查系统授权，并在正常系统会话中双击安装脚本。')
        message = '调度已注册；实际业务结果请运行 status 查看。'
        if system == 'Windows':
            message += WINDOWS_NOTE
        return dict(prepared, status='ok', message=message, registered=True)
    except (OSError, ValueError):
        return dict(prepared, status='partial', message='准备成功但未激活；请在正常系统会话中检查权限后双击安装脚本。')


def _last_run(state):
    for name in ('last-run.json', 'last_run.json'):
        path = state / name
        if not path.is_file():
            continue
        try:
            data = json.loads(path.read_text(encoding='utf-8'))
            if not isinstance(data, dict):
                return {'status': 'unknown'}
            # Summary allowlist: never return arbitrary business messages or
            # nested payloads; they may contain authentication data.
            status = data.get('status')
            result = {'status': status if status in ('ok', 'partial', 'error', 'skipped') else 'unknown',
                      'background': data.get('background') if type(data.get('background')) is bool else None}
            for key in ('timestamp', 'finished_at', 'started_at'):
                value = data.get(key)
                if isinstance(value, str):
                    try:
                        datetime.fromisoformat(value.replace('Z', '+00:00'))
                    except ValueError:
                        continue
                    result[key] = value
            return result
        except (OSError, ValueError, UnicodeError):
            return {'status': 'unknown'}
    return None


def _interval_minutes(manifest_path):
    try:
        config = json.loads(Path(manifest_path).read_text(encoding='utf-8'))
        value = config.get('interval_minutes') if isinstance(config, dict) else None
        if type(value) is int and value in INTERVALS:
            return value
    except (OSError, ValueError, UnicodeError):
        pass
    return 30


def _freshness(last_run, interval_minutes):
    if last_run is None:
        return
    last_run.update(stale=True, age_seconds=None)
    value = last_run.get('timestamp') or last_run.get('finished_at')
    if not isinstance(value, str):
        return
    try:
        instant = datetime.fromisoformat(value.replace('Z', '+00:00'))
        if instant.tzinfo is None or instant.utcoffset() is None:
            return
        age = (datetime.now(timezone.utc) - instant).total_seconds()
        last_run['age_seconds'] = int(age)
        # Allow up to five minutes of clock skew; a clearly future record is
        # not proof of a healthy current background execution.
        last_run['stale'] = age > interval_minutes * 120 + 300 or age < -300
    except (ValueError, OverflowError):
        return


def status(state_dir: Path, system: str | None = None,
           home: Path | None = None, runner=None) -> dict:
    paths = {}
    try:
        system = _system(system)
        paths = _paths(state_dir, system, home)
        argv = ['/bin/launchctl', 'print', _target()] if system == 'Darwin' else [
            'schtasks', '/Query', '/TN', LABEL, '/XML']
        code, output = _run(argv, runner)
        registered = True if code == 0 else False if _absent(code, output, system) else None
        last_run = _last_run(Path(paths['state_dir']))
        interval_minutes = _interval_minutes(paths['manifest_path'])
        _freshness(last_run, interval_minutes)
        verified = bool(registered and last_run and last_run.get('background') is True
                        and last_run.get('stale') is False and last_run['status'] == 'ok')
        result_status = 'ok' if verified else 'partial'
        registration = '系统调度已注册' if registered else '系统调度未注册' if registered is False else '无法确认系统调度状态'
        if last_run is None:
            execution = '尚无本地运行记录；需观察后台实际记录'
        elif last_run.get('background') is True:
            execution = '最近后台业务状态：' + last_run['status']
            if last_run['stale']:
                execution += '；记录已过期或时间无法确认，需观察后台实际记录'
        elif last_run.get('background') is False:
            execution = '最近手动业务状态：' + last_run['status'] + '；需观察后台实际记录'
        else:
            execution = '最近业务状态：' + last_run['status'] + '；来源未确认，需观察后台实际记录'
        message = registration + '；' + execution + '。'
        if system == 'Windows':
            message += WINDOWS_NOTE
        return dict(paths, status=result_status, message=message, registered=registered,
                    last_run=last_run, query_exit_code=code, interval_minutes=interval_minutes)
    except (OSError, ValueError):
        return _error('无法查询调度状态，请检查系统及状态目录。', **paths)


def uninstall(state_dir: Path, system: str | None = None,
              home: Path | None = None, runner=None) -> dict:
    paths = {}
    try:
        system = _system(system)
        paths = _paths(state_dir, system, home)
        argv = ['/bin/launchctl', 'bootout', _target()] if system == 'Darwin' else [
            'schtasks', '/Delete', '/TN', LABEL, '/F']
        code, output = _run(argv, runner)
        if code != 0 and not _absent(code, output, system):
            return dict(paths, status='partial', registered=None,
                        message='无法停用系统调度；请在正常系统会话中检查权限后重试，配置已保留。')
        if system == 'Darwin':
            Path(paths['installed_service_path']).unlink(missing_ok=True)
        Path(paths['service_path']).unlink(missing_ok=True)
        Path(paths['activation_script']).unlink(missing_ok=True)
        Path(paths['manifest_path']).unlink(missing_ok=True)
        return dict(paths, status='ok', registered=False,
                    message='系统调度已卸载或原本不存在；本地运行记录和授权文件已保留。')
    except (OSError, ValueError):
        return dict(paths, status='partial', message='调度卸载未完成，请检查系统权限和配置文件。')
