# OpenCRS RB17 Alpha — Co-Commander & LLM

RB17 introduces optional cooperative AI in normal skirmishes and the asset-free prototype. The existing opponent AI, rendering pipeline, and ordinary player controls remain intact. Campaigns do not enable the new controller. The previous checkpoint-only read-only adviser remains available for developers.

## Play

Launch the portable Windows player by double-clicking `OpenCRS.exe`. For the original-resource skirmish, put your legally acquired MIX archives in `assets/mix` as before. For a standalone test without those archives, choose the built-in prototype when asked.

Open the **Co-Commander** panel by clicking its battle HUD button or pressing **F7**. It does not pause the match.

| Control | Result |
| --- | --- |
| F8 — Local Plan | Request an offline proposal based on the current situation. |
| F9 — LLM Plan | Make one explicit request to the configured model. |
| F10 — Approve | Confirm the displayed proposal once, if still valid. |
| F11 — Delegate | Give local defense AI authority over selected combat units (up to 16 total). |
| F12 — Release All | Remove all delegated authority; existing unit orders are not cancelled. |
| F7 | Close or reopen the panel. |

Use the panel buttons or these keys while the panel is open. In the asset-free prototype, F9 still loads the checkpoint when the panel is closed. In retail skirmish, F5 saves as before; restore through the main menu.

### What the co-commander does

- **Local plan:** prioritizes visible compatible targets near the base, then other visible targets, affordable production, halting a selected combat squad, or observation. A plan may propose one normal infantry, vehicle or building production job. The player places completed buildings normally.
- **LLM plan:** receives the same bounded briefing and chooses one offered ID with a short justification. It cannot invent an executable action or bypass standard game rules. It never receives the enemy's hidden units or economy. Tactical plans apply to selected combat units only (maximum 16); economy plans require approval and a fresh price/queue/eligibility check.
- **Delegated defense:** select combat units and press Delegate. They are deselected and the local controller may attack visible hostile contacts within six cells of a friendly base, when the delegated unit is idle. It does not automatically spend credits, move harvesters, capture buildings or take over existing movement and attack orders. The HUD shows the delegated count. Reselect any delegated unit to regain manual control immediately; use Release All to remove all authority.
- **Manual precedence:** expired proposals, changed selection/orders, eliminated or allied contacts, lost visibility, changed queues and unaffordable production are rejected. Approve is single-use. No model response is automatically executed.

The game uses its existing house intelligence and ordinary combat semantics. In the basic asset-free prototype without fog, enemies shown to the player are visible; in extended mode and retail matches, shroud and cloak detection restrict contacts.

## Optional LLM configuration

No subscription, API key, network access or model is needed for Local Plan or delegated defense. No network requests run at startup or in ordinary AI updates.

Set the following environment variables **before launching OpenCRS.exe** (for example through Windows account environment settings for the player process). The executable does not require Python or a separate launcher.

| Setting | Example / purpose |
| --- | --- |
| `OPENCRS_LLM_URL` | Full configured chat-completions endpoint, e.g. `http://127.0.0.1:11434/v1/chat/completions` for a compatible local server. |
| `OPENCRS_LLM_MODEL` | The exact model identifier installed or offered by your provider. |
| `OPENCRS_LLM_API_KEY` | API token for a remote provider; optional on loopback. |

The previous `CHRONOSTORM_LLM_*` names are accepted as fallback aliases. A local endpoint needs an already-running compatible model server. External endpoints must use HTTPS, require a key and cannot redirect. Cleartext HTTP is restricted to literal loopback addresses. Neither an API key nor a model is bundled. Do not commit credentials or place them in a checkpoint. Remote requests may incur provider charges.

The request sends selected and own-side aggregate counts, credits, power and up to four currently visible compatible target descriptions plus permitted plan choices. It does not send map archives, saves, paths, player identity, or hidden enemy positions. The provider receives only the explicitly requested in-game summary and the model identifier; it may log those data according to its own terms. Provider responses must be a JSON object with an offered `choice` and short `reason`. Invalid output, unavailable configuration, network failure or timeout produces an offline plan instead.

A single background worker handles the request per active controller; the Pygame/simulation thread does not wait for network I/O. Late responses are ignored. An eight-second socket timeout and ten-second UI deadline keep the user interface responsive; a stalled worker does not prevent local play, but another network request cannot start until it finishes. Plans expire after 30 real-world seconds.

## Persistence and scope

RB17 intentionally retains the RB16 V3 retail checkpoint format. Existing orders and production enter checkpoints via the normal engine state. Transient approval, LLM requests, and delegated permissions do **not** persist: after load, a player must reauthorize AI assistance. Pending responses from the previous session are discarded. Existing V1/V2 format support is unchanged.

This is the first cooperative AI slice: approved single tactical or production actions, plus opt-in local base defense. It is not a full allied faction, natural-language chat, multi-agent strategy system, autonomous LLM commander, networking, or multiplayer implementation. The tests use a real local HTTP mock server, not a paid live model. Original-resource map and Windows frozen-package acceptance still requires the normal CI/playtest process.

## Validation

- RB16 baseline: 573 test cases, 572 passed and 1 skipped.
- RB17 focused regression: 26 cases, covering real world/economy commands, player authority, fog/cloaking, stale plans, production price and queue checks, delegation/reclaim, reset, asynchronous fallback and loopback HTTP, panel rendering and engine event routing.
- Full local regression: 599 cases, 598 passed and 1 skipped (Python 3.12, headless SDL, native renderer built). The same RB17 regression is included in the Windows build workflow before packaging.
