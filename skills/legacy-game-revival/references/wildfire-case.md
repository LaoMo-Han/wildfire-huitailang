# 无尽战区：已验证做法与当前维护入口

案例整理于 2026-10-18，来自客户端 1.0.192 的本地恢复项目。这里只概括经源码和项目记录确认的路径；下次维护先检查当前源码、README 与 Git 状态，历史验收不算本轮验收。

## 本机目录和可移植定位

| 用途 | 本机位置 |
| --- | --- |
| 恢复代码仓库 | `C:/wildfire-gpt/wildfire-huitailang` |
| 原客户端 | `C:/wildfire-gpt/无尽战区本体/无尽战区本体` |
| 日常运行副本 | `C:/wildfire-gpt/offline_client` |
| 原始分析记录 | `C:/wildfire-gpt/analysis` |

换机器时由用户实际路径或包含 `tools/client_spec.json`、`runtime/EditorConf.py` 的目录定位仓库；不要创建或依赖上述绝对目录。原客户端根目录应同时包含 `game` 和 `res`。其他人的客户端目录只读，对照分析不包含修改授权。

## 原生离线入口及补丁

引擎是 BigWorld，运行脚本由游戏的 Python 2.7 执行；构建／分析工具使用宿主 Python 3.11+。`wf.exe` 被加壳，突破点在现存资源脚本和离线状态，不必把完整脱壳当作起点。

`tools/client_spec.json` 保存准确哈希、模块范围及基线。`tools/build_client.py` 是权威补丁实现：

- `logic/fsmgame.o`：局部修改发布版判断，让已有离线 FSM 路径可用。
- `guis/logon/logonpanel.o`：调整与离线调试入口相关的判断。
- `debug/debugmanager.o`：把原练习入口的场景常量调整为大厅 `zc_new01`，同时修改初始坐标常量。

`entities.bag` 使用 `2gab` 容器。该案例的脚本 payload 前有 24 字节头；头前 16 字节为 payload MD5 的四个小端 uint32，各自 XOR `(headerOffset XOR 0x00AE457C)`。修改后重新计算条目摘要，并重解析 marshal；这些规则与偏移不能套到别的包。

原件／已验证补丁 SHA-256：

| 文件 | 原件 | 补丁 |
| --- | --- | --- |
| `game/wf.exe` | `c36805386844015d12dec81354c663c8fb3339855160f8b654a79a86cd479a5c` | `5f1fb1615de274fb4e9bf4d82dd695038aa244ccb225dff34f01f892d0706332` |
| `res/entities.bag` | `7f6040318de4f34a28e99882638eb8279035af83d38d72a39a236231e91383bd` | `49c5fc357af086d9aa0cd626d6968a131732943490834bcb48ea6206b8a991d0` |

EXE 的独立副本将 manifest 改为 `asInvoker` 并重算 PE checksum。这里只描述现有构建器行为，不是要求每个游戏都改权限。

## 启动链及两个重要陷阱

当前链路：`开始游戏.exe` → 同目录 `start_offline.cmd` → 本地 `launch.exe` → `game/wf.exe`。C# 源码在 `tools/StartGame.cs` 和 `tools/OfflineLauncher.cs`，由 `tools/build_launcher.py` 编译。

旧官方启动器的 `%x %s` 传进程 ID，而此版客户端实际需要 `-redirect` 后的十进制有效窗口句柄，并调用 `IsWindow`。本地启动器建立消息端点，保持其生命期直到游戏退出。不要重试裸句柄、PID 或靠点击警告掩盖契约错误。

游戏原 `EditorConf.save()` 会在正常退出时把入口脚本改写成仅有 `data` 的配置。CMD 每次启动先从 `bootstrap/EditorConf.py` 恢复 `res/editor/client/EditorConf.py`。档案另存 `game/offline_profile.json`；直接启动 `game/wf.exe` 会跳过正式入口。

当前 `runtime/EditorConf.py` 请求 `FsmGame.ST_OFFLINE`。其 teleport 包装与 `offline_spawn.py` 在首次传送前替换高空种子坐标，并等地面碰撞就绪后安装运行适配。`client_spec.json` 中旧的 `[69,229,223]` 是二进制基线，不能据此把当前运行时出生点改回高空。

## 运行模块与选择依据

