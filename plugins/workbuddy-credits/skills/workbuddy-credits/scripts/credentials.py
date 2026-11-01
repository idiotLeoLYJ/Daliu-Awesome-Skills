"""Local, opt-in authentication. Never launches an app or discovers process secrets."""
from __future__ import annotations

import base64
from dataclasses import dataclass, field
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

ALLOWED_DOMAINS = frozenset({'www.workbuddy.cn', 'workbuddy.cn', 'www.codebuddy.cn', 'codebuddy.cn'})
REFRESH_URL = 'https://copilot.tencent.com/v2/plugin/auth/token/refresh'


class CredentialError(Exception):
    """An actionable authentication failure whose message contains no secret data."""


def _header_value(value, label):
    if not isinstance(value, str) or any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        raise CredentialError('%s 格式无效，禁止控制字符或非文本值。' % label)
    if len(value) > 65536:
        raise CredentialError('%s 超出允许长度。' % label)
    return value


def _domain(value):
    if not isinstance(value, str) or value not in ALLOWED_DOMAINS:
        raise CredentialError('认证域名不在 WorkBuddy 官方域名白名单中。')
    return value


@dataclass
class Credentials:
    access_token: str = field(default='', repr=False)
    refresh_token: str = field(default='', repr=False)
    cookie: str = field(default='', repr=False)
    domain: str = 'www.workbuddy.cn'
    user_agent: str = 'WorkBuddyCredits/0.1'
    source: str = ''
    allow_refresh: bool = False

    def headers(self) -> dict:
        _domain(self.domain)
        headers = {'User-Agent': _header_value(self.user_agent, 'User-Agent')}
        if self.access_token:
            headers['Authorization'] = 'Bearer ' + _header_value(self.access_token, '访问令牌')
        elif self.cookie:
            headers['Cookie'] = _header_value(self.cookie, 'Cookie')
        return headers


def _read_json(path: Path):
    try:
        if path.is_symlink() or path.stat().st_size > 1024 * 1024:
            raise CredentialError('认证文件不可为符号链接或超大文件。')
        obj = json.loads(path.read_text(encoding='utf-8'))
    except CredentialError:
        raise
    except (OSError, UnicodeError, ValueError):
        raise CredentialError('无法读取认证文件；请重新导入本地授权 JSON。') from None
    if not isinstance(obj, dict):
        raise CredentialError('认证文件必须是单账号 JSON 对象。')
    return obj


def _b64(value):
    try:
        if not isinstance(value, str):
            raise ValueError()
        data = base64.b64decode(value, validate=True)
        if base64.b64encode(data).decode('ascii') != value:
            raise ValueError()
        return data
    except (ValueError, TypeError):
        raise CredentialError('加密认证数据不是规范 Base64。') from None


def _runtime_path(state: Path, field: str, *, executable=False):
    """Read only explicitly persisted paths; no executable/key discovery."""
    config = state / 'runtime.json'
    if not config.exists():
        return None
    value = _read_json(config).get(field)
    if value is None:
        return None
    if not isinstance(value, str) or not value or any(ord(ch) < 32 for ch in value):
        raise CredentialError('后台运行配置中的路径必须是有效绝对路径。')
    path = Path(value)
    if not path.is_absolute():
        raise CredentialError('后台运行配置必须使用绝对路径，请重新准备定时任务配置。')
    try:
        if (not executable and path.is_symlink()) or not path.is_file():
            raise OSError()
        if executable and not os.access(path, os.X_OK):
            raise OSError()
        return path.resolve(strict=True)
    except (OSError, ValueError):
        raise CredentialError('后台运行配置中的文件不可用，请重新准备定时任务配置。') from None


