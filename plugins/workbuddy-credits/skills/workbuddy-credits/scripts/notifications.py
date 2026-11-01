"""Optional, isolated notifications. Missing configuration means no delivery.

``notify`` reads ``state_dir/notifications.json``. Both the top-level ``enabled``
and each channel's ``enabled`` must be true. ``success_notify`` defaults false;
errors and partial results are eligible by default. All returned diagnostics are
local fixed codes, never provider response bodies or transport exception text.

The injectable HTTP boundary is ``transport(url, payload_dict, headers_dict)``;
it returns the decoded JSON response dict or raises on HTTP/transport failure.
The default boundary requires HTTPS with certificate validation and rejects all
redirects. Email has a separate ``send_email(config, title, text)`` boundary.
``system`` only appends a redacted local JSONL record; it never opens a popup.

Channels: wecom/dingtalk/feishu use ``webhook`` (optional ``secret`` for the
latter two); email uses host/port/from/to/username/password/tls (ssl or starttls);
bark uses device_key and optional server; telegram uses bot_token/chat_id;
pushplus (alias wechat) uses token and optional topic; webhook and qq use url
and optional headers. sms is the same explicitly configured generic gateway,
requires allow_paid=true, and does not assume any vendor's SMS protocol.
"""
from __future__ import annotations

import base64
from datetime import datetime
from email.message import EmailMessage
import hashlib
import hmac
import json
import math
import os
from pathlib import Path
import re
import smtplib
import ssl
import tempfile
import time
from urllib.error import HTTPError
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, HTTPSHandler, Request, build_opener


_CHANNELS = {"system", "wecom", "dingtalk", "feishu", "email", "bark", "telegram",
             "pushplus", "wechat", "webhook", "qq", "sms"}
_SECRET_KEYS = {"token", "bot_token", "secret", "password", "device_key", "authorization",
                "cookie", "access_token", "refresh_token", "api_key", "apikey"}
_URL = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
_CREDENTIAL = re.compile(
    r"((?:access[_-]?token|refresh[_-]?token|token|secret|password|api[_-]?key|cookie)"
    r"\s*[\"']?\s*[=:]\s*[\"']?)[^\s,;\"'}]+", re.IGNORECASE)
_AUTH = re.compile(r"\b(Bearer|Basic)\s+[^\s,;\"']+", re.IGNORECASE)


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        # Even same-origin redirects are unnecessary for these POST endpoints.
        raise HTTPError("", code, "notification_redirect_blocked", {}, None)


def _https_url(value: object) -> str:
    if not isinstance(value, str) or any(c in value for c in "\r\n\t"):
        raise ValueError("invalid_url")
    parsed = urlsplit(value)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.password is not None or parsed.fragment):
        raise ValueError("https_required")
    # Evaluate port now so malformed ports fail before entering the transport.
    _ = parsed.port
    return value


def http_transport(url: str, payload: dict, headers: dict) -> dict:
    """POST JSON using verified TLS. A caller can inject this entire boundary."""
    url = _https_url(url)
    request_headers = {"Content-Type": "application/json; charset=utf-8", **headers}
    request = Request(url, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                      headers=request_headers, method="POST")
    opener = build_opener(_NoRedirect(), HTTPSHandler(context=ssl.create_default_context()))
    with opener.open(request, timeout=15) as response:
        raw = response.read(1_048_577)
        if len(raw) > 1_048_576:
            raise ValueError("response_too_large")
        # A generic webhook may legitimately return an empty success body.
        decoded = json.loads(raw.decode("utf-8")) if raw.strip() else {}
        if not isinstance(decoded, dict):
            raise ValueError("invalid_response")
        return decoded