| 模块 | 主要职责 |
| --- | --- |
| `runtime/offline_runtime.py` | 安装协调、状态记录、已有诊断命令入口 |
| `runtime/offline_hall.py` | 大厅控制、菜单／聊天及输入上下文 |
| `runtime/hero_stage.py` | 原英雄、时装、语音、故事、出装、喷漆页签与本地数据契约 |
| `runtime/offline_bag.py` | 原背包分类、分页、物品提示 |
| `runtime/offline_practice.py` | 训练地图、对手 AI、换人、装备、冷却、地图切换 |
| `runtime/offline_combat.py` | 大厅战斗及相关冷却适配 |
| `runtime/offline_spawn.py` | 地面出生与落点检查 |
| `runtime/offline_settings.py` | 原设置界面的本地扩展及保存 |
| `runtime/offline_compat.py` | 新旧客户端对照得到的有限兼容修复 |
| `runtime/offline_updates.py` | 游戏内更新交互，与独立更新器协作 |

原界面选型：六边形选人是 `guis.city.stage.SelectPart`；属性装备是 `BasicPhase.InfoPart`；时装使用 `FashionPhaseNew`，不要接回旧 `FashionPhase`。原在线 `CityManager` 不是本地账号恢复。

`FsmGame.operate_change()` 原先不处理 `ST_OFFLINE`；`ActorField.leave()` 的线上恢复路径面向 `PlayerAvatar`，离线角色是 `PlayerHero`。行为激活、BattleCamera、光标与窗口激活需要明确适配。训练保留 `ST_OFFLINE`，不整体伪装成 `ST_MATCH`。等级、金币、装备本地适配与临时模式恢复见 `docs/offline-practice.md`。

当前 README 的操作优先于旧文档：大厅 Tab 切战斗，战斗无 CD，H 隐藏 UI；Ctrl 不再切光标。练习场 F7 切无 CD，默认关闭。早期“大厅不能攻击”“Ctrl 切光标”已过时，打包工具内旧说明也可能滞后；写交付说明前核对实际运行代码，不复制旧文案。

## 现有命令

在已定位的仓库根目录执行。下面的新输出目录和 ZIP 名称均需未占用；本 skill 不要求实际重建游戏来完成一次文档维护。

```powershell
# 原件只读：验证生成的基础补丁哈希，不启动游戏。
python tools/build_client.py --source 'C:/wildfire-gpt/无尽战区本体/无尽战区本体' --verify-only

# 构建独立新副本；大素材可能硬链接，后续不可原地改写。
python tools/build_client.py --source 'C:/wildfire-gpt/无尽战区本体/无尽战区本体' --output 'C:/wildfire-gpt/offline_client_new'

# 更新已经校验过的副本；先正常退出该目录的游戏及启动器。
python tools/deploy_runtime.py --client 'C:/wildfire-gpt/offline_client'

# 白名单覆盖包；不包含完整素材，也不包含自己的离线档案。
python tools/package_friend_patch.py --client 'C:/wildfire-gpt/offline_client' --output 'C:/wildfire-gpt/wildfire-overlay-new.zip'
```

按改动选用 `tools/test_offline_combat.py`、`test_offline_cooldowns.py`、`test_hall_combat.py`、`test_hall_pointer.py`、`test_offline_spawn.py`、`test_offline_compat.py`、`test_offline_updates.py`。这些测试中的模拟引擎结果不能代替画面验收。

游戏内诊断入口的实现以 `offline_runtime.py` 为准。`game/offline_status.json` 含完成 ID、模式状态及错误；只检查文件存在会读到旧结果。不要发明未实现的命令 action，也不要把一次函数调用当成按钮交互验收。

## 继续查证时读哪些项目资料

以下路径相对已定位仓库，属于项目文件而非本 skill 附件：

- `README.md`：当前入口、操作和范围。
- `docs/milestone-offline-hall.md`：最初成功进入大厅的证据与三处补丁。
- `docs/formal-hero-tabs.md`：原 UI 选型、数据契约与输入恢复历史。
- `docs/offline-practice.md`、`docs/practice-fixes-2026-10-16.md`：训练适配和未覆盖玩法。
- `docs/startup-performance.md`：启动参数、模板被覆盖、D3D 残留进程及性能采样边界。
- `docs/hall-combat-fullscreen-2026-10-17.md`、`docs/hall-combat-cursor-noui-2026-10-17.md`、`docs/hall-tab-shaping-2026-10-17.md`：当前大厅战斗、光标和复制体相关行为。
- `docs/legacy-client-backports.md`：版本对照、有限移植及来源归属；差异不自动等于修复。
- `docs/release-workflow.md`：仅在用户要求交付／发布／更新时读取并使用相关工具。

若保留原分析目录：`client_assets_inspect.py`、`read_code.py`、`compare_offline_versions.py` 和 `client_binary_findings.md` 有助于继续调查；本 skill 不依赖这些未打包的历史工具才能理解流程。

范围限制：历史账号与付费记录、匹配和完整联机未恢复；全部教学、装备主动／特殊效果、消耗品、所有英雄与地图组合不能概括为已完成。功能存在、某次探针成功与整体玩法完整是不同结论。
