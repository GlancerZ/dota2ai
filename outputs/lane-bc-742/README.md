# 职业回放与行为克隆

这是早期 7.42 实验的独立工具链。每条样本使用玩家观测，标签取之后第 8 至 11 个游戏 tick 的指令。网络学习移动、攻击可见敌方线上小兵、显式停止或保持、无新指令四类行为。小兵目标和移动方向有单独的预测项，未来 1.5 秒内正补数是否上升作为辅助标签。

[模型](model.py) 由实体 Transformer 和 Mamba 组成，共 49,976 个参数。它没有直接控制 HL08 的压制和控符决策。历史提取覆盖 409 场比赛的前三分钟、所有分路，不能当成 409 局完整中单 1v1。

## 只分析已有回放

从仓库根目录执行。解析器在本机读取文件。可选的 `--out` 以独占创建模式保存坐标和神符记录，已有同名文件时拒绝覆盖。

```bash
source .venv/bin/activate
python -m pip install -r outputs/lane-bc-742/requirements.txt
python -B tools/audit_demo.py path/to/match.dem
```

## 构建训练输入

以下是独立的离线实验流程，需要自备兼容版本的十人比赛及元数据。示例中的数字请换成真实比赛 ID。每份 `123.dem` 都需要同目录的 `123.json`，至少包含 `{"match_id": 123, "league": {"name": "local"}}`。解析器要求至少 5,400 个号角后的 tick，单挑演示不能满足十人数据要求。

1. 从本目录执行 `python -B align.py /path/to/123.dem /path/to/456.dem`。输出位于 `data/`，包含压缩轨迹和元数据。
2. 按整场比赛划分数据。在本目录建立 `splits.json`，格式如 `{"123": "train", "456": "validation"}`。实际评估需要更多独立场次。
3. 执行 `python -B prepare.py`，按场生成 `cache/`。该步骤校验源文件摘要和样本覆盖率。
4. 只有需要启动离线拟合时才运行 `python -B run_v2.py --from-scratch --epochs 1`。省略 `--from-scratch` 会读取自己提供的 `initial/lane-mamba.pt`。该入口会把所选数据载入内存，先用小规模分组验证。
5. [Lua 导出](export_policy.py) 另需与权重对应的 `calibration.json`。历史 [全量拟合脚本](fit_all.py) 依赖先前的起点、校准和批次顺序，不用于独立留出评估。

原始比赛、私人信息、缓存、旧的 PyTorch 权重和逐帧标签不随仓库分发。
