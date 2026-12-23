# 新底座实验：执行端接入与验收

[English](HOST.md) · [复现指南](README.zh-CN.md)

仓库提供冻结指令、离线检查器和报表，不提供推理服务、容器执行器或独立评分器。**不要直接使用旧客户端 ZIP 开始新实验。** 旧包在正常、非零退出和长工具回执中暴露了运行名。换底座、换参考或复算历史分数都不能消除这种影响。

## 交接第一步

在仓库根目录用 Python 3.11+ 执行。无需模型、密钥、网络或 GPU。

```sh
python evaluation/verify.py
python -m unittest discover -s evaluation -v
python evaluation/report.py --official
```

预期看到历史开发集 34/41 对、50/75 个评分单元、7 对待核、`historical_nonanonymous`。没有外部文件时两项测试跳过。测试中的模型消息、分数和回执为合成数据。它们不表示任何真实服务已适配。

| CASP16 覆盖 | 题数 | 评分单元 |
|---|---:|---:|
| 完整清单 | 53 | 75 |
| 纳入本仓库开发集 | 41 | 58 |
| 项目排除 | 10 | 13 |
| 封存留出 | 1 | 2 |
| 历史队列保留未测 | 1 | 2 |

本工具只接收 41 题开发集。其他项不补零、不计缺交、不加入推理队列。开发时用过本集合的反馈，不是未见测试。不要把不同版本、不同覆盖范围或不同客户端的运行拼成同一次评测。

## 请求边界

每个模型先在真实客户端用**非生物夹具和模拟服务**做一次端到端测试。`test_boundary.py` 覆盖三类 JSON 消息形状，不启动任何 SDK。客户端若无法提供序列化后的最终请求，或服务端隐藏历史与工具，不称为已核验匿名实验。

以下仅为离线示例，在 `evaluation/` 目录内运行。执行端只把 `receipt()` 返回的字符串交给客户端，保留原始回执供审计。

```python
from boundary import Boundary, canonical

fixed = {"model": "fixture", "store": False}
question = "Return the fixture result."
guard = Boundary("baseline", prompt=question, private=["private-job-canary"], fixed=fixed)
turns = [{"role": "user", "content": question}]
guard.check(canonical(dict(fixed, messages=turns)).encode())
original = {"type": "executor_result", "execution_is_replay": False,
            "result": {"returncode": 0, "stdout": "OK", "stderr": "",
                       "remote_run": "private-job-canary"}}
public = guard.receipt(original)
turns.append({"role": "tool", "content": public})
wire = guard.check(canonical(dict(fixed, messages=turns)).encode())
assert b"private-job-canary" not in wire
```

1. 每次首试新建 `Boundary`，用随机 `guard.session` 命名空工作目录。`private` 填入本次私有运行名、绝对路径和哨兵。题单、成绩、参考、其他会话和日志只放在考官端。禁用自动发现、跨会话记忆和额外工具。
2. 预先固定 `fixed` 为不含 `input` / `messages` 的完整顶层对象，不得从待审请求照抄。两组只相差指令；有 Skill 组在顶层 `instructions` 或 `system` 中恰好一次提供 `verify_skills(snapshot()[0])` 的返回文本。两函数来自 `verify.py`。不支持会话内额外开发者指令。
3. 每次已完成调用只投影 `stdout`、`stderr`、`returncode` 和随机 ID。私有端保存 `guard.links`（公开回执摘要到原回执摘要）和 `guard.requests`（已检查请求摘要），另行核对实际发送字节和完成响应。`check()` 通过不等于送达。严禁把内部异常、审计摘要或目录名作为错误提示传给模型。
4. 在所有客户端改写和长回执还原后、发送前调用 `check(raw_bytes)`，只允许发送原样返回的字节。检查器要求无状态、完整追加历史、原题和按序逐字一致的工具回执。不支持截断、历史替换、自动压缩或隐式服务端会话。异常后停止本次首试并记 `pending`。不得跳过检查重试。
5. 这是文本与结构检查，不检查 HTTP 头、服务端提示、隐藏编码或模型预训练记忆。另查客户端工具权限、目录挂载、实际请求与响应。换客户端或模型版本后重新做夹具检查。不要在日志中记录密钥或公开原始推理文本。

## 配置与回传

每个模型单独登记 `config.json`，包含以下全部字段，值均为非空字符串，记录实际版本与限制。闭源服务不能固定快照时说明别名、观察时间与不可控项；不同服务的推理强度不默认等价。用 `python evaluation/evidence.py config.json` 计算配置摘要，在采集前单独存档。

```json
{
  "model": "fixture", "revision": "r1", "scoring": "mock-1",
  "client": "mock-client-1", "effort": "fixed", "sampling": "deterministic",
  "context": "fixture-only", "budget": "one mock call", "tool_image": "mock",
  "examiner": "mock-1", "references": "none", "host_revision": "mock-host-1"
}
```

按[换底座](README.zh-CN.md#换底座)生成 CSV，另备私有 `evidence.json`。顶层仅有 `config`（上面的对象）、`csv_sha256`（最终 CSV 原始字节摘要）、`attempts`（82 条首试，即使逐单元 CSV 有 116 行）。可执行样例见 [test_evidence.py](test_evidence.py)。每条记录要求：

| 字段 | 来源 |
|---|---|
| `task`, `arm`, `attempt`, `outcome` | 同 CSV，首试整数 `1`。`session` 为每次唯一的 32 位小写十六进制串。 |
| `config_sha256`, `cases_sha256`, `instructions_sha256` | 预登记摘要、固定协议的输入摘要、固定指令摘要（无 Skill 为 JSON `null`）。 |
| `boundary_ok`, `requests`, `delivered` | 非待核时为 `true`、已检查的实际请求数、完成传输核验的工具调用数。须全送达；任一执行未知或证据不全均待核，两项分数留空。 |
| `journal_sha256`, `examiner_sha256` | 非待核时填写私有传输日志和独立评分回执的真实 SHA-256。 |
| `submission_sha256`, `examined_sha256`, `checks` | 已交时提交与独立验收文件摘要相同。`checks` 至少有 `sequence`、`atom_set`、`format` 三个布尔项。全部通过才是 `valid`。禁止用 Skill 的 `PASS` 填写。 |
| `absent_confirmed` | 仅确认缺交时为 `true`，不填提交摘要或检查结果。不得将队列未启动或工具未知当作缺交。 |

```sh
python evaluation/report.py comparison.csv --evidence evidence.json --config-sha256 PRE_REGISTERED_DIGEST --json
```

`declarations_only` 表示声明与表格一致，**不是**对服务端、文件内容或原始日志的独立认证。摘要不等于签名。原始记录由独立验收方留存复查；只提供 CSV 会标记 `unverified_external_csv`。旧实验沿用历史规则，不追填证据。
