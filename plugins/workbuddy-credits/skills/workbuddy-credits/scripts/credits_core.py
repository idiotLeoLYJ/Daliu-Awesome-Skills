"""Independent WorkBuddy credits client. Only check-in and travel may mutate rewards."""
from __future__ import annotations

import json
import math
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from http.client import HTTPException

OFFICIAL_HOSTS = {'www.workbuddy.cn', 'workbuddy.cn', 'www.codebuddy.cn', 'codebuddy.cn', 'copilot.tencent.com'}
CST = timezone(timedelta(hours=8))


class ApiError(Exception):
    def __init__(self, message, *, status=None, code=None):
        super().__init__(message)
        self.status, self.code = status, code


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ApiError('接口要求重定向，已停止以保护授权信息。', status=code)


def http_transport(method, url, headers, body):
    """Strict TLS, no redirects, bounded response. Never expose raw network errors."""
    parsed = urllib.parse.urlsplit(url)
    if (parsed.scheme != 'https' or parsed.hostname not in OFFICIAL_HOSTS
            or parsed.username or parsed.password or parsed.port not in (None, 443)):
        raise ApiError('拒绝向非官方 HTTPS 地址发送授权信息。')
    data = None if body is None else json.dumps(body, ensure_ascii=False).encode('utf-8')
    request_headers = dict(headers)
    request_headers.update({'Content-Type': 'application/json', 'Accept': 'application/json'})
    request = urllib.request.Request(url, data=data, headers=request_headers, method=method)
    opener = urllib.request.build_opener(NoRedirect())
    try:
        try:
            response = opener.open(request, timeout=25)
        except urllib.error.HTTPError as exc:
            response = exc
        with response:
            status = response.code
            raw = response.read(2 * 1024 * 1024 + 1)
    except ApiError:
        raise
    except (OSError, urllib.error.URLError, ValueError, HTTPException):
        raise ApiError('网络请求失败；请检查联网、证书和代理设置。') from None
    if len(raw) > 2 * 1024 * 1024:
        raise ApiError('接口响应过大，已停止。', status=status)
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeError):
        raise ApiError('接口未返回 JSON；请检查登录状态或稍后重试。', status=status) from None
    if not isinstance(payload, dict):
        raise ApiError('接口返回结构发生变化。', status=status)
    return status, payload


def number(value):
    if isinstance(value, bool) or value is None:
        return None
    try:
        value = float(value)
    except (ValueError, TypeError):
        return None
    if not math.isfinite(value):
        return None
    return int(value) if value.is_integer() else value


def flag(value):
    if value is True or type(value) is int and value == 1:
        return True
    if value is False or type(value) is int and value == 0:
        return False
    return None


def safe_data(value):
    """Keep response data usable without putting credential fields in reports."""
    if isinstance(value, dict):
        return {str(k): safe_data(v) for k, v in value.items()
                if not re.search(r'token|secret|cookie|authorization|password|credential', str(k), re.I)}
    if isinstance(value, list):
        return [safe_data(v) for v in value[:500]]
    if isinstance(value, str):
        return re.sub(r'eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+', '[已脱敏]', value)[:2000]
    if value is None or isinstance(value, (bool, int, float)):
        return value
    return None


def summarize_checkin(data, *, now=None):
    out = {'balance': None, 'checkin_total': number(data.get('total_credits')),
           'streak_days': number(data.get('streak_days')),
           'today_checked_in': flag(data.get('today_checked_in')),
           'daily_credit': number(data.get('daily_credit'))}
    for key in ('activity_name', 'end_time', 'start_time', 'active', 'next_streak_day',
                'is_streak_day', 'calendar', 'month_days', 'total_days', 'weekly_days'):
        if key in data:
            out[key] = safe_data(data[key])
    # Forecast only the base daily award; never infer a streak from total days.
    try:
        today = (now or datetime.now(CST)).astimezone(CST)
        end = datetime.fromisoformat(str(data['end_time']).replace('Z', '+00:00'))
        if end.tzinfo is None:
            end = end.replace(tzinfo=CST)
        daily = out['daily_credit']
        if daily is not None and daily >= 0 and out['today_checked_in'] is not None:
            days = max(0, (end.astimezone(CST).date() - today.date()).days + (not out['today_checked_in']))
            if end <= today or flag(data.get('active')) is False:
                days = 0
            out['daily_forecast'] = {
                'days': days, 'credits': days * daily,
                'basis': '按北京时间至活动结束、每日均可签到估算；不含旅行和额外奖励，以服务端规则为准。'}
    except (KeyError, TypeError, ValueError):
        pass
    return out


def _error(exc, default='接口请求失败。'):
    return {'action': 'error', 'credit': 0, 'message': str(exc) if isinstance(exc, ApiError) else default}


