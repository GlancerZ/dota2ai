# Rorqual · Linux / Slurm 离线采样

这一目录保留独立的资源测量和早期补刀训练工具。六英雄十分钟自博弈的现行入口在 [HL08](../dota-mid-hl08/README.md)，依赖 macOS 游戏副本。这里的 Slurm 作业不会调用 HL08。

## 资源与文件

[提交脚本](submit) 为每局分配一个任务，每任务可使用 1、2 或 3 核，每核申请 4,000 MiB。脚本按单节点最多 192 核进行预算。下表只给出请求量，实际调度、单局速度和节点限制取决于集群。

| 每局 CPU | 每局内存预算 | 192 核下的并发上限 |
| --- | --- | --- |
| 1 核 | 4,000 MiB | 192 |
| 2 核 | 8,000 MiB | 96 |
| 3 核 | 12,000 MiB | 64 |

安装、日志和结果默认使用 `$SCRATCH/dota-rl`。作业脚本在 `$SLURM_TMPDIR` 创建临时目录，使用 [预读清单](read_index.py) 和 [预热脚本](prefetch.py) 控制重复读取。`DRL_IO=auto` 在申请至少 48 核时选择节点本地存储，另可配置 `shared` 或 `local`。节点本地模式另外申请临时空间。

## 使用顺序

- [安装脚本](install.sh) 用于 Linux 环境，需要自己有权使用的游戏文件和 Steam 账号。仅在私有交互式终端执行，认证与二维码留在该终端。若已有环境，可使用 `./submit status` 检查。
- 实际使用 Slurm 前请在自己的环境设置 `DRL_ACCOUNT`。仓库没有预设计费项目。`./submit plan 64 3` 调用 `sbatch --test-only` 试算资源，需要能访问调度器。
- `./submit pilot` 会提交实际作业，按每局 1、2、3 核依次测试。`./submit lane 4` 为早期对线任务。`./submit stats JOB_ID` 汇总对应作业记录。
- `job.sh`、`isolated.sh` 和 `worker.py` 负责作业分发、隔离环境与进程统计。依赖 Linux、Slurm、环境中的 Python 和 NumPy、可用的隔离工具及游戏安装。切换站点前请核对这些依赖和本地资源限制。

仓库根目录的 `python -B tools/check.py` 会运行资源配置、Lua 行为、延迟和 PPO 单元测试。它不连接集群，也不会下载游戏。