def send_email(config: dict, title: str, text: str) -> None:
    """Send with authenticated TLS only; isolated so tests never contact SMTP."""
    host = config.get("host")
    recipients = config.get("to")
    if isinstance(recipients, str):
        recipients = [recipients]
    if (not isinstance(host, str) or not host or any(c in host for c in "/\r\n")
            or not isinstance(recipients, list) or not recipients
            or not all(isinstance(item, str) and item and "\n" not in item and "\r" not in item for item in recipients)
            or not isinstance(config.get("from"), str) or not config["from"]):
        raise ValueError("invalid_email_config")
    mode = config.get("tls", "ssl")
    if mode not in {"ssl", "starttls"}:
        raise ValueError("tls_required")
    port = config.get("port", 465 if mode == "ssl" else 587)
    if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
        raise ValueError("invalid_email_port")
    message = EmailMessage()
    message["From"] = config["from"]
    message["To"] = ", ".join(recipients)
    message["Subject"] = title
    message.set_content(text)
    context = ssl.create_default_context()
    if mode == "ssl":
        connection = smtplib.SMTP_SSL(host, port, timeout=15, context=context)
    else:
        connection = smtplib.SMTP(host, port, timeout=15)
    with connection as smtp:
        if mode == "starttls":
            smtp.ehlo()
            smtp.starttls(context=context)
            smtp.ehlo()
        username = config.get("username")
        if username:
            password = config.get("password")
            if not isinstance(username, str) or not isinstance(password, str) or not password:
                raise ValueError("email_credentials_required")
            smtp.login(username, password)
        if smtp.send_message(message):
            raise ValueError("email_recipient_refused")


def _today() -> str:
    return datetime.now().astimezone().date().isoformat()


def _secret_values(value: object, sensitive: bool = False) -> set[str]:
    values: set[str] = set()
    if isinstance(value, dict):
        for key, item in value.items():
            values.update(_secret_values(item, sensitive or str(key).lower() in _SECRET_KEYS or key == "headers"))
    elif isinstance(value, list):
        for item in value:
            values.update(_secret_values(item, sensitive))
    elif isinstance(value, str) and sensitive and value:
        values.add(value)
        if value.lower().startswith("bearer "):
            values.add(value[7:])
    return values


def _redact(value: object, secrets: set[str]) -> str:
    text = str(value)
    for secret in sorted(secrets, key=len, reverse=True):
        text = text.replace(secret, "[redacted]")
    text = _URL.sub("[redacted-url]", text)
    text = _AUTH.sub(r"\1 [redacted]", text)
    return _CREDENTIAL.sub(r"\1[redacted]", text)


def _positive_credit(value: object) -> bool:
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and value > 0)


def _has_gain(result: dict) -> bool:
    if result.get("read_only") is True:
        return False
    checkin = result.get("checkin") or {}
    travel = result.get("travel") or {}
    if travel.get("action") in {"dispatched", "claimed_and_dispatched"}:
        return True
    return (checkin.get("action") == "claimed" and _positive_credit(checkin.get("credit"))) or (
        travel.get("action") == "claimed" and _positive_credit(travel.get("credit")))


def _message(result: dict, secrets: set[str]) -> tuple[str, str]:
    title = "WorkBuddy 积分：" + ("执行异常" if result.get("status") != "ok" else "有新进展")
    lines = [title]
    for key, label in (("checkin", "签到"), ("travel", "旅行")):
        section = result.get(key) or {}
        lines.append(f"{label}: {section.get('action', 'unknown')}；积分 {section.get('credit', '未知')}；{section.get('message', '')}")
    summary = result.get("summary") or {}
    lines.append(f"余额 {summary.get('balance', '未知')}；累计签到积分 {summary.get('checkin_total', '未知')}；连续签到 {summary.get('streak_days', '未知')} 天")
    lines.extend(str(error) for error in result.get("errors", []))
    return title, _redact("\n".join(lines), secrets)[:1600]