def _saved_key(home: Path, state: Path, environ: dict):
    if environ.get('WORKBUDDY_ATREST_KEY'):
        return environ['WORKBUDDY_ATREST_KEY']
    explicit = environ.get('WORKBUDDY_ATREST_KEY_FILE')
    if explicit:
        candidates = [Path(explicit).expanduser()]
    else:
        saved = _runtime_path(state, 'atrest_key_file')
        candidates = ([saved] if saved else []) + [state / 'atrest.key', home / '.workbuddy/scripts/atrest.key']
    for path in candidates:
        if not path.exists():
            continue
        try:
            if path.is_symlink() or path.stat().st_size > 16384:
                raise ValueError()
            value = path.read_text(encoding='utf-8').strip()
            if value.startswith('{'):
                data = json.loads(value)
                if not isinstance(data, dict):
                    raise ValueError()
                value = data.get('atRestSecretKey') or data.get('at_rest_secret_key') or data.get('key')
            if not isinstance(value, str):
                raise ValueError()
            return value
        except (OSError, ValueError, UnicodeError):
            raise CredentialError('已保存密钥格式不可识别，请提供规范 Base64 密钥或重新导入明文授权。') from None
    raise CredentialError('登录态已加密，未找到已授权密钥。请设置 WORKBUDDY_ATREST_KEY_FILE 指向你保存的密钥，或导入本地明文授权；本工具不会启动客户端或读取进程内存。')


def _decrypt(value: dict, home: Path, state: Path, environ: dict):
    if value.get('$wbEncrypted') != 1 or set(value) - {'$wbEncrypted', 'envelope'}:
        raise CredentialError('无法识别加密登录态格式，请重新导入本地授权。')
    try:
        envelope = json.loads(_b64(value.get('envelope')).decode('utf-8'))
        if not isinstance(envelope, dict) or type(envelope.get('suite')) is not int or envelope['suite'] != 1:
            raise ValueError()
        key_id = envelope.get('keyId')
        if not isinstance(key_id, str) or not re.fullmatch('[0-9a-f]{16}', key_id):
            raise ValueError()
        nonce, tag, ciphertext = (_b64(envelope.get(k)) for k in ('nonce', 'authTag', 'ciphertext'))
        if len(nonce) != 12 or len(tag) != 16:
            raise ValueError()
    except (ValueError, UnicodeError, KeyError):
        raise CredentialError('加密登录态信封格式无效或版本不支持。') from None
    secret = _saved_key(home, state, environ)
    if len(_b64(secret)) != 32:
        raise CredentialError('已保存密钥必须是 32 字节规范 Base64。')
    key = hashlib.sha256(secret.encode('utf-8')).digest()
    expected_id = hashlib.sha256(key).hexdigest()[:16]
    if not hmac.compare_digest(expected_id, key_id):
        raise CredentialError('已保存密钥与登录态 keyId 不匹配，请重新授权。')
    def framed(text):
        encoded = text.encode('utf-8')
        return len(encoded).to_bytes(4, 'big') + encoded
    aad = b'WB-AAD\0\x01' + framed('WBEV1') + framed('sym-v1') + (1).to_bytes(4, 'big') + framed(key_id) + bytes([2, 0, 0])
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError:
        AESGCM = None
    if AESGCM is not None:
        try:
            return AESGCM(key).decrypt(nonce, ciphertext + tag, aad).decode('utf-8')
        except Exception:
            raise CredentialError('登录态完整性校验失败，请检查密钥或重新导入授权。') from None
    # An explicit current PATH wins; a persisted executable supports launchd
    # and Task Scheduler when their PATH omits the user's Node installation.
    node = shutil.which('node', path=environ.get('PATH'))
    if not node:
        saved_node = _runtime_path(state, 'node_path', executable=True)
        node = str(saved_node) if saved_node else None
    if not node:
        raise CredentialError('缺少 AES-GCM 运行时。请使用已有 Node.js 或已安装 cryptography 的 Python；不会自动安装依赖。')
    request = {name: base64.b64encode(raw).decode('ascii') for name, raw in
               [('key', key), ('nonce', nonce), ('ciphertext', ciphertext), ('tag', tag), ('aad', aad)]}
    try:
        result = subprocess.run([node, str(Path(__file__).with_name('decrypt-envelope.js'))],
                                input=json.dumps(request), capture_output=True, text=True,
                                timeout=15, check=False)
        if result.returncode != 0:
            raise ValueError()
        output = json.loads(result.stdout)
        if not isinstance(output.get('plaintext'), str):
            raise ValueError()
        return output['plaintext']
    except (OSError, ValueError, subprocess.TimeoutExpired):
        raise CredentialError('登录态解密或完整性校验失败，请检查密钥与运行时。') from None


