# 04 · 迷雾下的星际｜先检查谁看得见什么

本集要检验在迷雾、频率与延迟约束下能否根据新情报改变计划。第一步是检查离线回放会泄漏什么。[Blizzard 官方 s2protocol](https://github.com/Blizzard/s2protocol/tree/45b18b873be0e1c7b5a1b72578f7cabdac0f0dbd) 提供跨版本解码器及六份测试回放。逐一按文件头的版本解码，保留摘要和事件数。未分发原回放。

| 六份文件合计 | 数量 |
|---|---:|
| 玩家指令 | 4,786 |
| 相机更新 | 29,254 |
| 全局统计事件 | 978 |
| 含坐标的玩家 1 / 2 出生或初始化事件 | 2,091 / 1,294 |
| 同一用户同一逻辑帧有多条指令 | 33 |

[每份回放的结果](results.json)显示，同一个追踪文件中有双方位置和全局信息。位置记录可以用于事后核对，不能直接当作当时玩家的可见观测。从事件本身也无法知道有多少坐标确实在迷雾里。相机事件数不等于决策数，逻辑帧也不一定对应唯一动作。录像解码通过只说明能读取事件。

下一道验证应由受限视野的正式观测提供输入，对手信息只在裁判侧保留。比较固定策略、神经策略与生成的程序，换地图、对手和初始位置，最后按整局结果计分。本次没有运行游戏客户端、训练玩家或声称胜率。

## 复现

```sh
python -m pip install mpyq==0.2.5 six==1.17.0
work=$(mktemp -d)
rev=45b18b873be0e1c7b5a1b72578f7cabdac0f0dbd
curl -fL "https://codeload.github.com/Blizzard/s2protocol/zip/$rev" -o "$work/protocol.zip"
unzip -q "$work/protocol.zip" -d "$work"
python audit.py "$work/s2protocol-$rev" > "$work/report.json"
cmp results.json "$work/report.json"
```
