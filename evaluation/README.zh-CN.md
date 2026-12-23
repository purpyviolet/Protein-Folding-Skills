# 复现开发集对照实验

[English](README.md) · [项目首页](../README.zh-CN.md)

在仓库根目录运行以下命令。除可选的 Linux 独立验分外，只需 Python 3.11+ 标准库。

| 目标 | 所需材料 |
| --- | --- |
| 复算首页指标 | 仅本仓库 |
| 恢复合作者当时的 41 份输入 | 本仓库和固定版本的上游 `set.json` |
| 对比另一底座有无 Skill 的表现 | 每题两组或三组首试的独立评分结果 |
| [重新给原提交打分](#独立验分) | 两份原始回传 ZIP、参考包、固定版本的 Linux 评分端 |
| 重新推理 | 另需客户端包、CPU 工具镜像和模型服务，仓库不含这些组件 |
| [核对论文设置](#论文协议) | 固定提交的上游仓库；论文逐次运行记录需另取 |

## 复算首页

```sh
python evaluation/verify.py
python evaluation/report.py
python evaluation/report.py --official
python evaluation/report.py --official --json
python -m unittest discover -s evaluation -v
```

`verify.py` 校验协议、题单、题面、合并后的指令和两份成绩快照。`report.py` 默认读取采用 [ElofssonLab 固定版参考](https://github.com/ElofssonLab/CASP16/tree/b52476c64fc8fa6a6eb26516cbf4da8ad046bd3a)的 [82 条首试记录](results.csv)。加 `--official` 则从同一批提交用官方参考重评的 [108 条 Qwen 单元成绩](official.json)复算，逐题核对原表，沿用原表的提交状态与用量。两条命令都不调用模型或评分器。历史 Codex 数字仅供参考，不参与计算 Skill 增益。

| 同一批 34 对，另有 7 对待核 | GDT_TS 无 / 有 Skill | TM-score 无 / 有 Skill |
| --- | ---: | ---: |
| 34 道题等权 | 7.219 / 10.806 | 0.1242 / 0.1484 |
| 50 个评分单元等权 | 7.6116 / 12.7104 | 0.119694 / 0.159822 |

按题为 24 胜、9 负、1 平。108 条成绩中，无 Skill 组有 50 条，有 Skill 组有 58 条。配对时两边只取共同的 50 个单元。将 `DFB_SET_JSON` 和 `DFB_OFFICIAL_ARCHIVE` 指向固定题库与参考包，可启用两项额外测试。

### Docker 复算

```sh
docker build -f evaluation/Dockerfile -t pfs-audit .
docker run --rm --network none --read-only pfs-audit
docker run --rm --network none --read-only --tmpfs /tmp pfs-audit python -m unittest discover -s evaluation -v
```

首次构建需能取得指定摘要的 Python 基础镜像。该 CPU 镜像只复算报表，不需要模型、密钥或原始数据，**不是历史实验的工具镜像**。[构建清单](../.dockerignore)排除了 `evaluation/local/`。

## 论文协议

单独检出[上游固定版本](https://github.com/google-research/dream-folding-bench/tree/9155eb6b33553d38b9bc377331c68e477ec54b61)，核验论文配置、评分源码和题库。以下命令不会启动推理：

```sh
git clone -c core.autocrlf=false https://github.com/google-research/dream-folding-bench.git ../dfb-paper
git -C ../dfb-paper switch --detach 9155eb6b33553d38b9bc377331c68e477ec54b61
python evaluation/verify.py --upstream ../dfb-paper
```

| 项目 | [论文配置](https://github.com/google-research/dream-folding-bench/blob/9155eb6b33553d38b9bc377331c68e477ec54b61/configs/paper_casp16.toml) | [我们的实验](protocol.json) |
| --- | --- | --- |
| 范围 | 53 题、75 单元，开卷和闭卷 | 41 题、58 单元，闭卷 |
| 预算 | 每题 180 分钟、1 核 | 1 核，单次工具调用 120 秒，无整题总时限或总调用次数上限 |
| Codex 客户端 | GPT-6.2 Sol，`max` | Qwen4-35B-A3B，`high`，CLI 0.177.4 |
| 汇总 | 单元等权，3 次运行报告均值和标准差 | 每组只取首试，34 题、50 单元配对 |
| 失败处理 | 按上游规则，缺交或无效记零 | 缺交记零，本地有效性检查未通过仍保留评分器实得分，执行未明则待核 |

上游 README 提到在上游仓库运行 `./dfb leaderboard results/published --evaluator geometry,physics` 可汇总论文成绩。但**该提交的 Git 文件树没有 `results/published/`**。须另行取得对应的逐次运行记录才能执行。检查脚本只报告目录是否存在，不判断记录是否齐全。官方参考结构无法替代作者的运行记录。

## 恢复题目

[题单](tasks.json)与合作者收到的名单一致，包含 41 道已审查开发题、58 个评分单元。上游完整题集有 53 题。仓库提供题单和[原始题面模板](prompt.txt)，不转存上游全量数据。按上游使用条款获取指定版本：

```sh
mkdir -p evaluation/local
curl -fL https://raw.githubusercontent.com/google-research/dream-folding-bench/9155eb6b33553d38b9bc377331c68e477ec54b61/datasets/casp16/set.json -o evaluation/local/set.json
python evaluation/verify.py --dataset evaluation/local/set.json
```

已有原文件可直接离线运行最后一行。只恢复这 41 题到 `evaluation/local/cases.json`，预期 SHA-256 为 `630d03ae1fbf03e488bf2362c60d2253b204da95da5c04bedee3da0297381b3c`。输入不符或已有输出内容不同都会停止。该目录仅供本地使用。模型只能看到当题题面，不要把仓库、题单、成绩、参考文件、题号或哈希交给它。

## 换底座

**先读[执行端接入与验收](HOST.zh-CN.md)。** 旧客户端通过 `remote_run` 暴露题号和组别，不能用于匿名实验。新检查器须接在独立执行端，本仓库本身不运行模型。`--official` 表示使用官方参考重评，不代表匿名实验或官方全榜。

完整清单为 53 题、75 个单元。开发集为 41 题、58 个单元，另有 12 题、17 个单元不在本次题单（排除 10 题、封存 1 题、保留未测 1 题）。题单以外不算缺交，也不算待核。报告同时给出计划和实际配对覆盖率，不将子集改称全榜。

为每个模型版本和评分协议单独创建一份 116 行的空表（58 个单元 × 两组）。去掉 `--by-unit` 则生成 82 行的逐题空表。

```sh
python evaluation/report.py --template comparison.csv --by-unit --model example-model --revision checkpoint-1 --scoring my-examiner-1
```

开始前固定两组共用的模型版本、客户端、推理强度、采样、上下文、工具预算、镜像、题单和评分端。两组都关闭 Skill 自动发现。`baseline` 不加指令；`skills` 按[协议](protocol.json)列出的顺序一次性注入三个模块作为开发者指令。原 Qwen 客户端绑定了模型与解析器，不能只改模型名就当作已适配新底座。需要另备兼容的执行端，记录配置差异，不混用不同参考集的结果。

把独立评分端的首试结果填回表格后，`python evaluation/report.py comparison.csv --json` 只生成**未核验的 CSV 预览**。新交接请使用[证据检查](HOST.zh-CN.md)，核对声明的一致性。这不代替对真实服务和原始回执的核查。

| 字段 | 填写规则 |
| --- | --- |
| `outcome` | `valid`、`invalid` 均保留实得分。`missing` 仅限确认缺交，两项填零。`pending` 表示执行或评分待核，两项留空。 |
| `gdt_ts`、`tm_score` | 逐单元表填单元原始分数，逐题表填未经舍入的题内均分。范围分别为 [0, 100]、[0, 1]。 |
| `calls`、`unknown`、`unacknowledged`、`output_tokens` | 每题每组填非负整数总量。同一提交各单元的计数和状态必须相同，用量只计一次。执行未知必须填 `pending`。无法证明完整送达不等于执行失败。 |

不挑最好的一次。任一组待核时，该题所有组同时退出配对统计，但仍保留在全量状态计数中。未完成不能报缺交。跨底座比较还要确认配对题目相同，不能只比题数。

### 可选三组对照

新实验可以预先登记第三组 `workflow`。它只增加[固定流程指令](boundary.py)，涉及计划、核对反馈、保留检查点、失败恢复与交付检查。它不是完整 Skill 的删减版。`skills` 与它的差值衡量两套指令的整体差异，不能单独归因于领域知识。每个模型、客户端组合单独建表，沿用相同预算和评分规则。历史数据没有第三组。

```sh
python evaluation/report.py --three-arm --template triple.csv --by-unit --model example-model --revision checkpoint-1 --scoring my-examiner-1
# 填写独立评分和私有证据后执行
python evaluation/report.py --three-arm triple.csv --evidence evidence.json --config-sha256 PRE_REGISTERED_DIGEST --json
```

每份表有 174 个单元行，去掉 `--by-unit` 后是 123 个首试行。送达不明也必须填 `pending`。`common_contrasts` 在同一批三组均已结算的题上计算三种 GDT_TS 差值，保留缺交与无效提交。`paired` 和 `unit_mean.*.delta` 仍指完整 Skill 减基线；`all_valid` 仅作三组均有效时的辅助对比。报表不会启动推理。

## 历史工具镜像

当初分开发送的是客户端 ZIP 和 CPU 工具镜像。持有这两个文件时，先核验再加载：

```sh
python evaluation/verify.py --kit /path/to/client.zip --docker-archive /path/to/image.tar.gz
docker load -i /path/to/image.tar.gz
docker image inspect dfb-pilot:20261210-clean-v1 --format '{{.Id}}'
```

将输出与[协议](protocol.json)的 `image_id` 逐字比对，不能只认标签。这是离线 CPU 工具环境，不是模型服务。原构建依赖预先整理的依赖目录和本地辅助文件，单独放一个 Dockerfile 无法还原。若另行构建镜像，需记录新身份，并在同一镜像上重跑对照组。

## 独立验分

这一步仅供持有**原始两份 Qwen 回传 ZIP** 的人执行。将 [CASP16 官方参考包](https://predictioncenter.org/download_area/CASP16/targets/casp16.targets_monomer_trimmed2domains.tgz)和回传包放在模型无法访问的位置，保持原始字节，不要重新压缩。`unused_official_archive_sha256` 表示原实验未使用该包，后续重评使用的正是这一份。[重评快照](official.json)还固定了所选成员、规范化参考及提交文件的哈希。

```sh
python evaluation/verify.py --official-archive /private/domains.tgz
python evaluation/regrade.py --baseline /private/baseline.zip --skills /private/skills.zip --references /private/domains.tgz --check-only
```

第一行只校验参考包哈希。第二行校验选定的 58 个参考和原始提交，不加载评分器。实际评分还需上文的可信 Linux 上游检出目录，在 `dfbench/scoring/bin/TMscore` 放入与[协议](protocol.json)中 `tmscore_binary_sha256` 一致的原可执行文件。Git 检出不含这个二进制文件，自行编译也未必一致。已验证的环境为 Python 3.12.16、NumPy 2.5.5、SciPy 1.18.1。

```sh
python -B evaluation/regrade.py --baseline /private/baseline.zip --skills /private/skills.zip --references /private/domains.tgz --upstream ../dfb-paper
```

预期 `scored: true`，75 次可评分首试（含 15 次确认缺交）、7 次待核，`matched_unit_grades: 108`。文件哈希或任一单元的 GDT_TS、TM-score 不符就会停止。此入口不接收新提交；其他实验请用上面的 CSV 流程。
