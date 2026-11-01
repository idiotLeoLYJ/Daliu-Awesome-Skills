#!/usr/bin/env python3
"""Entry point for the self-contained WorkBuddy Credits skill."""
from __future__ import annotations

import argparse
from contextlib import AbstractContextManager
from datetime import datetime, timezone
import html
import json
import os
from pathlib import Path
import platform
import shutil
import sys
import tempfile
import time

import credentials
from credits_core import ApiError, CreditsClient, http_transport, safe_data
import notifications
import scheduler

VERSION = '0.1.0'
PACKAGE = Path(__file__).resolve().parent.parent


class AlreadyRunning(Exception):
    pass


class StrictParser(argparse.ArgumentParser):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **dict(kwargs, allow_abbrev=False))


class RunLock(AbstractContextManager):
    """OS advisory lock; automatically released on process exit, including a crash."""
    def __init__(self, state):
        self.path = Path(state) / 'run.lock'
        self.stream = None

    def __enter__(self):
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if self.path.is_symlink():
            raise OSError('lock cannot be a symlink')
        self.stream = open(self.path, 'a+b')
        os.chmod(self.path, 0o600)
        self.stream.seek(0, 2)
        if not self.stream.tell():
            self.stream.write(b'0')
            self.stream.flush()
        self.stream.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(self.stream.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.stream.close()
            self.stream = None
            raise AlreadyRunning() from None
        return self

    def __exit__(self, *args):
        if self.stream:
            self.stream.close()


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if path.is_symlink():
        raise OSError('target is a symlink')
    fd, temporary = tempfile.mkstemp(prefix='.credits-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            os.chmod(temporary, 0o600)
            json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write('\n')
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def save_run(state, result):
    atomic_json(state / 'last-run.json', safe_data(result))
    log = state / 'runs.jsonl'
    if log.is_symlink():
        raise OSError('log is a symlink')
    if log.exists() and log.stat().st_size > 1024 * 1024:
        log.replace(state / 'runs.previous.jsonl')
    fd = os.open(log, os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as stream:
        stream.write(json.dumps(safe_data(result), ensure_ascii=False, allow_nan=False) + '\n')


def make_client(state):
    cred = credentials.load_credentials(state)
    info = credentials.describe(cred)
    expiration = info['expires_at']
    if cred.allow_refresh and cred.refresh_token and (
            not cred.access_token or expiration is not None and expiration < time.time() + 300):
        cred = credentials.refresh_credentials(cred, state, transport=http_transport)
    if not cred.access_token and not cred.cookie:
        raise credentials.CredentialError('没有可用访问令牌；如需续期，请显式授权本地 refresh token。')
    return CreditsClient(cred)


def failure(exc):
    if isinstance(exc, (credentials.CredentialError, ApiError)):
        message = str(exc)
    elif isinstance(exc, OSError):
        message = '本地文件或运行时访问失败，请运行 doctor 并检查文件权限。'
    else:
        message = '参数或数据格式不符合要求，请检查本地配置；未输出原始敏感内容。'
    return {'status': 'error', 'message': message, 'errors': [message]}


def run_once(args, *, checkin=True, travel=True):
    state = Path(args.state_dir).expanduser().resolve()
    background = getattr(args, 'background', False)
    if background:
        os.environ['WORKBUDDY_ATREST_CDP'] = '0'
    try:
        with RunLock(state):
            started = datetime.now(timezone.utc).isoformat()
            try:
                result = make_client(state).run(include_checkin=checkin, include_travel=travel,
                                                location=getattr(args, 'location', None))
            except (credentials.CredentialError, ApiError, OSError, ValueError, TypeError) as exc:
                result = failure(exc)
            result.update(started_at=started, timestamp=datetime.now(timezone.utc).isoformat(),
                          background=background, version=VERSION)
            save_run(state, result)
            try:
                result['notification'] = notifications.notify(result, state, background=background)
            except (OSError, ValueError, TypeError):
                result['notification'] = {'status': 'error', 'reason': 'notification_failed'}
            atomic_json(state / 'last-run.json', safe_data(result))
            return result
    except AlreadyRunning:
        return {'status': 'skipped', 'message': '已有领取任务运行，本次跳过。'}


def doctor(state):
    """Offline presence checks only; does not read, decrypt or exchange credentials."""
    names = ('credits.py', 'credits_core.py', 'credentials.py', 'scheduler.py', 'notifications.py', 'decrypt-envelope.js')
    missing = [name for name in names if not (PACKAGE / 'scripts' / name).is_file()]
    return {'status': 'error' if missing or sys.version_info < (3, 10) else 'ok',
            'version': VERSION, 'platform': platform.system(),
            'python': sys.executable, 'python_version': platform.python_version(),
            'node_available': bool(shutil.which('node')),
            'auth_file_exists': (state / 'auth.json').is_file(),
            'state_dir': str(state), 'missing_runtime_files': missing,
            'message': '仅检查运行环境；未读取授权内容、联网或领取积分。',
            'supported_scheduler': platform.system() in ('Darwin', 'Windows'),
            'credential_help': '首次使用运行 status；若本机加密密钥不可用，按 references/usage.md 导入自己的本地授权文件。'}


def html_report(result):
    summary = result.get('summary') or {}
    fields = [('可用余额', 'balance'), ('签到累计领取', 'checkin_total'),
              ('签到连续天数', 'streak_days'), ('今日已签到', 'today_checked_in')]
    rows = ''.join('<tr><th>%s</th><td>%s</td></tr>' % (
        label, html.escape(str(summary.get(key))) if summary.get(key) is not None else '未知') for label, key in fields)
    detail = html.escape(json.dumps(safe_data(result), ensure_ascii=False, indent=2))
    return ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width">'
            '<title>WorkBuddy 积分报告</title><style>body{font:16px/1.7 system-ui;max-width:900px;margin:32px auto;padding:0 20px;}'
            'table{width:100%;border-collapse:collapse}th,td{text-align:left;border-bottom:1px solid #ddd;padding:10px}'
            'pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f6f7f9;padding:16px}</style>'
            '<h1>WorkBuddy 积分报告</h1><p>查询结果：' + html.escape(result.get('status', 'unknown')) +
            '</p><table>' + rows + '</table><p>可用余额与签到累计领取是不同口径；未知字段没有用其他数字补算。</p>'
            '<details><summary>活动、成长计划与旅行明细</summary><pre>' + detail + '</pre></details></html>')


def _load_input(path):
    if path == '-':
        text = sys.stdin.read(1024 * 1024 + 1)
    else:
        p = Path(path).expanduser()
        if p.stat().st_size > 1024 * 1024:
            raise ValueError('oversized input')
        text = p.read_text(encoding='utf-8')
    if len(text) > 1024 * 1024:
        raise ValueError('oversized input')
    return json.loads(text)


def dispatch(args):
    state = Path(args.state_dir).expanduser().resolve()
    command = args.command
    if command == 'doctor':
        return doctor(state)
    if command in ('status', 'query'):
        with RunLock(state):
            result = make_client(state).status()
        if args.html:
            path = Path(args.html).expanduser().resolve()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(html_report(result), encoding='utf-8')
            result['report_path'] = str(path)
        return result
    if command == 'run':
        return run_once(args, travel=not args.no_travel)
    if command == 'checkin':
        return run_once(args, travel=False)
    if command == 'travel':
        if args.auto:
            return run_once(args, checkin=False)
        with RunLock(state):
            return {'status': 'ok', 'read_only': True,
                    'travel': {'action': 'query', 'state': safe_data(make_client(state).read_travel())}}
    if command == 'auth':
        if args.action == 'import':
            with RunLock(state):
                return credentials.import_credentials(state, _load_input(args.file))
        if args.action == 'clear':
            with RunLock(state):
                return credentials.forget_credentials(state)
        with RunLock(state):
            cred = credentials.load_credentials(state)
            if args.action == 'refresh':
                cred = credentials.refresh_credentials(cred, state, transport=http_transport)
            return {'status': 'ok', **credentials.describe(cred)}
    if command == 'service':
        if args.action in ('status', 'uninstall'):
            return getattr(scheduler, args.action)(state)
        action = scheduler.install if args.action in ('install', 'repair') else scheduler.prepare
        return action(PACKAGE, state, str(Path(sys.executable).resolve()), args.interval)
    if command == 'setup':
        prepared = scheduler.prepare(PACKAGE, state, str(Path(sys.executable).resolve()), args.interval)
        if args.prepare_only or prepared['status'] != 'ok':
            return prepared
        result = run_once(args)
        if result['status'] != 'ok':
            result['service'] = prepared
            result['message'] = '配置已准备；本次领取未全部验证通过，尚未激活后台。'
            return result
        installed = scheduler.install(PACKAGE, state, str(Path(sys.executable).resolve()), args.interval)
        result['service'] = installed
        result['status'] = installed['status']
        result['message'] = installed['message']
        return result
    if command == 'notify-config':
        target = state / 'notifications.json'
        if args.init:
            if target.exists():
                return {'status': 'ok', 'message': '已有通知配置，未覆盖。', 'path': str(target)}
            payload = {'enabled': False, 'success_notify': False, 'channels': {'system': {'enabled': True}}}
        else:
            payload = _load_input(args.file)
            if (not isinstance(payload, dict) or type(payload.get('enabled')) is not bool
                    or not isinstance(payload.get('channels'), dict)):
                raise ValueError('invalid notification config')
        atomic_json(target, payload)
        return {'status': 'ok', 'message': '通知配置已保存；未发送测试消息。', 'path': str(target)}
    raise ValueError('unknown command')


def parser():
    p = StrictParser(description='独立 WorkBuddy 积分托管：查询、签到、旅行与后台管理。')
    p.add_argument('--version', action='version', version=VERSION)
    subs = p.add_subparsers(dest='command', required=True)
    def common(sub):
        sub.add_argument('--state-dir', default=str(Path.home() / '.workbuddy/credits-autopilot'), help='本地授权、日志和调度状态目录')
        return sub
    common(subs.add_parser('doctor', help='离线检查环境，不读授权内容'))
    for name in ('status', 'query'):
        sub = common(subs.add_parser(name, help='只读查询积分、活动、成长与旅行'))
        sub.add_argument('--html', help='另存本地 HTML 看板')
    for name in ('run', 'checkin', 'travel', 'setup'):
        sub = common(subs.add_parser(name, help={'run':'签到并自动领取/派遣旅行','checkin':'只执行签到','travel':'默认仅查询旅行；--auto 领取并派遣','setup':'验证一次领取并安装后台'}[name]))
        sub.add_argument('--background', action='store_true')
        if name in ('run', 'setup', 'travel'):
            sub.add_argument('--location', type=int, help='指定服务端目的地 ID，默认使用首个可用目的地')
        if name == 'run':
            sub.add_argument('--no-travel', action='store_true')
        if name == 'travel':
            sub.add_argument('--auto', action='store_true')
        if name == 'setup':
            sub.add_argument('--interval', type=int, choices=scheduler.INTERVALS, default=30)
            sub.add_argument('--prepare-only', action='store_true', help='只生成配置，不联网、不注册服务')
    auth = subs.add_parser('auth', help='导入、查看、刷新、清除本包授权').add_subparsers(dest='action', required=True)
    for name in ('import', 'info', 'refresh', 'clear'):
        sub = common(auth.add_parser(name))
        if name == 'import':
            sub.add_argument('--file', required=True, help='本地授权 JSON 路径；- 从 stdin 读取')
    service = subs.add_parser('service', help='后台准备、安装、检查、修复、卸载').add_subparsers(dest='action', required=True)
    for name in ('prepare', 'install', 'repair', 'status', 'uninstall'):
        sub = common(service.add_parser(name))
        if name in ('prepare', 'install', 'repair'):
            sub.add_argument('--interval', type=int, choices=scheduler.INTERVALS, default=30)
    sub = common(subs.add_parser('notify-config', help='本地通知配置；不会发送消息'))
    group = sub.add_mutually_exclusive_group(required=True)
    group.add_argument('--init', action='store_true', help='生成关闭状态的最小示例，不覆盖已有配置')
    group.add_argument('--file', help='导入本地通知 JSON；不要把密钥发到对话里')
    return p


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    args = parser().parse_args(argv)
    try:
        result = dispatch(args)
    except AlreadyRunning:
        result = {'status': 'skipped', 'message': '已有任务运行，本次跳过。'}
    except (credentials.CredentialError, ApiError, OSError, ValueError, TypeError) as exc:
        result = failure(exc)
    print(json.dumps(safe_data(result), ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if result['status'] in ('ok', 'skipped') else 2 if result['status'] == 'partial' else 1


if __name__ == '__main__':
    raise SystemExit(main())
