# 通知配置

通知由领取结果触发，不提供固定时刻余额日报。用户明确要求后再配置；地址、SMTP 主机等缺失时补问，密码、令牌与 webhook 由用户在本地填写。

运行 `notify-config --init` 生成默认关闭的 `notifications.json`，或用 `notify-config --file <本地JSON>` 导入。配置命令不发送测试消息。顶层与渠道的 `enabled` 都须为 `true`；启用后通知失败/部分失败，`success_notify: true` 还通知本次领取或新派遣。同一种后台错误每个本地日期、每个渠道最多尝试一次。

以下配置仅写本地通知日志，不弹窗、不外发：

```json
{
  "enabled": true,
  "success_notify": true,
  "channels": {
    "system": {"enabled": true}
  }
}
```

外部渠道放入 `channels`，每个对象加 `enabled: true`：

| 渠道 | 必填字段 | 可选字段 / 说明 |
|---|---|---|
| `wecom` | `webhook` | 企业微信群机器人 HTTPS 地址 |
| `dingtalk` / `feishu` | `webhook` | `secret`，启用签名时填写 |
| `email` | `host`, `from`, `to` | `port`, `username`, `password`, `tls`；TLS 为 `ssl` / `starttls`，默认 SSL 465 |
| `bark` | `device_key` | `server`，默认 `https://api.day.app` |
| `telegram` | `bot_token`, `chat_id` | 文本通知 |
| `pushplus` / `wechat` | `token` | `topic`；通过 PushPlus 转发微信 |
| `webhook` / `qq` | `url` | `headers`；自有 HTTPS 网关 |
| `sms` | `url`, `allow_paid: true` | `headers`；需自有短信网关和明确收费授权 |

通用网关接收 `{"title":"…","message":"…","status":"ok/partial/error"}`，需确保目标接受此格式。HTTP 渠道使用 HTTPS 并拒绝重定向，SMTP 使用 TLS。

按返回的 `notification.channels` 报告：`sent` 为已发送，`accepted` 为服务方接收/入队，`logged` 为本地记录，`deduplicated` 为去重跳过，`error` 为失败。`accepted` 不代表收件人已看到。
