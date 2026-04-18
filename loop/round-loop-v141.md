# Loop V141: stuck 检测——用最新文件 mtime 推断 run 是否真的在活动

**日期:** 2026-04-18
**触发:** V139 在 `report_phase` 里写了 `last_heartbeat`，但 phase 之间间隔可能很长（Phase 3 Critic Loop 可以跑 15+ 分钟没 phase 切换）。如果把 heartbeat 仅绑定到 phase 边界，就会把"agent 在长 phase 里深度思考"误判成"agent stuck"。反之，如果完全不检测，crash 或死循环就沉默失败。

---

## 方案：用"最新活动"复合信号，不依赖 agent 主动报告

### `_compute_last_activity(run_dir) -> float`

取以下信号的最新 mtime：
1. `.run-status.json` 里的 `phase_updated_at` / `last_heartbeat` / `started_at`（可解析 timestamp）
2. `.run-status.json` 文件本身的 mtime
3. `artifacts/` 下所有文件的 mtime
4. `log.txt` 的 mtime

只要 agent 写任何文件或产生 log output，last_activity 就更新——不需要 agent 显式报告。

### `list_runs` 返回增加两个字段

```python
{
    ...
    "last_activity_age_s": 42,
    "stuck": False,  # True 当 status=running 且 age > EVOSCIENTIST_STUCK_THRESHOLD (默认 900s)
}
```

阈值通过 env var 可配：`EVOSCIENTIST_STUCK_THRESHOLD=600 evoscientist runs list`。

### CLI 显示

`runs list` 对 stuck=True 的 run 把 status 列渲染成红色 `running ⚠ stuck`：
```
┃ Run            ┃ Status     ┃ Phase    ┃ ...
┃ fake-stuck…    ┃ running ⚠  ┃ Phase 3  ┃ ...
```

`runs watch` header 同样显示 `⚠ stuck for Xm`，"last activity" 时间戳取代原先的 `heartbeat`。

---

## 验证

造一个 30 分钟没活动、pid 还活着的 fake run：

```python
fake.mkdir(); (fake / 'artifacts').mkdir()
for p in [fake, fake / 'artifacts']:
    os.utime(p, (time.time() - 1800, time.time() - 1800))
(fake / '.run-status.json').write_text(json.dumps({
    'status': 'running', 'pid': os.getppid(), 'current_phase': 'Phase 3'
}))

>>> list_runs.invoke({'limit': 5})
[..., {'run_name': 'fake-stuck-test',
       'status': 'running',
       'stuck': True,
       'last_activity_age_s': 1800,
       ...}]

$ evoscientist runs list
┃ fake-stuc…  ┃ running ⚠  ┃ Phase 3  ┃ just now  ┃ ...
```

---

## 为什么复合信号 > last_heartbeat

| 方案 | 假阴性 | 假阳性 |
|------|--------|--------|
| 只看 `last_heartbeat`（phase 边界） | 长 phase 内部 stuck 不报警 | 无 |
| 只看 artifact mtime | 无 | agent 写完 artifact 就"看起来不动"（错误） |
| **复合 max（本方案）** | 几乎无（只要 agent 在做任何事） | 无 |

搭配 `_pid_alive` 的 crash 检测（已存在），现在能分辨三种失败模式：
- **crashed**: 进程没了 → status 自动重写为 `crashed`
- **stuck**: 进程在但 >15min 无文件输出 → flag `stuck=True`
- **running**: 正常

---

## 意义

V141 让 monitoring 能识别"silent failures"（agent 没死但不工作），这是 HITL 最需要的信号——supervisor 看到 stuck 就可以 inject_research_note "你在 Phase 3 卡了，请跳过 iteration N 直接进下一阶段"。
