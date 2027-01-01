# HL08 · 六英雄中路自博弈

[项目首页](../../README.md) · [本地实测的配置指纹](../../docs/hl08/reference.json) · [历史对照成绩](../../docs/hl08/evaluation.csv)

## 从观察到执行

1. [HL05](../dota-mid-hl05/ARCHITECTURE.md) 根据视野、血量变化、攻击前摇、弹道和防御塔威胁挑选候选动作。[trio93](../dota-mid-hl05/profiles/trio93.json) 记录了启用的参数和对应的 [Lua 评分代码](../dota-mid-hl05/policies/build_trio93.lua)。[出手时机实验](../dota-mid-hl05/CHOICE.md) 说明了如何训练评分表。
2. [HL06 预测器](../dota-mid-hl06/train6.py) 接受 4 × 22 个观测特征，估计未来 8 秒的失血、己方补刀、对英雄伤害和对方补刀。HL08 固定使用 [2,660 个参数](../dota-mid-hl06/temporal.json)。
3. [HL07 决策网络](../dota-mid-hl07/network.py) 把 32 个输入送入 24 个隐藏单元和 5 个二元输出，共 917 个参数。五项选择为压制或发育、出发争符、插假眼、插真眼和反眼。[Lua](../dota-mid-hl07/options.lua) 只在规则产生候选项时调用对应输出。商店、技能和补刀执行仍受规则约束。
4. 每 4 个游戏 tick 决策一次，状态相关的指令至少延迟 8 tick。战斗结果由服务器赛后核对。[奖励](reward8.py) 结合经济、经验、正反补、血蓝、死亡、伤害、神符和视野。各项决策的观察窗口为 7、24、22、22、12 秒，超出对局时长的样本舍弃。
5. [PPO](optim8.py) 每批最多尝试 17 步，按各项 KL 约束筛选。动作样本太少或只有一种选择时跳过该项的直接梯度。训练只更新决策网络，预测器和启发式评分表保持不变。

## 赛程和恢复

[赛程生成器](plan8.py) 规划 375 批，每批 80 局，每局 600 个游戏秒，含 16 局同英雄镜像。从第 3 批起，60 局同版本自博弈、20 局对战[冻结的历史版本](pool8.py)，仅当前策略的决策样本参与训练。另有 40 轮各 60 局固定对照，按阵营交换策略，评估对手始终是起点 `ck0000`。

[训练入口](train8.py) 默认在本机使用四个独立槽位，游戏绑定 `127.0.0.1`，启用 LAN 并关闭 GC。仅用于私人离线环境。当前配置与 Dota 2 构建号 **7031** 绑定。安装版本不同须先检查 Bot API、Lua 脚本和库存规则，不能直接沿用这个版本的实验结论。

[记录模块](journal8.py) 按局写入 `work/scratch/hl8/pending/`。每批写好并核对检查点、压缩成绩和训练报告，才删除这批决策样本。崩溃后按对局编号、输入权重和对手摘要恢复。剩余空间低于 5.5 GiB 时暂停开局，恢复到 6.25 GiB 后继续，低于 4 GiB 时中止在途局。这些阈值不包含第一次安装或复制游戏所需空间。

## 本地启动

从项目根目录开始，先完成[安装和离线检查](../../README.md)。每条命令都使用该仓库的虚拟环境。不要使用 `python -O`，程序依赖断言核对对局和模型。macOS 游戏副本使用 APFS 文件克隆，需要与游戏安装位于支持克隆的同一文件系统。只读引用原安装的 VPK 文件。

```bash
source .venv/bin/activate
python -B outputs/dota-mid-hl05/stage.py 4
python -B outputs/dota-mid-hl08/control8.py status
```

`stage.py` 只在首次运行时执行，遇到已有槽位会拒绝覆盖。默认读取 Steam 库的 `dota 2 beta/game` 目录，其他路径可设置 `DOTA_GAME` 指向该目录。用于训练的游戏脚本只写到仓库下的 `work/scratch/`。安装游戏更新前先停止所有使用副本的对局。

**以下命令会实际启动长时间自博弈。** 当前 macOS 登录会话中的 `launchctl` 负责启动和恢复，进程不会在下次登录时自动启动。

```bash
python -B outputs/dota-mid-hl08/control8.py start
```

`control8.py` 支持 `status`、`pause`、`resume` 和 `stop`。暂停和停止都会等待在途对局结算。运行状态在本目录的 `进度.md`，诊断日志在 `work/scratch/hl8/train.err`。新克隆从 `a03` 初始化，历史基准 `a01`、`a02` 用于启动对手池。修改训练逻辑后请使用新的实验目录，避免混入旧的 `run.json` 和历史成绩。

## 单局演示与复盘

`python -B tools/solo.py check` 只组装两份策略并编译 Lua，默认使用 `a03` 对 `a02`。可用 `--radiant ck0042 --dire ck0038` 指定本地已经保存并通过摘要校验的检查点。

以下为可选的实机演示。确认训练已经停止并准备了至少一个槽位后运行。`play` 会在本地开一局影魔镜像，保存 DotaTV 原生回放和校验后的成绩，没有 PPO 更新。同名演示目录存在时会拒绝覆盖。

```bash
python -B outputs/dota-mid-hl08/control8.py stop
python -B outputs/dota-mid-hl08/control8.py status
python -B tools/solo.py play
```

结果保存在 `work/scratch/exhibitions/sf_a03_a02/export/`。已有回放可以直接使用[解析工具](../../tools/audit_demo.py)，无需打开客户端。解析依赖另见[回放说明](../lane-bc-742/README.md)。

## 复现实验的边界

离线检查在临时目录构建合成对局，核对权重、对手池、Lua 编译、策略数值和检查点事务。`test8.py` 另需六局实机探针产生的日志，默认离线检查不调用它。HL05 至 HL07 还包含一些历史拟合与复盘脚本，依赖研究期间的原始对局、命名策略或留出数据。公开包提供运行 HL08 所需的输入，未包含重建每次旧实验所需的所有中间产物。
