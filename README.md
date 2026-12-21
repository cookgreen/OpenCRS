<div align="center">

<img width="1200" alt="1e37eae0-f036-4f33-ae99-c09c120b6403" src="https://github.com/user-attachments/assets/b91e184a-fbae-43ab-b56c-5e96dd3c4428" />

### OpenCRS · Open-source isometric RTS engine

**An independent, open-source RTS engine for classic-style gameplay and future modding.**

[![MIT License](https://img.shields.io/badge/license-MIT-blue)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Pygame](https://img.shields.io/badge/Pygame-2.5%2B-408A48)](https://www.pygame.org/)
![Development Alpha](https://img.shields.io/badge/development-Alpha-BF573D)
[![CI](https://github.com/cookgreen/OpenCRS/actions/workflows/alpha-ci.yml/badge.svg?branch=main)](https://github.com/cookgreen/OpenCRS/actions)

[**Windows player builds**](https://github.com/cookgreen/OpenCRS/actions/workflows/windows-player.yml) · [**Playtest guide**](#quick-start) · [**Development videos**](https://www.youtube.com/@ckgndodocat) · [**Report a bug**](https://github.com/cookgreen/OpenCRS/issues/new) · [简体中文](README.zh-CN.md)

</div>

![ChronoStorm running a Red Alert 2 map with a Soviet base, radar and production sidebar](https://media.moddb.com/images/members/4/3399/3398047/2026-11-30_19-30-05-10.png)

*Actual ChronoStorm Windows playtest, 30 November 2026. An earlier build, shown with locally supplied original game assets; not a mock-up.*

## What is OpenCRS?

OpenCRS (formerly ChronoStorm) is an independent isometric RTS engine with support for selected locally supplied Red Alert 2 resources. It is designed as an extensible platform for custom scenarios, mods and original RTS games. Further resource and gameplay compatibility remains a development goal.

**You can already load a real RA2 map, build a base, harvest ore, produce units, fight an AI opponent, save your progress and reach a victory or defeat screen.** The Windows Alpha is intended for playtesters and contributors, not as a drop-in replacement for the original game.

## Features

| Gameplay | Engine |
| --- | --- |
| Skirmishes, local AI opponents and optional independent AI allies | MIX, TMP, SHP, PAL, VXL/HVA, BAG/IDX and INI parsing |
| Base construction, power, ore harvesting and unit production | Data-driven units, buildings, weapons and production |
| Unit selection, control groups, camera, fog of war and radar | Regional pathfinding with A* fallback |
| Pause, save/load, victory, defeat and rematch | Native-accelerated voxel rendering and incremental terrain drawing |
| Custom scenarios and campaign browser | Scenario triggers, mission state and diagnostic tools |

### AI Co-Commander

- The upper-left commander portrait keeps allied status and quick commands visible: **AUTO**, **HOLD** a position, **PLAN** an attack area, **STRIKE** a visible enemy, or request defensive **AID**. Select targets on the battlefield; Esc or right-click cancels target selection. **DETAIL / F7** opens the command and staff controls.
- Request a local tactical, scouting or production plan; optionally request an LLM proposal and approve it yourself.
- Delegate selected combat units to four squads for defense, assault, reconnaissance or reserve duties. Reselect units to reclaim control.
- Enable **Staff** to let the offline economy, intelligence, tactics and strategy officers coordinate AUTO squads. The report expands beneath the portrait only when requested; F7 or X minimizes it without revoking authority. Choose a doctrine and optionally grant a limited production budget or allow staff-owned logistics.
- Enable an independent AI ally on supported skirmish maps with at least three start positions. Allies share vision and have separate economies.
- Normal play works offline without an API key; online requests are never automatic.

## Quick start

Download the latest successful **OpenCRS Windows x64** portable player from the [Windows build page](https://github.com/cookgreen/OpenCRS/actions/workflows/windows-player.yml). GitHub may require sign-in to retrieve an Actions artifact.

**Step 1 — Extract** the full archive to a writable folder. Keep the included files and directories together.

**Step 2 — Prepare the resources.** Copy your legally acquired `ra2.mix`, `language.mix` and `multi.mix` into the `assets/mix` folder next to the executable. Game resources are not distributed with OpenCRS.

**Step 3 — Start playing.** Double-click `OpenCRS.exe`. Resources are detected automatically. If you did not copy them, choose your game installation when prompted, or select No to try the built-in asset-free prototype.

Select **Skirmish**, choose a map, faction and AI difficulty, and start a battle. This is an Alpha; some features remain incomplete.

### Controls and troubleshooting

| Action | Control |
| --- | --- |
| Select units | Left-click / drag |
| Move or attack | Right-click |
| Control groups | Ctrl + number / number to recall |
| Camera | Screen edges, arrow keys, right/middle drag; Home to focus |
| Pause | Esc / P in a stock skirmish |
| Save | F5; restore from Load Game in the main menu |
| Debug information | F3 |
| Co-Commander | F7; F8 local, F9 LLM, F10 approve, F11 delegate, F12 release |

If startup fails, look for `OpenCRS-error.log` beside the executable and include the error text in a bug report. Keep `ordered_native.dll`, `_internal` and `data` in the same extracted directory.

### Optional LLM configuration

For optional online or locally hosted OpenAI-compatible planning, set these environment variables before launching the executable:

| Variable | Meaning |
| --- | --- |
| `OPENCRS_LLM_URL` | Full chat-completions endpoint, using HTTPS for external providers or HTTP for literal loopback addresses |
| `OPENCRS_LLM_MODEL` | Model identifier supported by the provider |
| `OPENCRS_LLM_API_KEY` | API key for external providers; optional on loopback |

For DeepSeek, set `OPENCRS_LLM_PROVIDER=deepseek` and `DEEPSEEK_API_KEY` in your process environment. The official HTTPS endpoint and the `deepseek-flash` model are defaults; set `OPENCRS_LLM_MODEL` to select a different supported model. Never commit keys. Developers can run one explicit test with `python -m tools.deepseek_probe --live` (key prompt is hidden).

A compatible local model server must already be running for local endpoints. F9 explicitly sends a limited in-game summary and your request to the configured provider; it may incur charges. Do not enter personal information or credentials in command text. Proposals are validated and require player approval; unavailable or invalid responses fall back to local planning. Delegated authority must be granted again after loading a save.

## Current scope and roadmap

OpenCRS is an early Alpha. The goal is a usable, extensible RTS engine; full original-game compatibility is not claimed.

| Area | Status |
| --- | --- |
| Local RA2 skirmish and original-resource frontend | Working Alpha; automated real-resource acceptance |
| Original art, audio, bridges and saves | Basic implementations validated; exact native rendering and rules still incomplete |
| Infantry subcells, engineer interactions, naval and aircraft systems | In development / planned |
| Original AI.INI and native campaign opcodes | Partial data support; runtime compatibility incomplete |
| Yuri's Revenge | Experimental; full resource and gameplay acceptance still pending |
| Mod development support, long-run stability and packaging | Planned / under development |

The 97 catalog records are not 97 fully playtested maps. Some map resource dependencies remain unresolved. A 30-minute real-time soak and a complete human playthrough have not yet been verified. Exact VXL/VPL lighting, full bridge repair behavior and native game-mode fidelity remain open.

[All commits](https://github.com/cookgreen/OpenCRS/commits/main/)

## Help build OpenCRS

The most useful contribution right now is **real playtesting**. Try a map, tell us what looks or behaves differently from RA2, and share reproducible issues. Format research, Python/Pygame optimization, UI work and documentation are welcome too.

When reporting a bug, include:

- Game edition, map name/reference, Windows build number and hardware.
- Steps to reproduce, expected versus actual behavior, and traceback if any.
- A screenshot or short recording; FPS / Update / Draw measurements for performance issues.

Do not attach original MIX files, extracted artwork or audio. If you like the project, a GitHub star helps other RTS fans discover it.

[Open an issue](https://github.com/cookgreen/OpenCRS/issues/new) · [Browse issues](https://github.com/cookgreen/OpenCRS/issues) · [Watch development videos](https://www.youtube.com/@ckgndodocat)

### For developers

`parsers/` handles resource formats; `engine/` hosts resource loading and the runtime; `game/entities/`, `game/world/` and `game/ui/` implement gameplay and presentation. `tests/` and `tools/` provide regression tests and acceptance probes. Development takes place on `main`.

```bash
python -m unittest discover -s tests -v
```

CI uses synthetic fixtures and is not proof of full retail compatibility. Real-resource acceptance probes are available in `tools/`.

## License and original game assets

OpenCRS's own source code is licensed under the [MIT License](LICENSE). It is an independent fan-made project, not an official Electronic Arts product or a distribution of the original games. Game artwork, data, trademarks and audio are not covered by the project's MIT license. No original proprietary game archives are distributed with this source. Screenshots demonstrate the engine running with locally supplied assets.
