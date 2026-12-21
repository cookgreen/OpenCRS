# OpenCRS RB19 Alpha — Operations & Logistics / Battle Lab

RB19 extends RB18's optional offline command staff. Operates through the same game-world, production, fog, weapon, movement and team rules. No network or proprietary assets are bundled. RB18 is the historical baseline; the following changes supersede its fixed production grant and single-lane logistics limit.

## In-game operation

Double-click the RB19 portable Windows player and select Skirmish; use your own legally acquired MIX files or the built-in prototype. Press F7, open **STAFF**, and explicitly enable the council. Existing RB17/18 squad and LLM controls remain.

- **DOCTRINE** cycles Balanced, Guard, Advance, Recon. Base threats and power/credit shortages still take priority. Guard keeps AUTO troops in defense; Advance may engage visible contacts with sufficient forces; Recon allocates an available scout. Fixed-role squads and ongoing orders retain authority.
- **LIMIT** selects 1,000, 3,000 or 5,000 credits while remaining authorization is zero. Selecting a limit does not grant funds; grant explicitly on the next button. Revocation, gross commitment accounting and the 500-credit reserve check remain.
- **ALLOW LOGISTICS** is a separate, default-off permission for jobs created prospectively by the council itself. Every completion is matched by exact job identity, never just by unit/building type. Manual jobs, units already on the map, allies, engineers, harvesters, selected units and restored jobs are not enlisted by logistics.
- With logistics enabled, up to one affordable job in each of the three distinct production lanes may be committed per five-second council cycle. Quotes, ownership, eligibility, queue, unpaid commitments, budget and reserve are rechecked per job. The economy officer now prioritizes missing infrastructure ahead of repeated infantry when reinforcing away from immediate threats.
- A one-second bounded placement check handles only ready council-owned structures, trying at most eight near-base legal origins in the existing placement system. Manual placement, active player actions and pending player/LLM plans take priority. A successfully completed eligible combat unit may join the least-populated explicitly AUTO squad, subject to the existing 16-member cap. If no authorized AUTO slot is available, the unit remains manual.
- **STOP LOGISTICS**, council off, F12, checkpoint load or reset revokes prospective logistics authority and forgets outstanding job identities. Existing jobs and unit orders remain; player selection always reclaims units. Neither the new doctrine, budget tier, council state nor logistics permission is persisted.

## Battle Lab

The developer harness uses the old asset-free engine prototype sprites and BuildSpecs, mapping them to stock controller identifiers for testing. It runs a synthetic 28 × 28 flat four-house match through real World, BaseController, staged ProductionPolicy, Transport, StockAI, shared Intelligence, MatchSession and CoCommander classes. The player/staff and independent AI ally fight two allied AI opponents. It does **not** load an original retail map or use original copyrighted art. Every side starts with 8,000 credits and three units plus base infrastructure; finite ore is present.

The harness explicitly scripts a simulated player enabling staff/logistics, selecting AUTO squads, choosing a grant size, renewing authorization, selecting Advance doctrine and approving a mock model's offered allied support option. The mock never contacts a remote provider. The player-visible state alone reaches the staff; observer frames temporarily draw the complete world, restoring player fog before simulation continues. Scoreboard metrics are observer-only.

From the repository root, with installed project dependencies, use:

```sh
python -m tools.rb19_battle_lab --seconds 180 --frame-every 1 --budget 3000 --output battle-lab-rb19
```

For a repeat without screenshots, append `--no-frames` and use an empty output directory. Outputs include JSON time series, actual rendered PNG sequence, final frame and player-fog frame at 60 simulated seconds (if reached). The tool accepts 1–600 simulated seconds, 1–30 seconds per sampled frame and the three budget sizes.

## Measured acceptance

Final RB19 run (0.1s simulation step, 3,000-credit grant, 180-second cap):
- Natural team defeat at 80.9 simulated seconds; 46 peak live units across all four houses.
- 17 council cycles, 5,050 credits of gross committed staff production; 5 staff-built structures placed and 10 combat reinforcements enlisted.
- 389 of 784 cells explored; both explicit mock model support proposals approved.
- Two opponents survived with 17 and 16 units and 7 structures each. Player and ally eliminated. The AI ally, opponent AI and actual economy/production ran independently.
- No-render repeat reproduced every recorded sample, final state and scripted action exactly; 4.847s wall time for that repeat, versus 15.431s for capture run (including PNG rendering). These are measured on this headless environment, not interactive FPS.
- Earlier development runs ended in defeat at 106.8s (initial policy, 1,000 grant) and 69.0s (intermediate policy, 3,000 grant). These differ in both authority and code, so are development observations, not controlled A/B evidence. The final run improved construction throughput but did not improve survival relative to the earliest run.

The defeat is an actionable finding: staff production cadence and limited forces remain weaker than the two independently developing hostile controllers. No automatic real LLM, original-resource gameplay, multiplayer or Windows frozen-build performance claim is made from this harness.

- Full local regression: **658 tests**, 657 passed, one skipped, zero failures, including all 10 new RB19 cases. Python 3.12, headless SDL, native renderer. Compilation and Git whitespace checks passed.
