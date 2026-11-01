# 授权与后台排障

下文命令均接在 `SKILL.md` 指定的解释器与脚本路径后。

## 本地授权

先在官方 WorkBuddy 客户端登录，再执行 `status`。程序优先读取状态目录的 `auth.json`；没有时查找 CodeBuddyExtension 数据目录下的 `Data/Public/auth/workbuddy-desktop-ai.info` 或 `workbuddy-desktop.info`。

也可在本地准备授权 JSON，再导入；真实值仅在本地填写：

```json
{
  "access_token": "在本地填入自己的访问令牌",
  "domain": "www.workbuddy.cn",
  "allow_refresh": false
}
```

```text
auth import --file "<本地授权JSON路径>"
auth info
```

`--file -` 从标准输入读取。支持 `accessToken`、`refreshToken`、`cookie` 字段及 `auth` 包装对象。导入覆盖本包授权，不修改官方登录文件；多个账号或未知加密格式不导入。

只有用户明确授权续期时，才导入 `refresh_token` 并设 `allow_refresh: true`。之后查询也可能刷新本包令牌；`auth refresh` 显式刷新一次。官方桌面文件中的 refresh token 不自动使用。

### 加密登录态

AES-GCM 登录文件需要已有密钥，并具备 Node.js 或 Python `cryptography`。密钥按以下顺序查找，不从客户端进程提取：

1. `WORKBUDDY_ATREST_KEY` / `WORKBUDDY_ATREST_KEY_FILE`。
2. 状态目录 `runtime.json` 中的 `atrest_key_file`。
3. 状态目录的 `atrest.key` 或 `~/.workbuddy/scripts/atrest.key`。

密钥文件为 32 字节密钥的规范 Base64，或含 `atRestSecretKey` / `at_rest_secret_key` / `key` 字段的 JSON。`setup`、`service prepare/repair` 保存 Node 绝对路径和密钥文件路径，不保存内联环境密钥；后台需要可持续读取的密钥文件。

## 领取参数与结果

旅行默认选择服务端返回的首个可用目的地，可用 `--location <整数ID>` 指定已公布的目的地。未解锁 Buddy 时先在客户端解锁。脚本先领取旅行奖励，再确认空闲与限额后派遣，不自动完成成长任务。

退出码 `0` 为成功或安全跳过，`1` 为失败，`2` 为部分失败或参数错误。业务结果看 JSON 的 `status`、`checkin`、`travel`、`errors`，通知看 `notification`。

## 后台配置与状态

支持间隔为 5、10、15、20、30、60 分钟，默认 30。macOS 使用当前用户 LaunchAgent，Windows 使用当前登录用户计划任务，任务名均为 `cn.daliu.workbuddy-credits`。电脑需开机、清醒、联网且用户已登录。

`setup --prepare-only` / `service prepare` 只生成运行副本和配置，不联网、不注册。`setup` 先验证一次领取，结果为 `ok` 才注册；`service install/repair` 可直接注册并触发领取。后台副本位于状态目录的 `runtime/scripts/`，更新 skill 后用 `service repair` 同步。每个系统用户仅管理一个同名任务，切换状态目录前先卸载旧任务。

`service status` 同时满足以下条件，才能报告近期后台执行成功：

| 字段 | 要求 |
|---|---|
| `registered` | `true`；`null` 表示系统查询受阻 |
| `last_run.background` | `true`，排除手动运行记录 |
| `last_run.status` | `ok` |
| `last_run.stale` | `false`，记录在有效窗口内 |

有效窗口为 `2 × 间隔 + 5` 分钟；核对 `last_run.timestamp` 与 `age_seconds`。证明退出客户端后仍运行，还需退出后的系统触发记录。确认已注册但缺少后台记录时，报告“已注册，后台实际执行待验证”；未注册或查询受阻则如实报告对应状态。

## 排障与清理

| 现象 | 处理 |
|---|---|
| 401/403、登录失效 | 在客户端重新登录；已导入授权的，更新本包授权或按用户要求 `auth clear` 后恢复桌面来源 |
| 密钥不可用 | 更新本人已有密钥文件，或重新导入授权 |
| 后台找不到 Python/Node | 定位已有可用运行时，再执行 `service repair` |
| 系统拒绝激活 | 交付返回的 `activation_script`（macOS 为 `install.command`，Windows 为 `install.cmd`）及具体错误，用户在正常系统会话运行后再查状态 |
| 签到成功、旅行失败 | 保留已领取积分，核对旅行状态后再决定下一步 |
| 接口字段变化 | 停止相关写操作，读 [接口排障](protocol.md) |

`service uninstall` 删除调度配置，保留授权和日志；`auth clear` 只删除本包 `auth.json`。彻底清理时先卸载调度，再按用户要求删除状态目录，不删除官方客户端数据或外部密钥。分享日志时脱敏，分发 skill 不带状态目录。
