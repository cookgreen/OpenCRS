<div align="center">

# OpenCRS · 超时空风暴

### 面向经典等距视角 RTS 的独立开源引擎。

**独立开源 RTS 引擎 · 原版资源兼容 · 面向未来的 Mod 创作**

[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Alpha](https://img.shields.io/badge/development-RB19%20Alpha-BF573D)](docs/rb19-operations-lab.md)
[![CI](https://github.com/cookgreen/OpenCRS/actions/workflows/alpha-ci.yml/badge.svg?branch=main)](https://github.com/cookgreen/OpenCRS/actions)

[Windows 试玩版](https://github.com/cookgreen/OpenCRS/actions/workflows/windows-player.yml) · [快速试玩](#快速试玩) · [开发视频](https://www.youtube.com/@ckgndodocat) · [反馈问题](https://github.com/cookgreen/OpenCRS/issues/new) · [English](README.md)

</div>

![ChronoStorm 实际运行截图：原版地图、苏军基地、雷达及生产栏](https://media.moddb.com/images/members/4/3399/3398047/2026-11-30_19-30-05-10.png)

*2026 年 11 月 30 日 Windows 实际运行截图，来自较早版本，使用本地原版资源，不是概念图。*

## 这是什么项目？

OpenCRS（原名 ChronoStorm）是一款独立等距视角 RTS 引擎，支持玩家自行准备的部分原版游戏资源，面向自定义任务、MOD 和原创 RTS 开发。它不是原版 EXE 补丁或原版游戏的再发行。

**现在已经可以加载原版 RA2 地图，建设基地、采矿、生产部队、与 AI 交战、保存与恢复游戏，并进入胜负结算。** 当前仍为 Windows Alpha，欢迎试玩和反馈。

## RB19 — 作战方针、后勤与综合实战模拟

- 四种方针：均衡、防守、进攻、侦察；可见威胁及经济保障仍优先。
- 可选 1,000/3,000/5,000 信用点授权，独立生产队列、仅针对参谋部自身项目的自动建筑放置与战斗单位补员。
- 可复现的四方 Battle Lab 使用真实引擎类和旧原型美术，记录实际观战、玩家战争迷雾及指挥数据。最终模拟在 80.9 秒自然战败，无渲染重复测试数据完全一致。

[RB19 操作、技术范围与实测结果](docs/rb19-operations-lab.md)。

## RB18 — 自主多智能体指挥系统

- 经济官、情报官、战术官、战略指挥官使用玩家可见的战况，每五个模拟秒进行参谋决策。
- 按 F7 → **Staff** 启用参谋部，仅动态调度已授权并设置 AUTO 角色的小队；固定角色和手动控制优先。
- 可独立授权 1,000 信用点的生产预算；在排队时保留 500 信用点并验证正常生产条件，不自动放置建筑。
- 四名本地规则 AI 无需联网；LLM 仍由玩家主动请求、确认执行。
- 参谋部权限不随存档恢复；普通移动、战斗与生产状态通过原有存档机制保留。

[RB18 操作说明及技术范围](docs/rb18-command-staff.md)。

## RB17.5 — AI 副指挥官与大语言模型

- 按 F7 打开面板，输入简短中英文指挥意图，获取战况汇报或行动建议。
- 本地 AI 或可选 LLM 提供战术、侦察和生产计划，经引擎验证并由玩家确认后执行。
- 四支独立小队可授权最多 64 名战斗单位，分别承担防御、突击、侦察或预备任务；重新选中即可收回控制权。
- 战略记忆记录已观察到的战况和经济趋势，提出后续行动建议。
- 支持至少三个出生点的原资源遭遇战地图可启用独立 AI 盟友，共享视野，各自发展经济和军队，并可请求支援。
- 正常对局不需要联网或 API Key，也不会自动发起 LLM 请求。

[RB17.5 操作、模型配置与适用范围](docs/rb17-co-commander.md)。

## RB15 与 RB16 — 渲染性能和战斗连续性

- 地形局部重绘、复用已探索遮罩和基础色层，保持原有绘制顺序。
- F3 显示帧耗时 P95，F6 将本地性能报告保存到 `logs/OpenCRS-performance.json`。
- AI 记忆实际侦察到的敌方建筑，不读取迷雾中的敌军位置。
- V3 存档保留工程师占领命令、被动收入计时和 AI 侦察记忆，支持读取 V1/V2 旧存档。

[技术验证与限制](docs/rb15-rb16.md)。

## RB13 实际成果

| 游戏体验 | 引擎能力 |
| --- | --- |
| 原版元素主菜单、战役浏览器、遭遇战大厅 | MIX、TMP、SHP、PAL、VXL/HVA、BAG/IDX、INI 读取 |
| 基地建设、电力、经济与生产 | 数据驱动的单位、建筑、武器 |
| 选兵、编组、摄像机、迷雾及雷达 | 区域寻路与 A* 回退 |
| 暂停、结算、重赛与原版地图存档 | 桥面/桥下独立占地与脚本桥梁状态 |
| 自定义战役任务 | 事件、动作、任务变量及状态恢复 |

- RB13 整合版 474 项自动化测试全部通过，[对应 GitHub CI 已通过](https://github.com/cookgreen/OpenCRS/actions/runs/47625280402)。
- 原版资源验收发现 97 个多人地图目录条目（含模式变体），17 个原版 UI 元素成功加载。
- 原版地图 AI 对战在模拟 8 分 8 秒后自然结束，进入胜利结算。
- 真实对局存档可恢复生产、移动、采矿和交战状态。
- 固定负载性能分析中，耗时由 24.31 秒降低至 16.32 秒，测试终点像素一致；并非实机 FPS 测量。

[RB13 开发说明](README_RB13.md) · [性能与整合报告](docs/rb13-integration-performance.md) · [开发历史](docs/development-history.md)

## 快速试玩

从 [Windows 构建页面](https://github.com/cookgreen/OpenCRS/actions/workflows/windows-player.yml) 获取最新成功的 OpenCRS Windows x64 便携试玩包（RB19 功能需 RB19 构建）（下载 Actions 附件可能需要登录 GitHub）。

**第一步：** 完整解压试玩包，不要移动或删除其中的文件夹。

**第二步：** 将自己合法持有的 `ra2.mix`、`language.mix`、`multi.mix` 文件放入 `assets/mix`。

**第三步：** 双击 `OpenCRS.exe`。引擎自动查找资源；也可在启动时选择自己的游戏目录，或者选择 No 进入内置无原版资源原型。

进入主菜单后选择 Skirmish，设定地图、阵营与 AI 难度即可开战。当前仍为 Alpha，部分功能尚未完成。

### 操作与诊断

| 操作 | 按键 |
| --- | --- |
| 选择单位 | 左键 / 框选 |
| 移动或攻击 | 右键 |
| 编组 | Ctrl + 数字 / 数字召回 |
| 摄像机 | 屏幕边缘、方向键、右键或中键拖动、Home 聚焦 |
| 暂停 | 遭遇战中 Esc / P |
| 保存 | F5；从主菜单 Load Game 恢复 |
| 调试信息 | F3 |
| 副指挥官（RB19） | F7 打开；F8 本地、F9 LLM、F10 确认、F11 授权、F12 收回 |

若启动失败，请检查 EXE 旁的 `OpenCRS-error.log`。请保留 `ordered_native.dll`、`_internal`、`data` 等文件与目录。

## 当前限制

当前开发里程碑为 RB19，不是原版完全兼容版本。97 个地图目录记录并不等于全部可玩，部分资源依赖仍有缺失。步兵子单元格、工程师交互、海空军、原版 AI 与战役操作码、精确 VXL/VPL 渲染、完整断桥修桥机制、YR 兼容性及 Mod 支持仍需完善。30 分钟真实时间压力测试和人工完整对局尚未完成验收。

## 参与开发

欢迎红警玩家、Mod 作者和开发者参与。当前最需要的是可复现的真实试玩反馈：地图名称、Windows 版本与试玩包构建号、复现步骤、实际效果与预期效果、截图或报错日志。性能问题可附 FPS / Update / Draw 数据。请勿上传原版 MIX 或提取的游戏美术及音频。

如果喜欢这个项目，欢迎 Star，让更多 RTS 玩家发现它。

[提交问题](https://github.com/cookgreen/OpenCRS/issues/new) · [查看开发记录](https://github.com/cookgreen/OpenCRS/commits/main/) · [开发视频](https://www.youtube.com/@ckgndodocat)

## 许可与版权

OpenCRS 自有源码采用 [MIT 许可](LICENSE)，全部开发在 main 分支进行。本项目是独立的粉丝开源引擎，并非 Electronic Arts 官方产品或原版游戏发行包。原版美术、数据、音频及商标不属于本项目 MIT 许可范围，不随源码分发；截图仅用于展示本地原版资源下的引擎运行效果。

### 体素渲染器（RB14-V.42 正式启用）
默认使用 Ordered RLE 和原版观测阵营色阶，无需编辑 Rules.ini。旧 `ChronoStormVoxelRaster=splat` 自动迁移至 `ordered`，矩形 Splat 绘制已删除。Solid/Fixed 保留用于诊断；不支持的姿态回退至 Fixed 并记录原因。详见 [迁移说明](docs/RB14-ordered-default.md)。

### RB14-V.55～V.60 原生加速

Ordered RLE 默认渲染器已实现原生模块加速，覆盖解码、投影、VPL 查表、字节深度合成和精灵输出。Windows 构建自动编译、打包及验证 DLL。参见 [验收记录](docs/RB14-V55-V60.md)。

### RB14-V.61～V.66 动态渲染优化

完整车体索引／深度状态缓存、精确姿态投影、原生批量合成、有界姿态缓存及减少精灵复制。参见 [验收记录](docs/RB14-V61-V66.md)。

### RB14-V.67～V.72 帧内调度

原生独立渲染任务、有限并行批次、视野裁剪、1000 单位压力测试。参见 [V.72 验收记录](docs/RB14-V67-V72.md)。
