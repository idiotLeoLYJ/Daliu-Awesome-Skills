# 接口排障

接口异常时结合下表与 `scripts/credits_core.py`、`scripts/credentials.py` 定位。以下为脚本使用的请求契约，客户端接口变化时需重新核对。

| 用途 | 请求路径 / 方法 | 关键字段 |
|---|---|---|
| 签到状态 | `POST /v2/billing/meter/checkin-activity-status`，404 后尝试无 `/v2` | `today_checked_in`, `daily_credit`, `total_credits`, `streak_days`, `end_time` |
| 签到领取 | 与签到状态同根的 `POST daily-checkin` | `code=0`, `data.credit`；10001 需回读今日已签到 |
| 套餐余额 | `POST /billing/meter/get-user-resource-summary`，404 后尝试 `/v2` | `Packages[].CycleRemainCapacity`，完整时求和 |
| 成长概况/任务/Buddy | `GET /v2/activity/growth/profile`, `tasks`, `buddy/info`，404 后尝试无 `/v2` | 只查询，不自动完成任务 |
| 旅行状态 | `GET /v2/activity/growth/buddy/travel/status`，404 后尝试无 `/v2` | `state`, `has_buddy`, `record_id`, `daily_limit_reached` |
| 旅行领取 | 同根 `POST claim` | `/v2` 路径传 `record_id`；回执 `reward_credit` |
| 目的地/派遣 | 同根 `GET config`、`POST depart` | `locations[].id`、`location_id`；需确认 `state=traveling` |
| 授权续期 | `POST https://copilot.tencent.com/v2/plugin/auth/token/refresh` | `X-Refresh-Token`；`data.accessToken`，可选 `refreshToken` |

请求仅发往代码白名单的官方 HTTPS 主机，拒绝重定向。只有 404 才尝试兼容查询路径；认证失败或未知状态字段时停止。奖励写请求不自动切换路径或重试。

修改请求处理后，在 skill 目录使用 Python 3.10+ 执行离线回归：

```text
python3 -B -m unittest discover -s tests -v
```

测试检查响应读取失败时的错误处理与已成功签到结果保留。账号领取、系统触发和通知送达以对应环境的实际执行结果为准。
