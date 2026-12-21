# OpenCRS RB17.5 Alpha — Co-Commander & LLM

RB17 introduces optional cooperative AI in skirmishes. RB17.1–RB17.5 extend it with request-based collaboration, four specialized squads, strategic memory and an independent AI teammate. Ordinary player controls, the opponent AI and rendering remain available. The controller is not enabled in campaigns.

## Play

Double-click the portable Windows player, `OpenCRS.exe`. To use supported original-resource maps, place your own legally acquired MIX archives in `assets/mix`. Otherwise choose the built-in asset-free prototype to try RB17.1–RB17.4.

Open **Co-Commander** with its HUD button or **F7**. It does not pause the match.

| Control | Result |
| --- | --- |
| Request box + Enter | Interpret a short English or Chinese request offline. |
| F8 — Local Plan | Request an offline proposal from current information. |
| F9 — LLM Plan | Explicitly send one request to a configured model. |
| F10 — Approve | Confirm one still-valid proposal. |
| Alpha, Bravo, Charlie, Delta | Select a squad slot. |
| F11 — Delegate | Assign selected eligible combat units to the active squad. |
| Cycle Role | Change that squad's autonomous role. |
| Release Squad / F12 | Release active squad / all delegated authority. |
| F7 | Close or reopen the panel. |

Use these keys or the buttons while the panel is open. In the asset-free prototype, F9 still loads the checkpoint when the panel is closed. In retail skirmish, use F5 to save and the main menu to restore.

## RB17.1 — requests and live battle reports

Try `report` / `战况汇报`, `defend` / `守家`, `produce tank` / `生产坦克`, `economy` / `经济`, `scout` / `侦察`, `strategy` / `战略`, or `ally support` / `盟友支援`. The offline classifier recognizes a limited set of intents rather than arbitrary conversation. Unknown, conflicting or negated requests ask for clarification. Reports show own-side state and visible contacts. A model can choose from the offered valid options, but cannot invent executable orders.

## RB17.2 — independently delegated squads

Four squad slots hold up to 16 eligible combat units each (64 total). Select units, choose a slot and delegate. Units cannot belong to two squads. Reselecting units immediately reclaims their manual authority. Releasing authority leaves existing orders intact. The controller does not take over producing units, engineers or harvesters.

## RB17.3 — role specialization

| Squad role | Offline behavior |
| --- | --- |
| Defense | Idle combat units engage compatible visible threats near friendly bases. |
| Assault | Idle combat units pursue compatible visible hostile contacts. |
| Scout | Idle units explore reachable concealed cells using bounded pathfinding. |
| Reserve | Remain available, without receiving autonomous attack orders. |

Scouting is limited to two searches per update. Explicitly approved scouting can send up to two eligible selected units. Production requests choose a compatible affordable available unit or building job; the player places completed buildings normally. The co-commander never automatically spends player credits. Existing movement and attack orders are not interrupted.

## RB17.4 — strategic memory

The director samples own-side economy, army strength and visible threats every five simulated seconds, keeping up to 120 samples and 64 observed hostile structure anchors. Remembered anchors expire after 180 simulated seconds or when revisited and seen empty. It suggests defense, economy, reinforcement, pressure, reconnaissance or development and a three-step advisory roadmap. Approving a strategic suggestion still authorizes only one validated action. No hidden enemy positions or economy are read.

## RB17.5 — independent AI teammate

In the original-resource Skirmish lobby, turn **AI ally** on when a map has at least three distinct starts. The player and teammate use separate house IDs, credits, production queues, bases, army and AI. Their live vision is shared, and they cooperate against hostile houses. The teammate uses its own local AI, prioritizing its own base and then allied threats. Request and approve `ally support` to prioritize allied defense for 20 simulated seconds; this can send available idle guards toward your base. The match ends when the entire allied team or its entire opposition is eliminated. The teammate can continue fighting after the player's house is eliminated. No LLM or network access is required.

The optional teammate is currently a stock skirmish feature; it is not supported in the asset-free prototype or campaigns. This is local player-plus-AI versus AI, not network multiplayer.

## Player authority

An approved plan must pass fresh validation of selection, orders, visibility, target allegiance, eligibility, prices and queues. Plans are single-use and expire after 30 real-world seconds. AI cannot turn model text into arbitrary commands. Delegated defense, assault and scouting operate only within the authorized squads; the AI teammate owns and controls only its own economy and forces.

## Optional LLM configuration

No subscription, API key, network access or model is needed for Local Plan, delegated squads or AI teammates. No network requests run at startup or in ordinary AI updates.

Set the following environment variables **before launching OpenCRS.exe** (for example through Windows account environment settings for the player process). The executable does not require Python or a separate launcher.

| Setting | Example / purpose |
| --- | --- |
| `OPENCRS_LLM_URL` | Full configured chat-completions endpoint, e.g. `http://127.0.0.1:11434/v1/chat/completions` for a compatible local server. |
| `OPENCRS_LLM_MODEL` | The exact model identifier installed or offered by your provider. |
| `OPENCRS_LLM_API_KEY` | API token for a remote provider; optional on loopback. |

The previous `CHRONOSTORM_LLM_*` names are accepted as fallback aliases. A local endpoint needs an already-running compatible model server. External endpoints must use HTTPS, require a key and cannot redirect. Cleartext HTTP is restricted to literal loopback addresses. Neither an API key nor a model is bundled. Do not commit credentials or place them in a checkpoint. Remote requests may incur provider charges.

The request sends selected and own-side aggregate counts, credits, power and up to four currently visible compatible target descriptions plus permitted plan choices, bounded strategic trends, teammate status when enabled, and your request text (up to 240 characters). It does not send map archives, saves, paths, player identity, or hidden enemy positions. The provider receives the explicitly requested in-game summary, your request and the model identifier; do not enter personal information or credentials in the request box; it may log those data according to its own terms. Provider responses must be a JSON object with an offered `choice` and short `reason`. Invalid output, unavailable configuration, network failure or timeout falls back to the offline intent recognizer (which may ask for clarification).

A single background worker handles the request per active controller; the Pygame/simulation thread does not wait for network I/O. Late responses are ignored. An eight-second socket timeout and ten-second UI deadline keep the user interface responsive; a stalled worker does not prevent local play, but another network request cannot start until it finishes. Plans expire after 30 real-world seconds.

## Persistence and scope

RB17.5 retains the RB16 V3 retail checkpoint format with optional strategic memory, AI ally setup and teammate support state. Older V1/V2/V3 saves remain readable. Existing orders and production are saved through ordinary engine state. Pending requests, approval, text input and delegated authority are not persisted; reauthorize assistance after loading. The asset-free prototype does not persist the new strategy memory.

The LLM is an explicit advisory service, not an autonomous continuous agent. RB17.5 tests use synthetic worlds, actual gameplay classes and a local HTTP mock server. Paid/live model service, Windows frozen-package execution and original-resource gameplay require separate acceptance.

## Validation

- RB17.1–RB17.5 focused regression: 60 cases, including the 26 RB17 foundation cases.
- Windows packaging runs the RB17 suite before producing the portable player.
- Full local regression: 633 cases, 632 passed and one skipped (Python 3.12, headless SDL, native renderer built).
