<div align="center">

# OpenCRS · 超时空风暴

### 面向经典等距视角 RTS 的独立开源引擎。

**独立开源 RTS 引擎 · 原版资源兼容 · 面向未来的 Mod 创作**

[![MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
![开发阶段 Alpha](https://img.shields.io/badge/development-Alpha-BF573D)
[![CI](https://github.com/cookgreen/OpenCRS/actions/workflows/alpha-ci.yml/badge.svg?branch=main)](https://github.com/cookgreen/OpenCRS/actions)

[Windows 试玩版](https://github.com/cookgreen/OpenCRS/actions/workflows/windows-player.yml) · [快速试玩](#快速试玩) · [开发视频](https://www.youtube.com/@ckgndodocat) · [反馈问题](https://github.com/cookgreen/OpenCRS/issues/new) · [English](README.md)

</div>

![ChronoStorm 实际运行截图：原版地图、苏军基地、雷达及生产栏](https://media.moddb.com/images/members/4/3399/3398047/2026-11-30_19-30-05-10.png)

*2026 年 11 月 30 日 Windows 实际运行截图，来自较早版本，使用本地原版资源，不是概念图。*

## 这是什么项目？

OpenCRS（原名 ChronoStorm）是一款独立等距视角 RTS 引擎，支持玩家自行准备的部分原版游戏资源，面向自定义任务、MOD 和原创 RTS 开发。它不是原版 EXE 补丁或原版游戏的再发行。

**现在已经可以加载原版 RA2 地图，建设基地、采矿、生产部队、与 AI 交战、保存与恢复游戏，并进入胜负结算。** 当前仍为 Windows Alpha，欢迎试玩和反馈。

## 主要功能

| 游戏体验 | 引擎能力 |
| --- | --- |
| 遭遇战、本地 AI 对手及可选独立 AI 盟友 | MIX、TMP、SHP、PAL、VXL/HVA、BAG/IDX、INI 读取 |
| 基地建设、电力、采矿和单位生产 | 数据驱动的单位、建筑、武器及生产 |
| 选兵、编组、摄像机、战争迷雾和雷达 | 区域寻路与 A* 回退 |
| 暂停、存档、胜负结算及重赛 | 原生加速体素渲染与地形局部重绘 |
| 自定义战役及任务 | 事件触发、任务状态及诊断工具 |

### AI 副指挥官与参谋部

- 战场左上角常驻副指挥官头像、盟友状态与快捷指令：**AUTO** 自主指挥、**HOLD** 占据位置、**PLAN** 集结进攻、**STRIKE** 攻击可见敌人、**AID** 请求防御支援。点击战场设置目标，Esc 或右键取消选点；**DETAIL / F7** 展开指挥及参谋控制。
- 获取本地战术、侦察或生产建议，也可主动请求 LLM 方案并自行确认执行。
- 将选中的战斗单位授权给四支小队，承担防御、突击、侦察和预备任务；重新选中即可收回控制权。
- 启用 **Staff** 后，离线经济、情报、战术和战略参谋可协调 AUTO 小队。报告按需展开于头像下方，F7 或 X 收起（不会收回授权）。可选择作战方针、授权有限生产预算或启用参谋部后勤。
- 支持至少三个出生点的遭遇战地图可启用独立 AI 盟友，共享视野，各自发展经济与军队。
- 常规游戏无需联网或 API Key，不会自动发起大模型请求。

## 快速试玩

从 [Windows 构建页面](https://github.com/cookgreen/OpenCRS/actions/workflows/windows-player.yml) 获取最新成功的 OpenCRS Windows x64 便携试玩包（下载 Actions 附件可能需要登录 GitHub）。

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
| 副指挥官 | F7 打开；F8 本地、F9 LLM、F10 确认、F11 授权、F12 收回 |

若启动失败，请检查 EXE 旁的 `OpenCRS-error.log`。请保留 `ordered_native.dll`、`_internal`、`data` 等文件与目录。

### 可选 LLM 配置

如需使用兼容 OpenAI Chat Completions 的本地或远程模型，在启动 EXE 之前设置以下环境变量：

| 变量 | 含义 |
| --- | --- |
| `OPENCRS_LLM_URL` | 完整 Chat Completions 接口地址；远程必须使用 HTTPS，仅本机回环地址可使用 HTTP |
| `OPENCRS_LLM_MODEL` | 模型服务支持的模型标识 |
| `OPENCRS_LLM_API_KEY` | 远程服务的 API Key；本机回环服务可不填 |

DeepSeek 用户可设置 `OPENCRS_LLM_PROVIDER=deepseek` 与 `DEEPSEEK_API_KEY` 环境变量，默认使用官方 HTTPS 接口和 `deepseek-flash` 模型。请勿将密钥写入源码。开发者可用 `python -m tools.deepseek_probe --live` 执行一次明确授权的接口验证（隐藏输入密钥）。

如使用本地模型，本地服务需要事先启动。仅主动按 F9 才会向所配置的服务发送有限的游戏战况与请求文本，可能产生服务费用。请勿输入个人隐私或凭据。方案由引擎验证并等待玩家确认，服务不可用或返回无效内容时会回退至本地方案。载入存档后须重新授权参谋部控制权。

## 当前限制

当前仍处于 Alpha 阶段，不是原版完全兼容版本。97 个地图目录记录并不等于全部可玩，部分资源依赖仍有缺失。步兵子单元格、工程师交互、海空军、原版 AI 与战役操作码、精确 VXL/VPL 渲染、完整断桥修桥机制、YR 兼容性及 Mod 支持仍需完善。30 分钟真实时间压力测试和人工完整对局尚未完成验收。

## 参与开发

欢迎红警玩家、Mod 作者和开发者参与。当前最需要的是可复现的真实试玩反馈：地图名称、Windows 版本与试玩包构建号、复现步骤、实际效果与预期效果、截图或报错日志。性能问题可附 FPS / Update / Draw 数据。请勿上传原版 MIX 或提取的游戏美术及音频。

如果喜欢这个项目，欢迎 Star，让更多 RTS 玩家发现它。

[提交问题](https://github.com/cookgreen/OpenCRS/issues/new) · [查看开发记录](https://github.com/cookgreen/OpenCRS/commits/main/) · [开发视频](https://www.youtube.com/@ckgndodocat)

## 许可与版权

OpenCRS 自有源码采用 [MIT 许可](LICENSE)，全部开发在 main 分支进行。本项目是独立的粉丝开源引擎，并非 Electronic Arts 官方产品或原版游戏发行包。原版美术、数据、音频及商标不属于本项目 MIT 许可范围，不随源码分发；截图仅用于展示本地原版资源下的引擎运行效果。