class CreditsClient:
    def __init__(self, credentials, *, transport=None):
        self.credentials = credentials
        self.transport = transport or http_transport
        self.routes = {}
        self.checkin_data = {}

    def request(self, method, url, body=None, *, allow_codes=()):
        status, payload = self.transport(method, url, self.credentials.headers(), body)
        if not isinstance(payload, dict):
            raise ApiError('接口返回结构发生变化。', status=status)
        code = payload.get('code')
        if code in allow_codes and status not in (401, 403):
            return payload
        if status in (401, 403):
            raise ApiError('登录授权已失效或账号无权限，请重新登录或更新本地授权。', status=status, code=code)
        if not 200 <= status < 300:
            raise ApiError('接口请求失败（HTTP %s）。' % status, status=status, code=code)
        if code not in (0, '0', None):
            display = str(code) if isinstance(code, (int, float)) or str(code).isdigit() else '未知'
            raise ApiError('接口返回业务错误（代码 %s）。' % display, status=status, code=code)
        if 'data' not in payload or not isinstance(payload['data'], (dict, list)):
            raise ApiError('接口回执缺少有效 data，结果未确认。', status=status, code=code)
        return payload

    def read_route(self, key, method, candidates):
        if key in self.routes:
            return self.request(method, self.routes[key], {} if method == 'POST' else None)['data']
        last = None
        for url in candidates:
            try:
                data = self.request(method, url, {} if method == 'POST' else None)['data']
                self.routes[key] = url
                return data
            except ApiError as exc:
                if exc.status != 404:
                    raise
                last = exc
        raise last or ApiError('没有可用的接口。')

    def read_checkin(self):
        domains = list(dict.fromkeys([self.credentials.domain, 'www.workbuddy.cn', 'www.codebuddy.cn']))
        candidates = ['https://%s%s/billing/meter/checkin-activity-status' % (domain, prefix)
                      for domain in domains for prefix in ('/v2', '')]
        data = self.read_route('checkin', 'POST', candidates)
        if not isinstance(data, dict):
            raise ApiError('签到状态结构无效，未执行领取。')
        self.checkin_data = data
        return data

    def read_travel(self):
        data = self.read_route('travel', 'GET', [
            'https://www.workbuddy.cn' + prefix + '/activity/growth/buddy/travel/status'
            for prefix in ('/v2', '')])
        if not isinstance(data, dict):
            raise ApiError('旅行状态结构无效。')
        return data

    def checkin(self):
        try:
            data = self.read_checkin()
            if flag(data.get('active')) is False:
                return {'action': 'inactive', 'credit': 0, 'message': '签到活动当前未开放。'}
            signed = flag(data.get('today_checked_in'))
            if signed is True:
                return {'action': 'already_signed', 'credit': 0, 'message': '今天已签到。'}
            if signed is None:
                raise ApiError('签到状态缺少明确的今日签到标志，未执行领取。')
            url = self.routes['checkin'].rsplit('/', 1)[0] + '/daily-checkin'
            response = self.request('POST', url, {}, allow_codes=(10001, '10001'))
            if response.get('code') in (10001, '10001'):
                if flag(self.read_checkin().get('today_checked_in')) is True:
                    return {'action': 'already_signed', 'credit': 0, 'message': '状态回读确认今天已签到。'}
                raise ApiError('服务端提示重复签到，但状态尚未确认；本轮不重试领取。')
            receipt = response['data']
            if not isinstance(receipt, dict):
                raise ApiError('签到回执结构无效，领取结果未确认；请在客户端核对。')
            credit = number(receipt.get('credit'))
            if credit is None or credit < 0 or response.get('code') not in (0, '0'):
                raise ApiError('签到回执缺少有效积分，领取结果未确认；请在客户端核对。')
            self.checkin_data = dict(data, today_checked_in=True)
            # Don't relabel stale cumulative totals as a post-claim balance.
            self.checkin_data.pop('total_credits', None)
            return {'action': 'claimed', 'credit': credit, 'message': '签到领取成功。'}
        except ApiError as exc:
            return _error(exc)

    def travel(self, *, location=None):
        claimed = 0
        did_claim = False
        try:
            data = self.read_travel()
            state = data.get('state')
            if data.get('has_buddy') is False:
                return {'action': 'unavailable', 'credit': 0, 'message': '请先在客户端解锁并选择 Buddy。'}
            root = self.routes['travel'].rsplit('/', 1)[0]
            if state == 'arrived':
                record = data.get('record_id')
                if '/v2/' in root and (record is None or record == '' or record == 0):
                    raise ApiError('已到达，但缺少旅行记录 ID，未领取或重新派遣。')
                body = {'record_id': record} if record is not None and record != '' else {}
                receipt = self.request('POST', root + '/claim', body)
                if not isinstance(receipt['data'], dict):
                    raise ApiError('旅行领取回执结构无效，未继续派遣；请在客户端核对。')
                claimed = number(receipt['data'].get('reward_credit'))
                if claimed is None or claimed < 0 or receipt.get('code') not in (0, '0'):
                    raise ApiError('旅行领取回执缺少有效积分，未继续派遣。')
                did_claim = True
                data = self.read_travel()
                state = data.get('state')
            if state == 'traveling':
                return {'action': 'claimed' if did_claim else 'traveling', 'credit': claimed,
                        'message': '已领取；Buddy 仍显示旅行中。' if did_claim else 'Buddy 正在旅行中。',
                        'state': safe_data(data)}
            if state != 'idle':
                raise ApiError('旅行状态未确认空闲，未重新派遣。')
            limit = flag(data.get('daily_limit_reached'))
            if limit is True:
                return {'action': 'claimed' if did_claim else 'limit_reached', 'credit': claimed,
                        'message': '今日派遣已达上限。', 'state': safe_data(data)}
            if limit is None:
                raise ApiError('缺少明确的今日派遣限额状态，未派遣。')
            cfg = self.request('GET', root + '/config')['data']
            locations = cfg.get('locations') if isinstance(cfg, dict) else None
            ids = [x['id'] for x in locations if isinstance(x, dict) and x.get('id') is not None] if isinstance(locations, list) else []
            if not ids or location is not None and location not in ids:
                raise ApiError('没有可用目的地，或指定目的地不在服务端列表中。')
            target = location if location is not None else ids[0]
            receipt = self.request('POST', root + '/depart', {'location_id': target})
            if receipt.get('code') not in (0, '0'):
                raise ApiError('旅行派遣回执不完整，结果未确认。')
            confirmed = receipt['data']
            if not isinstance(confirmed, dict) or confirmed.get('state') != 'traveling':
                confirmed = self.read_travel()
            if confirmed.get('state') != 'traveling':
                raise ApiError('派遣后的旅行状态未确认，本轮不重复派遣。')
            return {'action': 'claimed_and_dispatched' if did_claim else 'dispatched',
                    'credit': claimed, 'message': '已领取并再次派遣。' if did_claim else '已派出 Buddy。',
                    'state': safe_data(confirmed), 'location_id': target}
        except ApiError as exc:
            result = _error(exc)
            if did_claim:
                result.update(credit=claimed, claimed=True)
            return result

    def balance(self):
        data = self.read_route('balance', 'POST', [
            'https://www.workbuddy.cn/billing/meter/get-user-resource-summary',
            'https://www.workbuddy.cn/v2/billing/meter/get-user-resource-summary'])
        packages = data.get('Packages') if isinstance(data, dict) else None
        if not isinstance(packages, list):
            raise ApiError('余额接口未返回套餐明细，余额未知。')
        values = [number(x.get('CycleRemainCapacity')) if isinstance(x, dict) else None for x in packages]
        if any(x is None for x in values):
            raise ApiError('部分套餐余额缺失，未计算总余额。')
        return sum(values), safe_data(packages)

    def growth(self):
        out = {}
        for name, path in [('profile', 'profile'), ('tasks', 'tasks'), ('buddy', 'buddy/info')]:
            try:
                data = self.read_route('growth_' + name, 'GET', [
                    'https://www.workbuddy.cn' + prefix + '/activity/growth/' + path for prefix in ('/v2', '')])
                out[name] = safe_data(data.get('tasks', []) if name == 'tasks' and isinstance(data, dict) else data)
            except ApiError as exc:
                out[name] = None
                out.setdefault('errors', []).append(name + ': ' + str(exc))
        return out

    def status(self):
        result = {'status': 'ok', 'read_only': True, 'errors': [], 'summary': {'balance': None}}
        try:
            data = self.read_checkin()
            result['summary'] = summarize_checkin(data)
            result['checkin'] = {'action': 'query', 'state': safe_data(data)}
        except ApiError as exc:
            result['errors'].append(str(exc))
        try:
            value, packages = self.balance()
            result['summary']['balance'] = value
            result['packages'] = packages
        except ApiError as exc:
            result['errors'].append(str(exc))
        try:
            result['travel'] = {'action': 'query', 'state': safe_data(self.read_travel())}
        except ApiError as exc:
            result['errors'].append(str(exc))
        result['growth'] = self.growth()
        result['errors'].extend(result['growth'].get('errors', []))
        if result['errors']:
            result['status'] = 'partial' if 'checkin' in result or 'packages' in result else 'error'
        return result

    def run(self, *, include_checkin=True, include_travel=True, location=None):
        result = {'status': 'ok', 'read_only': False, 'errors': []}
        parts = []
        if include_checkin:
            result['checkin'] = self.checkin()
            parts.append(result['checkin'])
        if include_travel:
            result['travel'] = self.travel(location=location)
            parts.append(result['travel'])
        result['summary'] = summarize_checkin(self.checkin_data)
        result['errors'] = [p['message'] for p in parts if p['action'] == 'error']
        if result['errors']:
            result['status'] = 'error' if len(result['errors']) == len(parts) else 'partial'
        return result
