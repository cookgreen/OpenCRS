# OpenCRS RB18 Alpha — Autonomous Multi-Agent Commander

RB18 adds an optional, entirely local command staff to the RB17.5 co-commander. This is a deterministic four-officer game AI, not four remote LLM instances. Ordinary skirmish controls, fixed squad roles, optional LLM proposals, and independent stock AI allies remain available.

## Launch and controls

Double-click the portable Windows player, `OpenCRS.exe`. Place your legally acquired game MIX archives under `assets/mix` for supported stock skirmishes, or choose the built-in asset-free prototype.

1. Open Co-Commander with **F7** and select **STAFF** in its top-right corner.
2. Read the officer preview, then select **ENABLE COUNCIL** to start five-second simulated-time decision cycles. Enablement alone never grants spending authority.
3. Return to Co-Commander, select a squad, cycle its role to **AUTO**, and delegate eligible selected combat units using **F11**. Only AUTO squads may receive council-assigned missions; manual roles are unchanged.
4. Optionally select **GRANT 1000 CR** on the staff page to authorize up to 1,000 credits of gross production commitments, subject to the reserve and eligibility checks below.
5. Use **REVOKE BUDGET** to stop future automatic purchases, **DISABLE COUNCIL** to stop council missions and revoke its budget, or **F12** to release all squad authority and disable the council. Reselecting units immediately reclaims them.

A short `staff`, `council report` or `参谋部汇报` request is a read-only offline briefing. It cannot enable autonomous control or grant spending authority.

## Four officers, one arbiter

| Officer | Inputs / recommendations |
| --- | --- |
| Economy | Own credits, unpaid production commitments, power, available legal production options, and force trends; prioritizes power, useful economy/infrastructure and reinforcement. |
| Intelligence | Current player/team-visible contacts, base threats, concealed terrain and bounded RB17.4 memory; recommends observing or reconnaissance without reading concealed enemies. |
| Tactics | Authorized squad sizes, idle units, roles, and compatibility with visible contacts; recommends allocating AUTO squads to defense, assault, scouting, or reserve. |
| Strategy | Reconciles the three officer reports: visible danger takes precedence over logistics, reinforcement, visible pressure, reconnaissance and development. It may recommend asking the independent AI ally for defense, which still needs a normal player-approved support request. |

The four officers operate on frozen plain-data reports. They cannot mutate the world or issue arbitrary orders. Every five simulated seconds, the staff coordinator arbitrates one objective, one mission per AUTO squad and at most one proposed production commitment. It retains the last 12 local journal entries and shows its current reasoning in the Staff panel. Decision cycles do not catch up in bursts; there are no background network calls.

The existing local squad loop issues orders only to live, eligible, idle delegated units. Explicit Defense, Assault, Scout and Reserve roles are unchanged. AUTO squads are inactive unless the council is enabled. Depending on observed conditions and available squads, the council allocates local defense, compatible attacks against visible contacts, or bounded reconnaissance. It keeps a defense squad when possible and does not interrupt existing player or AI unit orders. Scout search limits remain two per squad-control tick across all squads.

## Optional production authority

- Authorization is zero by default. Enabling the council does not spend credits.
- Explicitly granting 1,000 credits authorizes at most that total **gross quoted price** of newly queued jobs. Only one further job may be enqueued per council cycle; zero-priced jobs are never queued autonomously. Canceling a job does not replenish this budget.
- The council considers only existing offered, eligible normal production records and rechecks the exact spec, queue, quote, funds and remaining authority before enqueueing. Subtract existing unpaid staged production commitments and keep a 500-credit reserve **at time of authorization**. A player's later purchases or ordinary staged payments can still reduce available credits; normal game rules are unchanged.
- Automatic purchases yield to pending player/LLM plans, placement and explicit economy actions. No repairs, selling, capture, or automatic building placement. New units are not automatically delegated.
- The player can grant another budget after the previous authority is exhausted or explicitly revoked. The staff shows remaining authority and total gross commitments for the session.
- Revocation prevents future orders or purchases; it does not cancel orders or refund already-queued jobs.

## LLM, persistence and compatibility

The local staff does not contact a model. F9 still explicitly requests a constrained plan; F10 still approves only one revalidated choice. When enabled, a bounded staff report of own-side facts, role assignments and current objective accompanies that explicit request. No hidden enemy state or raw unit references are sent.

RB16 V3 retail checkpoints and older compatible formats are unchanged. Strategy memory is restored as in RB17.5; RB18 staff mode, production authorization, delegated squads, pending plans, current council decisions and journal are session-local and never restored. Ordinary production jobs and movement/combat orders are saved by the existing engine. The optional AI ally remains limited to stock skirmishes with at least three distinct starts. RB18 is available in the stock skirmish and asset-free prototype, not campaigns.

## Validation

The RB18 suite covers officer conflict resolution, bounded cadence and journal, AUTO squad permissions, busy/manual/Reserve precedence, approval-only staff reports, explicit budget, normal staged production, stale quotes, reserve checks, no duplicate queues, no network calls, release/reset, visible-only data and clickable staff panel. Real-model, Windows frozen executable and original-resource acceptance remain separate.

- Local full regression: 648 cases, 647 passed, one skipped, no failures; the 15 new RB18 cases passed. Python 3.12, headless SDL, native renderer. Source-runtime packaged-entry self-test also passed using the unchanged repository logo and build-script-generated icon. Windows frozen executable remains a CI acceptance task.
