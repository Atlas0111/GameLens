# Foundation experiment treatment batch (E06–E12)

Consolidates existing E06 and E07 commits and adds five isolated mechanisms in one PR. Original enrollment, follow-up, MDE and sample plans unchanged. E02/E03 remain held; no approval of protocol amendments.

| Experiment | Mechanism | Limitation |
| --- | --- | --- |
| E08 | First combat win each day triggers candidate daily quest gold 50 vs 55; actual ledger, not combat XP multiplier | No dedicated solo quest completion telemetry; source reference is quest_reward |
| E09 | Single consented dormant-player message, open or opt-out, open-day activity odds multiplier | Hypothetical response; no external notification delivery |
| E10 | Frozen pre-rollout nonmember server populations; recommendations increase actual join probability | Social overlay does not causally change subsequent activity; primary active-day effect not modeled |
| E11 | Low device-tier assignment; optimized crash probability and latency sample | Conditional observed-session estimand unresolved; no ITT efficacy claim |
| E12 | Isolated campaign cap 40 before Nov 1; 50 at once vs 45 then 50 at day 14 | Candidate availability overlay, not canonical game version/catalog change |

Preassignment history defines cluster membership. Eligible accounts must still be within the initial age-limited observation at anchor (end equal to anchor allowed); extend frozen members independently of arm. E07 same boundary fix prevents replay from introducing previously unobserved preassignment days. Both arm availability and qualification tested. Full history/assignment availability telemetry, interference, statistical power, cluster-robust uncertainty, guardrails, scenario calibration and canonical production remain open.

One combined validator with focused mechanism tests and 180-account independent populations per experiment; report sparse or zero outcomes without forced counts. Existing E06/E07 tests retained. No raw rosters, events or truth artifacts uploaded. Candidate numeric assumptions explicitly in config. The E10 focused test checks cluster allocation and treatment window, not observed guild join effect; E12 focused test checks availability schedule, not population effect. No formal freeze.
