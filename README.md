# Dota 2 AI

这个项目用 Dota 2 本地专用服务器训练中路 1v1 对练机器人。当前版本 **HL08** 支持风行者、虚无之灵、影魔、帕克、灰烬之灵和龙骑士。两边分别观察自己可见的局面，共享一套策略代码，也可以加载不同版本的权重互相对战。

[训练和复盘指南](outputs/dota-mid-hl08/README.md) · [启发式评分](outputs/dota-mid-hl05/ARCHITECTURE.md) · [固定对手评估](docs/hl08/evaluation.csv) · [早期 V3 规划](docs/plan-v3/README.md)

## 先运行离线检查

在仓库根目录执行。已测试环境为 macOS、CPython 3.11。安装依赖后，检查过程无需 Steam、游戏文件、集群账号或历史训练样本。

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -B tools/check.py
```

检查会编译 Lua，比较 PyTorch 和 Lua 的预测结果，验证镜像选人、商店库存、反应延迟和对手轮换。PPO 测试用临时目录中的合成数据检查一次更新、检查点写入与清理。不会启动游戏、提交作业或更改本地训练进度。

## 代码导览

`outputs/` 保留实验时期的相对目录，多个版本共享同一套运行组件。

| 目录 | 用途 |
| --- | --- |
| [HL05](outputs/dota-mid-hl05/) | 隔离游戏目录、执行 Lua 指令、出手时机评分、走位和技能、对局日志与本地练习房接口 |
| [HL06](outputs/dota-mid-hl06/) | 用 4 个可见局面快照预测后续 8 秒的结果，连接购买、控符和视野动作 |
| [HL07](outputs/dota-mid-hl07/) | 共享五项决策、动作概率、眼的库存规则和起始权重 |
| [HL08](outputs/dota-mid-hl08/) | 10 分钟局、镜像对战、PPO、历史对手池、固定对照、断点恢复和磁盘保护 |
| [回放与模仿学习](outputs/lane-bc-742/README.md) | 早期职业回放解析、动作对齐、实体 Transformer + Mamba、Lua 导出 |
| [Rorqual](outputs/dota-rl/README.md) | 独立的 Linux / Slurm 采样与性能实验，含资源分配、数据预读和早期对线训练 |
| [工具](tools/) | 离线检查、影魔镜像演示、原生 DEM 回放解析 |

## 当前训练进展

本地历史实验收集了 3,430 局训练对局。42 次整批更新用了 3,360 局，余下 70 局尚未更新。另有 240 局固定对手评估。三万局是完整赛程的目标。

对固定起点的四轮评估中，第 38 轮综合分最高。该轮 60 局里，当前策略平均五分钟 **21.35 正补、5.12 反补**，十分钟经济差 **+242.75**、经验差 **+255.63**。每轮对照只覆盖一个起始版本，这些数据不能衡量真人对线水平。详见[各轮指标](docs/hl08/evaluation.csv)。

公开代码带有运行所需的启发式评分表、冻结的预测器和三份小型初始策略。新训练从 HL07 的 `a03` 开始。HL08 后续检查点、未提交样本、原始日志、比赛录像、游戏资源和账号配置留在本机。

## 早期设计

[完整规划](docs/plan-v3/README.md) · [409 场比赛分组](docs/plan-v3/match-split.csv) · [128 局评测设计](docs/plan-v3/trial-design.csv) · [早期基线](docs/plan-v3/audit.json)

这些文档保留了从走到线上、补刀到多人协作的原始设想。当前实机训练范围是六英雄中路 1v1。真人对练效果和完整 5v5 能力仍待验证。
