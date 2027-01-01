# 中路一对一练习脚本

六名英雄共用同一个判断程序。每个电脑席位只操纵自己的英雄，具有独立的观察记忆和动作队列。普通决策每 4 个游戏 tick 进行一次，提交的移动、普攻和技能至少等待 8 tick。每场起点是号角。练习时长见本包的 spec.json，到时停止下新指令，已经开始的动作可能继续。脚本不负责结束房间。

本包供自行管理的本地 Dota 2 自定义中路一对一练习环境使用。只包含 Lua 脚本、参数、校验清单和本说明。需要已有的 Dota 2 游戏文件和支持 [Bot Scripting API](https://docs.moddota.com/lua_bots/) 的练习主机。无需运行 Python 模型服务。没有修改 Steam 安装、替你启动客户端或改变游戏账号。请只在私人练习房使用。

## 接到自己的练习房

1. 在自己管理的测试用 addon 副本中工作。将本包的 scripts/vscripts/bots 作为该 addon 的电脑脚本目录。如果已有同名文件，先备份并合并。保持每队一个席位，在房间里加入一个电脑，给它中路位置。由房主负责创建队伍、玩家和比赛。
2. 默认优先选风行者。要换英雄，将 drafts 里对应的一份 Lua 文件作为 scripts/vscripts/bots/hero_selection.lua。选人文件只尝试为本队唯一的电脑选人。已占用的英雄可能触发后备选项。如果房主已经直接指定英雄并成功载入，控制器按实际英雄名加载参数。
3. 风行者、虚无之灵、影魔、帕克和灰烬之灵使用 bot_generic.lua。使用龙骑士时还需要把 mid_practice_dragon.lua 放在房主的 scripts/vscripts 目录，载入一次，并在已有 Activate 函数中调用注册函数。原来创建队伍、设置玩家、启用电脑和刷兵的逻辑继续保留。注册器只给游戏判定为电脑的龙骑士发送命令。没有这个模块时不要选龙骑士。
4. 进入私有房间后先检查电脑会买装备、走到中路并攻击小兵。购物回调成功并不能单独证明走位生效。两个同英雄席位、非 1v1 队伍、加载到对局中途都不在这套验证范围内。

主机接入示意如下，已有的 Activate 只能保留一份。

~~~lua
require("mid_practice_dragon")

function Activate()
    -- Keep the existing private room setup here.
    GameRules:GetGameModeEntity():SetBotThinkingEnabled(true)
    HL05RegisterDragon()
end
~~~

## 文件和验证边界

- spec.json 记录时长、首选英雄和文件摘要。profile.json 是生成时使用的共享参数与分英雄参数。修改这个 JSON 不会热更新已生成的 Lua。
- drafts 中 windrunner 是风行者，void_spirit 是虚无之灵，nevermore 是影魔，puck 是帕克，ember_spirit 是灰烬之灵，dragon_knight 是龙骑士。
- 多份 Lua 中有重复代码，因为房主、电脑和商店回调分别处在独立的 Lua 环境。它们来自同一份策略源与同一组参数。
- 房主适配层只使用龙骑士自身和本方可见的局部单位。它缺少完整的飞行弹道列表。评估分数来自私有训练环境，不能据此推断真人对局结果。
- 测试在 7031 独立服务器内进行。测试器负责选人、放置电脑和驱动开局，并把房主模块直接加载到局内。单独的选人备选文件和上面的主机接入示意仅做 Lua 语法检查。未在真人自建房、其他游戏版本或公开模式验证。具体成绩与时长见同目录的验证说明。