def _parse(payload: dict, *, source: str, home: Path, state: Path, environ: dict, official=False):
    if not isinstance(payload, dict):
        raise CredentialError('授权必须为单账号 JSON 对象。')
    auth = payload.get('auth', payload)
    if not isinstance(auth, dict):
        raise CredentialError('auth 字段必须为单账号 JSON 对象。')
    values = {}
    for name, alias in [('access_token', 'accessToken'), ('refresh_token', 'refreshToken'), ('cookie', 'cookie')]:
        if official and name == 'refresh_token':
            # Desktop login grants use of its access token, not independent
            # refresh/rotation. Do not decrypt or retain an unused RT.
            values[name] = ''
            continue
        value = auth.get(name, auth.get(alias, ''))
        if isinstance(value, dict):
            value = _decrypt(value, home, state, environ)
        values[name] = _header_value(value, '认证字段')
    if not any(values.values()):
        raise CredentialError('授权文件没有可用的访问令牌、Cookie 或刷新令牌。')
    allow = payload.get('allow_refresh', auth.get('allow_refresh', False))
    if type(allow) is not bool:
        raise CredentialError('allow_refresh 只能使用 JSON 布尔值 true 或 false。')
    return Credentials(**values,
                       domain=_domain(auth.get('domain', payload.get('domain', 'www.workbuddy.cn'))),
                       user_agent=_header_value(auth.get('user_agent', payload.get('user_agent', 'WorkBuddyCredits/0.1')), 'User-Agent'),
                       source=source, allow_refresh=False if official else allow)


def _official_paths(home, environ):
    roots = [home / 'Library/Application Support/CodeBuddyExtension', home / '.config/CodeBuddyExtension']
    for name in ('LOCALAPPDATA', 'APPDATA'):
        if environ.get(name):
            roots.append(Path(environ[name]) / 'CodeBuddyExtension')
    for root in roots:
        for filename in ('workbuddy-desktop-ai.info', 'workbuddy-desktop.info'):
            yield root / 'Data/Public/auth' / filename


def load_credentials(state_dir: Path, *, home: Path | None = None, environ: dict | None = None) -> Credentials:
    state, home = Path(state_dir), Path.home() if home is None else Path(home)
    env = dict(os.environ) if environ is None else environ
    owned = state / 'auth.json'
    if owned.exists():
        return _parse(_read_json(owned), source='imported', home=home, state=state, environ=env)
    last_error = None
    for path in _official_paths(home, env):
        if path.exists():
            try:
                return _parse(_read_json(path), source='desktop:' + path.name, home=home, state=state, environ=env, official=True)
            except CredentialError as error:
                last_error = error
    if last_error:
        raise last_error
    raise CredentialError('未找到本地登录态。请先登录 WorkBuddy，或通过 auth import 导入你自己的本地授权 JSON。')


def _payload(cred):
    return {'access_token': cred.access_token, 'refresh_token': cred.refresh_token,
            'cookie': cred.cookie, 'domain': cred.domain, 'user_agent': cred.user_agent,
            'allow_refresh': cred.allow_refresh}


def _save(state: Path, cred: Credentials):
    temporary = None
    try:
        state.mkdir(parents=True, exist_ok=True, mode=0o700)
        if state.is_symlink() or (state / 'auth.json').is_symlink():
            raise OSError()
        fd, temporary = tempfile.mkstemp(prefix='.auth-', dir=state)
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            os.chmod(temporary, 0o600)
            json.dump(_payload(cred), stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, state / 'auth.json')
    except OSError:
        raise CredentialError('无法原子保存本包授权文件；本次授权或轮换未确认为成功，请检查状态目录权限后重新授权。') from None
    finally:
        if temporary:
            try:
                Path(temporary).unlink(missing_ok=True)
            except OSError:
                pass


