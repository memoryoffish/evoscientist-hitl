# EvoScientist v7 — 后端部署 & IM 接入

> 后台跑 · 多渠道接入 · 飞书/Telegram/Slack/Discord/钉钉/微信/邮件/QQ/Signal/iMessage

---

## 1. 两种运行形态

| 形态 | 命令 | 场景 |
|------|------|------|
| **一次性 run** | `uv run python -m EvoScientist -m run -n <name> -p "..."` | 跑单个 survey，跑完即退 |
| **后台 serve** | `uv run python -m EvoScientist serve` | 常驻后台，挂接 IM 渠道，收到消息才触发 agent |

前者做研究，后者做"AI 研究员小助手"。本文讲 `serve`。

---

## 2. 后台 serve 模式

### 2.1 最小启动

```bash
uv run python -m EvoScientist serve --auto-approve
```

参数：
- `--auto-approve` — 工具调用自动批准（后台必需）
- `--no-thinking` — 不把 thinking 流推送到渠道（节省 token）
- `--workdir <path>` — 指定 workspace 根目录
- `--ask-user` — 允许 agent 主动问用户偏好
- `--debug` — 打开 DEBUG log

按 Ctrl+C 停止。

### 2.2 后台运行

```bash
nohup uv run python -m EvoScientist serve --auto-approve --no-thinking \
  > logs/serve.log 2>&1 &
echo $! > .pid
```

### 2.3 macOS 24/7 launchd（推荐）

见 [../recipes/deployment-macos-24h.md](../recipes/deployment-macos-24h.md) — 完整的 `launchctl` + `ccproxy` + `Telegram` 配方。

---

## 3. 配置入口

### 3.1 onboard 向导（首次必跑）

```bash
uv run python -m EvoScientist onboard
```

交互式配置：
- LLM provider (Anthropic / OpenAI / ccproxy OAuth)
- 启用哪些 channel
- 每个 channel 的 token / secret
- STT（可选）
- 允许的 sender list

配置落盘到 `~/.config/evoscientist/config.toml` 或 `.env`。

### 3.2 手动配置（.env）

环境变量优先级最高。关键变量：

```bash
# LLM
ANTHROPIC_API_KEY=sk-ant-...
OPENAI_API_KEY=sk-...
ANTHROPIC_AUTH_MODE=api_key   # 或 oauth (走 ccproxy)

# Web 搜索（research-agent 必需）
TAVILY_API_KEY=tvly-...

# Workspace
DEFAULT_WORKDIR=/Users/you/workspace
AUTO_APPROVE=true
```

### 3.3 channel 管理

```bash
uv run python -m EvoScientist channel list       # 列出已配置
uv run python -m EvoScientist channel enable feishu
uv run python -m EvoScientist channel test feishu # 发一条测试消息
```

---

## 4. 飞书（Feishu / Lark）接入

### 4.1 前置：在飞书开放平台建应用