def _atomic_json(path: Path, value: dict) -> None:
    descriptor, temporary = tempfile.mkstemp(prefix=".notifications-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            json.dump(value, handle, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def _reserve(state_dir: Path, fingerprint: str, names: list[str]) -> set[str]:
    """Reserve attempts before delivery; concurrent processes fail closed."""
    lock = state_dir / ".notifications.lock"
    try:
        lock.mkdir()
    except FileExistsError:
        # Reservation normally takes milliseconds; recover a stale crashed lock.
        if time.time() - lock.stat().st_mtime <= 120:
            raise OSError("notification_state_busy") from None
        lock.rmdir()
        lock.mkdir()
    try:
        path = state_dir / "notification-state.json"
        cache = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        if not isinstance(cache, dict):
            raise ValueError("invalid_notification_state")
        day = _today()
        if cache.get("day") != day:
            cache = {"day": day, "fingerprints": {}}
        fingerprints = cache.get("fingerprints", {})
        if not isinstance(fingerprints, dict):
            raise ValueError("invalid_notification_state")
        previous = fingerprints.get(fingerprint, [])
        if not isinstance(previous, list) or not all(isinstance(item, str) for item in previous):
            raise ValueError("invalid_notification_state")
        duplicate = set(previous).intersection(names)
        fingerprints[fingerprint] = sorted(set(previous).union(names))
        cache["fingerprints"] = fingerprints
        _atomic_json(path, cache)
        return duplicate
    finally:
        lock.rmdir()


def _required(config: dict, key: str) -> str:
    value = config.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError("missing_channel_setting")
    return value


def _http_request(name: str, config: dict, title: str, text: str, result: dict) -> tuple[str, dict, dict]:
    headers = {"Content-Type": "application/json; charset=utf-8"}
    if name in {"wecom", "dingtalk"}:
        url = _required(config, "webhook")
        content = text.encode("utf-8")[:2048].decode("utf-8", errors="ignore") if name == "wecom" else text
        payload = {"msgtype": "text", "text": {"content": content}}
        if name == "dingtalk" and config.get("secret"):
            secret = _required(config, "secret")
            stamp = str(int(time.time() * 1000))
            signature = base64.b64encode(hmac.new(secret.encode(), f"{stamp}\n{secret}".encode(), hashlib.sha256).digest()).decode()
            parsed = urlsplit(url)
            query = [(key, value) for key, value in parse_qsl(parsed.query, keep_blank_values=True)
                     if key not in {"timestamp", "sign"}]
            url = urlunsplit(parsed._replace(query=urlencode(query + [("timestamp", stamp), ("sign", signature)])))
    elif name == "feishu":
        url = _required(config, "webhook")
        payload = {"msg_type": "text", "content": {"text": text}}
        if config.get("secret"):
            stamp = str(int(time.time()))
            signing_key = f"{stamp}\n{_required(config, 'secret')}".encode()
            payload.update(timestamp=stamp, sign=base64.b64encode(hmac.new(signing_key, b"", hashlib.sha256).digest()).decode())
    elif name == "telegram":
        token = _required(config, "bot_token")
        if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
            raise ValueError("invalid_bot_token")
        chat_id = config.get("chat_id")
        if isinstance(chat_id, bool) or not isinstance(chat_id, (str, int)) or not str(chat_id):
            raise ValueError("missing_chat_id")
        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {"chat_id": chat_id, "text": text}
    elif name == "bark":
        server = config.get("server", "https://api.day.app")
        url = _https_url(server).rstrip("/") + "/push"
        payload = {"device_key": _required(config, "device_key"), "title": title, "body": text}
    elif name in {"pushplus", "wechat"}:
        url = "https://www.pushplus.plus/send"
        payload = {"token": _required(config, "token"), "title": title, "content": text,
                   "template": "txt", "channel": "wechat"}
        if config.get("topic"):
            payload["topic"] = _required(config, "topic")
    else:
        # qq and sms are generic user-owned gateways, never a made-up vendor API.
        url = _required(config, "url")
        payload = {"title": title, "message": text, "status": result.get("status", "error")}
        extra = config.get("headers", {})
        if not isinstance(extra, dict) or not all(
                isinstance(k, str) and isinstance(v, str) and not any(c in k + v for c in "\r\n")
                for k, v in extra.items()):
            raise ValueError("invalid_headers")
        headers.update(extra)
    return _https_url(url), payload, headers


def _response_status(name: str, response: dict) -> str:
    if not isinstance(response, dict):
        raise ValueError("invalid_provider_response")
    if name in {"wecom", "dingtalk"}:
        code = response.get("errcode")
        okay = not isinstance(code, bool) and code in (0, "0")
    elif name == "feishu":
        code = response.get("code", response.get("StatusCode"))
        okay = not isinstance(code, bool) and code in (0, "0")
    elif name == "telegram":
        okay = response.get("ok") is True
    elif name in {"bark", "pushplus", "wechat"}:
        code = response.get("code")
        okay = not isinstance(code, bool) and code in (200, "200")
    else:
        okay = response.get("ok") is not False and response.get("success") is not False
    if not okay:
        raise ValueError("provider_rejected")
    # pushplus's response acknowledges enqueueing, not final delivery.
    return "accepted" if name in {"pushplus", "wechat", "webhook", "qq", "sms"} else "sent"


def notify(result: dict, state_dir: Path, *, background: bool = False, transport=None) -> dict:
    """Return a separate delivery report; never mutate a credits operation result."""
    state_dir = Path(state_dir)
    try:
        path = state_dir / "notifications.json"
        if not path.exists():
            return {"status": "disabled", "reason": "not_configured", "channels": {}}
        config = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(config, dict):
            raise ValueError("invalid_config")
        if config.get("enabled") is not True:
            return {"status": "disabled", "reason": "disabled", "channels": {}}
        channels = config.get("channels", {})
        if not isinstance(channels, dict):
            raise ValueError("invalid_channels")
    except (OSError, ValueError, UnicodeError):
        return {"status": "error", "reason": "invalid_config", "channels": {}}

    failure = result.get("status") in {"error", "partial"}
    if not failure and not (config.get("success_notify") is True and _has_gain(result)):
        return {"status": "skipped", "reason": "no_notifiable_event", "channels": {}}

    report: dict = {"status": "skipped", "channels": {}}
    active = []
    for name, channel in channels.items():
        if name not in _CHANNELS:
            # Do not echo arbitrary keys from a potentially mistaken secret file.
            report["channels"]["unsupported"] = {"status": "error", "reason": "unsupported_channel"}
        elif not isinstance(channel, dict):
            report["channels"][name] = {"status": "error", "reason": "invalid_channel_config"}
        elif channel.get("enabled") is not True or (name == "sms" and channel.get("allow_paid") is not True):
            report["channels"][name] = {"status": "disabled"}
        else:
            active.append(name)

    secrets = _secret_values(config)
    title, text = _message(result, secrets)
    duplicates: set[str] = set()
    if background and failure and active:
        fingerprint_data = {"errors": result.get("errors", []), "steps": {}}
        for step in ("checkin", "travel"):
            section = result.get(step) or {}
            if section.get("action") == "error":
                fingerprint_data["steps"][step] = section.get("message", "error")
        fingerprint = hashlib.sha256(_redact(json.dumps(fingerprint_data, sort_keys=True, ensure_ascii=False), secrets).encode()).hexdigest()
        try:
            duplicates = _reserve(state_dir, fingerprint, active)
        except (OSError, ValueError, UnicodeError):
            for name in active:
                report["channels"][name] = {"status": "error", "reason": "notification_state_unavailable"}
            report["status"] = "error"
            return report

    deliver = transport or http_transport
    for name in active:
        if name in duplicates:
            report["channels"][name] = {"status": "deduplicated"}
            continue
        try:
            channel = channels[name]
            if name == "system":
                record = json.dumps({"time": datetime.now().astimezone().isoformat(), "title": title, "message": text}, ensure_ascii=False)
                descriptor = os.open(state_dir / "notifications.jsonl", os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
                with os.fdopen(descriptor, "a", encoding="utf-8") as handle:
                    handle.write(record + "\n")
                status = "logged"
            elif name == "email":
                send_email(channel, title, text)
                status = "sent"
            else:
                url, payload, headers = _http_request(name, channel, title, text, result)
                response = deliver(url, payload, headers)
                status = _response_status(name, response)
            report["channels"][name] = {"status": status}
        except Exception:
            # Transport exceptions and provider messages frequently include secrets.
            report["channels"][name] = {"status": "error", "reason": "notification_failed"}
    statuses = [item["status"] for item in report["channels"].values()]
    succeeded = any(status in {"sent", "accepted", "logged"} for status in statuses)
    failed = "error" in statuses
    report["status"] = "partial" if failed and succeeded else "error" if failed else "sent" if succeeded else "skipped"
    return report
