# 复现开发集对照实验

[English](README.md) · [项目首页](../README.zh-CN.md)

在仓库根目录运行以下命令。只需 Python 3.11+，不依赖第三方 Python 包。

| 目标 | 所需材料 |
| --- | --- |
| 复算首页指标 | 仅本仓库 |
| 恢复合作者当时的 41 份输入 | 本仓库和固定版本的上游 `set.json` |
| 对比另一底座有无 Skill 的表现 | 每题两组首试的独立评分结果 |
| 重新推理或给结构打分 | 另需模型、执行端和独立评分端，仓库未打包这些组件 |

## 复算首页

```sh
python evaluation/verify.py
python evaluation/report.py
python evaluation/report.py --json
python -m unittest discover -s evaluation -v
```

`verify.py` 校验协议、题单、题面模板、三份 Skill 合并后的指令和成绩文件。`report.py` 从 [82 条逐题记录](results.csv)重新计算均值，预期为 34 对（50 个评分单元）、7 对待核，GDT_TS 为 7.219 和 10.806，24 胜、9 负、1 平。这里复算统计结果，不重新给结构打分。设置环境变量 `DFB_SET_JSON` 指向固定题库，可额外测试完整恢复流程。

## 恢复题目

[题单](tasks.json)与合作者收到的名单一致，包含 41 道已审查开发题、58 个评分单元。上游完整题集有 53 题。仓库提供题单和[原始题面模板](prompt.txt)，不转存上游全量数据。按上游使用条款获取指定版本：

```sh
mkdir -p evaluation/local
curl -fL https://raw.githubusercontent.com/google-research/dream-folding-bench/9155eb6b33553d38b9bc377331c68e477ec54b61/datasets/casp16/set.json -o evaluation/local/set.json
python evaluation/verify.py --dataset evaluation/local/set.json
```

已有原文件可直接离线运行最后一行。只恢复这 41 题到 `evaluation/local/cases.json`，预期 SHA-256 为 `630d03ae1fbf03e488bf2362c60d2253b204da95da5c04bedee3da0297381b3c`。输入不符或已有输出内容不同都会停止。该目录仅供本地使用。模型只能看到当题题面，不要把仓库、题单、成绩、参考文件、题号或哈希交给它。

## 换底座

为每个模型版本和评分协议单独创建一份 82 行的空表：

```sh
python evaluation/report.py --template comparison.csv --model example-model --revision checkpoint-1 --scoring my-examiner-1
```

开始前固定两组共用的模型版本、客户端、推理强度、采样、上下文、工具预算、镜像、题单和评分端。两组都关闭 Skill 自动发现。`baseline` 不加指令；`skills` 按[协议](protocol.json)列出的顺序一次性注入三个模块作为开发者指令。原 Qwen 客户端绑定了模型与解析器，不能只改模型名就当作已适配新底座。需要另备兼容的执行端，记录配置差异，不混用不同参考集的结果。

把独立评分端的首试结果填回表格后，运行 `python evaluation/report.py comparison.csv --json`。工具核对表中声明的身份和记录完整性，不代替对外部服务或执行回执的核查。

| 字段 | 填写规则 |
| --- | --- |
| `outcome` | `valid`、`invalid` 均保留实得分。`missing` 仅限确认缺交，两项填零。`pending` 表示执行或评分待核，两项留空。 |
| `gdt_ts`、`tm_score` | 分别在 [0, 100]、[0, 1] 范围内，先按题内各单元取均值，不提前舍入；各题等权。 |
| `calls`、`unknown`、`unacknowledged`、`output_tokens` | 非负整数。工具执行状态未知必须填 `pending`。无法证明完整送达不等于执行失败。 |

不挑最好的一次。任一组待核时，两边同时退出配对统计，但仍保留在全量状态计数中。未完成不能报缺交。跨底座比较还要确认配对题目相同，不能只比题数。

## Docker 与评分来源

当初分开发送的是客户端 ZIP 和 CPU 工具镜像。持有这两个文件时，先核验再加载：

```sh
python evaluation/verify.py --kit /path/to/client.zip --docker-archive /path/to/image.tar.gz
docker load -i /path/to/image.tar.gz
docker image inspect dfb-pilot:20261210-clean-v1 --format '{{.Id}}'
```

将输出与[协议](protocol.json)的 `image_id` 逐字比对，不能只认标签。这是离线 CPU 工具环境，不是模型服务。原构建依赖预先整理的依赖目录和本地辅助文件，单独放一个 Dockerfile 无法还原。若另行构建镜像，需记录新身份，并在同一镜像上重跑对照组。

**注意两套参考数据。** 首页结果使用 [ElofssonLab 固定版本](https://github.com/ElofssonLab/CASP16/tree/b52476c64fc8fa6a6eb26516cbf4da8ad046bd3a)，评分协议为 `elofsson-development-batch-v3`。[CASP16 官方 domain 参考包](https://predictioncenter.org/download_area/CASP16/targets/casp16.targets_monomer_trimmed2domains.tgz)也已通过原先固定的 SHA-256 校验。`python evaluation/verify.py --official-archive /path/to/archive.tgz` 只校验文件，不解压。改用官方参考重评应另列结果，不覆盖旧表。