1. 登录 [open.feishu.cn](https://open.feishu.cn/) → 创建企业自建应用
2. 进入 **凭证与基础信息** 拿到：
   - `App ID`
   - `App Secret`
3. 进入 **事件与回调** → 开启 `im.message.receive_v1`
4. 进入 **权限管理** 申请：
   - `im:message`（读消息）
   - `im:message:send_as_bot`（发消息）
5. 发布应用（企业内或测试企业）

### 4.2 两种订阅模式

| 模式 | 何时用 | 优缺点 |
|------|-------|-------|
| **webhook** (默认) | 有公网域名或内网穿透 | 简单，但需要 HTTPS 公网 URL |
| **websocket** | Mac Mini / 家里机器 | 无需公网，飞书 SDK 主动长连，推荐 |

### 4.3 webhook 模式配置

`.env`：
```bash
FEISHU_APP_ID=cli_xxxxxxxx
FEISHU_APP_SECRET=xxxxxxxxxxxxxxxxxx
FEISHU_VERIFICATION_TOKEN=xxxxxxxx    # 飞书后台 "Encrypt Key" 附近生成
FEISHU_ENCRYPT_KEY=                    # 可选，启用消息加密时填
FEISHU_WEBHOOK_PORT=9000
FEISHU_SUBSCRIPTION_MODE=webhook
FEISHU_ALLOWED_SENDERS=ou_xxxx,ou_yyyy   # 白名单 open_id（逗号分隔）
FEISHU_DOMAIN=https://open.feishu.cn     # 海外用 https://open.larksuite.com
```

飞书后台 **事件订阅** 填：
```
https://<你的公网域名>/feishu/events
```

启动：
```bash
uv run python -m EvoScientist serve --auto-approve
# → 监听 0.0.0.0:9000，等飞书 POST 回调
```

公网暴露选项：
- 有 VPS → Nginx 反代 9000 端口
- 本地测试 → `cloudflared tunnel` 或 `ngrok`

### 4.4 websocket 模式配置（推荐家用）

```bash
FEISHU_APP_ID=cli_xxxxxxxx
FEISHU_APP_SECRET=xxxxxxxxxxxxxxxxxx
FEISHU_SUBSCRIPTION_MODE=websocket
FEISHU_ALLOWED_SENDERS=ou_xxxx
```

不需要 webhook_port / verification_token。飞书 SDK 会主动长连到 `open.feishu.cn`。

启动后直接测试：在飞书 @ 你的 bot 发消息，agent 就会处理。

### 4.5 会话隔离

每个飞书 `chat_id` 对应一个独立 thread。多人群聊时，agent 的上下文按群隔离，不会串。

---

## 5. 其他渠道速查

每个渠道都在 `EvoScientist/channels/<name>/` 下，模式统一：配置 env → 启动 `serve` → 自动注册。

### 5.1 Telegram

```bash
TELEGRAM_BOT_TOKEN=123456:ABC...
TELEGRAM_ALLOWED_SENDERS=123456789       # 你的 user ID
TELEGRAM_PROXY=socks5://127.0.0.1:1080   # 可选
```

### 5.2 Slack

```bash
SLACK_BOT_TOKEN=xoxb-...
SLACK_APP_TOKEN=xapp-...        # Socket Mode 用
SLACK_ALLOWED_CHANNELS=C0123,C0456
```

### 5.3 Discord

```bash
DISCORD_BOT_TOKEN=MTIxxx...
DISCORD_ALLOWED_CHANNELS=111,222
```

### 5.4 钉钉（DingTalk）

```bash
DINGTALK_CLIENT_ID=dingxxxxx
DINGTALK_CLIENT_SECRET=xxxxx
DINGTALK_ALLOWED_SENDERS=userid1,userid2
```

### 5.5 微信（企业微信 / 公众号）

```bash
# 企业微信
WECHAT_BACKEND=wecom
WECHAT_WECOM_CORP_ID=wwxxx
WECHAT_WECOM_AGENT_ID=1000002
WECHAT_WECOM_SECRET=xxxxx
WECHAT_WECOM_TOKEN=xxxxx
WECHAT_WECOM_ENCODING_AES_KEY=xxxxx
WECHAT_WEBHOOK_PORT=9001

# 公众号
WECHAT_BACKEND=mp
WECHAT_MP_APP_ID=wxxxxx
WECHAT_MP_APP_SECRET=xxxxx
WECHAT_MP_TOKEN=xxxxx
```

### 5.6 Email (IMAP + SMTP)

```bash
EMAIL_IMAP_HOST=imap.gmail.com
EMAIL_IMAP_USERNAME=you@gmail.com
EMAIL_IMAP_PASSWORD=<app-password>
EMAIL_SMTP_HOST=smtp.gmail.com
EMAIL_SMTP_USERNAME=you@gmail.com
EMAIL_SMTP_PASSWORD=<app-password>
EMAIL_FROM_ADDRESS=you@gmail.com
EMAIL_POLL_INTERVAL=30           # 秒
EMAIL_ALLOWED_SENDERS=friend@example.com
EMAIL_SUBJECT_PREFIX=Re:
```

### 5.7 QQ / Signal / iMessage

同 pattern，见 `EvoScientist/config/settings.py`。

---

## 6. 多渠道同时启用

```bash
FEISHU_APP_ID=...
FEISHU_APP_SECRET=...
TELEGRAM_BOT_TOKEN=...
SLACK_BOT_TOKEN=...

uv run python -m EvoScientist serve --auto-approve
```

`channel_manager` 会并发启动所有配置了 token 的 channel。每个 channel 独立 task，互不阻塞。

---

## 7. OAuth 模式（ccproxy）

不想用 API key、想用 Claude Code 订阅额度时：

```bash
ANTHROPIC_AUTH_MODE=oauth
```

`serve` 启动时会自动拉起本地 `ccproxy` 进程（需要单独装：见 [../recipes/deployment-macos-24h.md](../recipes/deployment-macos-24h.md)）。

---

## 8. 运行期监控

```bash
# 所有渠道状态
uv run python -m EvoScientist channel list

# 单 channel 测试（发一条 "hello"）
uv run python -m EvoScientist channel test feishu

# 停所有 channel（不退 serve）
uv run python -m EvoScientist channel stop feishu
```

---

## 9. 从 IM 触发 deep-survey

接入 channel 后，在 IM 里发：

```
用 deep-survey skill 调研 KV Cache Compression，Lite Mode，输出到 artifacts/kvcache/
```

agent 会：
1. 在当前 thread 里拉起 pipeline
2. 每个 phase 完成推送进度消息（除非 `--no-thinking`）
3. Phase 6 归档后发一条 "Done" + summary 链接

适合：
- 通勤时远程下 survey 任务
- 团队群里让机器人跑 lit review
- 邮件里转发 paper 让 agent 加到 landscape

---

## 10. 安全注意

1. **Allowed senders 白名单必填** — 不填任何人都能触发你的 LLM 账单
2. **API key 绝不进 git** — `.env` 加 `.gitignore`
3. **公网 webhook 用 HTTPS + verification_token** — 防止伪造事件
4. **`--auto-approve` 只在白名单场景开** — 否则 bad actor 可以让 bot 执行任意 bash

---

## 11. 故障排查

| 症状 | 排查 |
|------|------|
| 启动立刻退出 | 检查 `.env` / `channel_enabled` 是否为 true |
| 飞书 webhook 403 | `FEISHU_VERIFICATION_TOKEN` 对不上；或 allowed_senders 不含当前用户 |
| Telegram 连不上 | 试 `TELEGRAM_PROXY=socks5://127.0.0.1:1080` |
| 收到消息但 agent 不回 | log 搜 `rate_limit` / `invalid_api_key` / `tool_timeout` |
| ccproxy OAuth 过期 | `ccproxy auth login claude-api` 重新登录 |

---

## 12. 参考

- Channel 源码：[EvoScientist/channels/](../../EvoScientist/channels/)
- 全局 config：[EvoScientist/config/settings.py](../../EvoScientist/config/settings.py)
- serve 入口：[EvoScientist/cli/commands.py](../../EvoScientist/cli/commands.py) (line 483)
- macOS 24/7 部署配方：[../recipes/deployment-macos-24h.md](../recipes/deployment-macos-24h.md)