def import_credentials(state_dir: Path, payload: dict) -> dict:
    state = Path(state_dir)
    # Import accepts plaintext credentials only. Encrypted client state is loaded
    # separately using an explicitly supplied key; import never discovers keys.
    auth = payload.get('auth', payload) if isinstance(payload, dict) else None
    if not isinstance(auth, dict) or any(isinstance(auth.get(k), dict) for k in ('accessToken', 'access_token', 'refreshToken', 'refresh_token', 'cookie')):
        raise CredentialError('请导入单账号明文授权 JSON；不支持未知对象或加密信封导入。')
    cred = _parse(payload, source='imported', home=state, state=state, environ={})
    _save(state, cred)
    return {'status': 'ok', 'action': 'auth_imported', **describe(cred)}


def refresh_credentials(cred: Credentials, state_dir: Path, *, transport) -> Credentials:
    state = Path(state_dir)
    if not cred.allow_refresh or cred.source != 'imported' or not cred.refresh_token:
        raise CredentialError('未明确授权刷新。请显式导入自己的 refresh_token 并设置 allow_refresh: true。')
    saved = _parse(_read_json(state / 'auth.json'), source='imported', home=state, state=state, environ={})
    if not saved.allow_refresh or not hmac.compare_digest(saved.refresh_token, cred.refresh_token):
        raise CredentialError('刷新授权与本包已保存凭据不一致，请重新导入授权。')
    headers = {'User-Agent': _header_value(cred.user_agent, 'User-Agent'),
               'Content-Type': 'application/json', 'X-Refresh-Token': _header_value(cred.refresh_token, '刷新令牌'),
               'X-Auth-Refresh-Source': 'plugin', 'X-Domain': 'www.workbuddy.cn'}
    if cred.access_token:
        headers['Authorization'] = 'Bearer ' + _header_value(cred.access_token, '访问令牌')
    try:
        status, body = transport('POST', REFRESH_URL, headers, {})
    except Exception:
        raise CredentialError('刷新请求失败，请检查网络或重新授权。') from None
    if not isinstance(status, int) or not 200 <= status < 300 or not isinstance(body, dict) or type(body.get('code')) is not int or body['code'] != 0:
        raise CredentialError('刷新被服务端拒绝，请重新授权；未保存新的令牌。')
    data = body.get('data')
    if not isinstance(data, dict) or not isinstance(data.get('accessToken'), str) or not data['accessToken']:
        raise CredentialError('刷新响应缺少有效访问令牌，未保存新的令牌。')
    updated = _payload(cred)
    updated.update(access_token=data['accessToken'], refresh_token=data.get('refreshToken', cred.refresh_token))
    renewed = _parse(updated, source='imported', home=state, state=state, environ={})
    _save(state, renewed)
    return renewed


def forget_credentials(state_dir: Path) -> dict:
    path = Path(state_dir) / 'auth.json'
    try:
        existed = path.exists() or path.is_symlink()
        path.unlink(missing_ok=True)
    except OSError:
        raise CredentialError('无法删除本包授权文件，请检查状态目录权限。') from None
    return {'status': 'ok', 'action': 'auth_forgotten', 'removed': existed}


def describe(cred: Credentials) -> dict:
    expiration = None
    if cred.access_token:
        try:
            segment = cred.access_token.split('.')[1]
            claims = json.loads(base64.urlsafe_b64decode(segment + '=' * (-len(segment) % 4)))
            value = claims.get('exp') if isinstance(claims, dict) else None
            if type(value) in (int, float):
                expiration = value
        except (ValueError, IndexError, TypeError, UnicodeError):
            pass
    return {'source': cred.source, 'type': 'bearer' if cred.access_token else 'cookie' if cred.cookie else 'refresh',
            'domain': cred.domain, 'allow_refresh': cred.allow_refresh, 'expires_at': expiration}
