# When should a new file replace a checkpoint?

[中文说明](#中文说明) · [Project](../../README.md) · [Replay code](replay.py)

Run from the repository root with Python 3.11+. This example uses temporary files and the project's [receipt checker](../../evaluation/boundary.py). It makes no network requests and runs no model.

```sh
python examples/receipt-replay/replay.py
```

Each scenario starts with a CSV containing `items,total` and `2,8`. The requested update is `3,12` with the same header. The first candidate changes `total` to `amount`. The validator checks both the header and the values.

```text
Synthetic CSV replay | SHA-256 prefixes | no model
rejected   step=1 exit=1 receipt=seen    keep    02ced1112052 -> 02ced1112052
recovered  step=1 exit=1 receipt=seen    keep    02ced1112052 -> 02ced1112052
recovered  step=2 exit=0 receipt=seen    replace 02ced1112052 -> 0764fb66b45a
pending    step=1 exit=0 receipt=unknown pending 02ced1112052 -> 02ced1112052
```

| Scenario | Evidence | Decision |
|---|---|---|
| `rejected` | The checker reports a mismatched CSV. | Keep the previous bytes. |
| `recovered` | The correction passes and the next synthetic request contains its receipt. | Replace the file exactly once. |
| `pending` | Validation passes but no follow-up request is available. | Stop. Preserve the checkpoint and leave delivery unresolved. |

`seen` means the local checker found the exact receipt in a **simulated request**. This tests the example's checkpoint policy, not a client's delivery or a model's behavior. See [host checks](../../evaluation/HOST.md) for the difference between synthetic and live evidence.

## 中文说明

在仓库根目录运行 `python examples/receipt-replay/replay.py`。示例用临时文件和仓库现有的[回执检查器](../../evaluation/boundary.py)，无需联网或调用模型。

原文件表头为 `items,total`，数据为 `2,8`。目标是把数据更新为 `3,12`，保留原表头。每组都从原文件开始，上方输出最后两列为替换前后的 SHA-256 前缀。

| 场景 | 发生了什么 | 处理结果 |
|---|---|---|
| `rejected` | 新文件把 `total` 写成了 `amount`，校验失败 | 保留原文件 |
| `recovered` | 首次校验失败，修正后通过，下一条模拟请求中能找到完整回执 | 只替换一次 |
| `pending` | 校验通过，但没有后续请求可供核对 | 停止更新，保留原文件，送达状态待核 |

`seen` 表示检查器在**模拟请求**中找到了对应回执。此处演示文件替换规则，真实客户端的送达证据另见[执行端验收](../../evaluation/HOST.zh-CN.md)。

## Tests / 测试

```sh
python -m unittest discover -s examples/receipt-replay -v
```
