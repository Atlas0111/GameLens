# SP11 — Experiment Protocol Registry

All 12 are preregistration drafts, not experiments run. MDE and SD/baseline are planning assumptions; 80% power, two-sided alpha .05, fixed horizon, equal arms. Binary normal approximation; mean n=ceil(2*(z.975+z.8)^2*SD^2/MDE^2). Cluster planning DE=1+(m−1)ICC, minimum 20 servers/arm, validate by simulation of actual sizes, unequal clusters and recruitment. Guardrails use signed tolerable treatment-control change; negative means lower bound must exceed negative margin, positive means upper bound below positive margin. Holm control for guardrail family. No primary success claim if invalid SRM p<.001, contamination, insufficient maturity or missing outcomes; investigate A/A, covariate balance, logging loss. Nonexposure remains ITT. Stop for severe harm per predeclared operational rule; no unplanned efficacy peeking. CUPED only pre-assignment covariates, unavailable for new accounts.

| ID | Topic | Unit | Primary metric | MDE | IID n/arm | Cluster servers/arm | Follow-up days |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E01 | Simplified tutorial | player | d7_retention | 0.03 | 3313 | — | 7 |
| E02 | Early level difficulty | player | d7_retention | 0.035 | 2776 | — | 7 |
| E03 | First purchase bundle | player | experiment_net_receipts_per_eligible | 0.4 | 2453 | — | 14 |
| E04 | Store SKU pricing | player | experiment_net_receipts_per_eligible | 0.65 | 3716 | — | 30 |
| E05 | Store navigation | player | first_purchase_d14 | 0.012 | 5762 | — | 14 |
| E06 | Battle pass reward design | player | experiment_net_receipts_per_eligible | 0.8 | 3532 | — | 30 |
| E07 | Event incrementality | server | experiment_net_receipts_per_eligible | 0.75 | 2791 | 84 | 28 |
| E08 | Currency reward tuning | player | progression_milestone_d14 | 0.04 | 2286 | — | 14 |
| E09 | Reactivation notification | player | reactivation_rate | 0.02 | 3213 | — | 14 |
| E10 | Guild discovery | server | experiment_active_days | 0.4 | 883 | 27 | 14 |
| E11 | Client optimization | player | crash_free_player_rate | 0.015 | 3470 | — | 7 |
| E12 | Content cadence | server | experiment_active_days | 0.6 | 1091 | 33 | 28 |

## E01 — Simplified tutorial

**Eligibility:** new accounts before tutorial

**Control:** current tutorial

**Treatment:** remove redundant tutorial step

**Enrollment Start:** 2024-02-01

**Enrollment End:** 2024-03-15

**Unit:** player

**Layer:** independent FTUE layer

**Primary Metric:** d7_retention

**Baseline Or Sd:** 0.24

**Mde:** 0.03

**Guardrails:** [{'metric_id': 'tutorial_completion_rate', 'max_adverse_change': -0.02}, {'metric_id': 'crash_free_player_rate', 'max_adverse_change': -0.005}]

**Assignment:** stable salted hash of experiment and unit; stratify by region/device or server size; freeze eligible set before assignment

**Estimator:** ITT risk difference

**Decision Rule:** Ship only if 95% CI lower bound > 0, point estimate meets MDE and all adverse guardrail bounds pass; invalid or underpowered = inconclusive; negative harm = rollback; otherwise iterate or hold.


## E02 — Early level difficulty

**Eligibility:** new accounts reaching level 3 before assignment

**Control:** baseline level difficulty

**Treatment:** reduce level 3–5 difficulty

**Enrollment Start:** 2024-04-01

**Enrollment End:** 2024-05-15

**Unit:** player

**Layer:** FTUE layer mutually exclusive E01

**Primary Metric:** d7_retention

**Baseline Or Sd:** 0.3

**Mde:** 0.035

**Guardrails:** [{'metric_id': 'content_exhaustion_rate', 'max_adverse_change': 0.03}, {'metric_id': 'level_win_rate', 'max_adverse_change': 0.15}]

**Assignment:** stable salted hash of experiment and unit; stratify by region/device or server size; freeze eligible set before assignment

**Estimator:** ITT risk difference

**Decision Rule:** Ship only if 95% CI lower bound > 0, point estimate meets MDE and all adverse guardrail bounds pass; invalid or underpowered = inconclusive; negative harm = rollback; otherwise iterate or hold.


## E03 — First purchase bundle

**Eligibility:** active never-payers before offer

**Control:** existing store catalog

**Treatment:** optional transparent starter bundle

**Enrollment Start:** 2024-06-01

**Enrollment End:** 2024-07-15

**Unit:** player

**Layer:** commerce layer

**Primary Metric:** experiment_net_receipts_per_eligible

**Baseline Or Sd:** 5.0

**Mde:** 0.4

**Guardrails:** [{'metric_id': 'd7_retention', 'max_adverse_change': -0.02}, {'metric_id': 'refund_order_rate', 'max_adverse_change': 0.01}]

**Assignment:** stable salted hash of experiment and unit; stratify by region/device or server size; freeze eligible set before assignment

**Estimator:** ITT mean difference with Welch/cluster-free unit bootstrap

**Decision Rule:** Ship only if 95% CI lower bound > 0, point estimate meets MDE and all adverse guardrail bounds pass; invalid or underpowered = inconclusive; negative harm = rollback; otherwise iterate or hold.


## E04 — Store SKU pricing

**Eligibility:** eligible store users before exposure

**Control:** standard cosmetic price

**Treatment:** lower fixed cosmetic price

**Enrollment Start:** 2024-09-01

**Enrollment End:** 2024-09-30

**Unit:** player

**Layer:** commerce layer mutually exclusive E03/E05

**Primary Metric:** experiment_net_receipts_per_eligible

**Baseline Or Sd:** 10.0

**Mde:** 0.65

**Guardrails:** [{'metric_id': 'd7_retention', 'max_adverse_change': -0.02}, {'metric_id': 'refund_order_rate', 'max_adverse_change': 0.01}]

**Assignment:** stable salted hash of experiment and unit; stratify by region/device or server size; freeze eligible set before assignment

**Estimator:** ITT mean difference with Welch/cluster-free unit bootstrap

**Decision Rule:** Ship only if 95% CI lower bound > 0, point estimate meets MDE and all adverse guardrail bounds pass; invalid or underpowered = inconclusive; negative harm = rollback; otherwise iterate or hold.


## E05 — Store navigation

**Eligibility:** eligible active users before store entry

**Control:** current navigation

**Treatment:** simplified catalog categories

**Enrollment Start:** 2024-10-15

**Enrollment End:** 2024-11-15

**Unit:** player

**Layer:** commerce layer, never-payers only

**Primary Metric:** first_purchase_d14

**Baseline Or Sd:** 0.05

**Mde:** 0.012

**Guardrails:** [{'metric_id': 'checkout_success_rate', 'max_adverse_change': -0.01}, {'metric_id': 'd7_retention', 'max_adverse_change': -0.02}]

**Assignment:** stable salted hash of experiment and unit; stratify by region/device or server size; freeze eligible set before assignment

**Estimator:** ITT risk difference

**Decision Rule:** Ship only if 95% CI lower bound > 0, point estimate meets MDE and all adverse guardrail bounds pass; invalid or underpowered = inconclusive; negative harm = rollback; otherwise iterate or hold.


## E06 — Battle pass reward design

**Eligibility:** season-eligible active accounts

**Control:** standard reward ladder

**Treatment:** cosmetic reward ladder revision

**Enrollment Start:** 2024-11-01

**Enrollment End:** 2024-11-30

**Unit:** player

**Layer:** season layer; no shared reward spillover

**Primary Metric:** experiment_net_receipts_per_eligible

**Baseline Or Sd:** 12.0

**Mde:** 0.8

**Guardrails:** [{'metric_id': 'source_sink_ratio', 'max_adverse_change': 0.15}, {'metric_id': 'd7_retention', 'max_adverse_change': -0.02}]

**Assignment:** stable salted hash of experiment and unit; stratify by region/device or server size; freeze eligible set before assignment

**Estimator:** ITT mean difference with Welch/cluster-free unit bootstrap

**Decision Rule:** Ship only if 95% CI lower bound > 0, point estimate meets MDE and all adverse guardrail bounds pass; invalid or underpowered = inconclusive; negative harm = rollback; otherwise iterate or hold.


## E07 — Event incrementality

**Eligibility:** pre-event eligible server populations

**Control:** no optional event

**Treatment:** optional event available

**Enrollment Start:** 2025-01-10

**Enrollment End:** 2025-01-10

**Unit:** server

**Layer:** world layer; event 14d + post 14d

**Primary Metric:** experiment_net_receipts_per_eligible

**Baseline Or Sd:** 10.0

**Mde:** 0.75

**Guardrails:** [{'metric_id': 'experiment_active_days', 'max_adverse_change': -0.3}, {'metric_id': 'non_event_receipt_delta', 'max_adverse_change': -0.5}]

**Assignment:** stable salted hash of experiment and unit; stratify by region/device or server size; freeze eligible set before assignment

**Estimator:** ITT mean difference with cluster-level inference

**Decision Rule:** Ship only if 95% CI lower bound > 0, point estimate meets MDE and all adverse guardrail bounds pass; invalid or underpowered = inconclusive; negative harm = rollback; otherwise iterate or hold.


## E08 — Currency reward tuning

**Eligibility:** eligible players below level 10

**Control:** baseline quest reward

**Treatment:** increase soft currency quest reward by 10%

**Enrollment Start:** 2025-02-01

**Enrollment End:** 2025-03-15

**Unit:** player

**Layer:** economy layer; personal nontradeable resources

**Primary Metric:** progression_milestone_d14

**Baseline Or Sd:** 0.35

**Mde:** 0.04

**Guardrails:** [{'metric_id': 'currency_balance_p90', 'max_adverse_change': 500.0}, {'metric_id': 'd7_retention', 'max_adverse_change': -0.02}]

**Assignment:** stable salted hash of experiment and unit; stratify by region/device or server size; freeze eligible set before assignment

**Estimator:** ITT risk difference

**Decision Rule:** Ship only if 95% CI lower bound > 0, point estimate meets MDE and all adverse guardrail bounds pass; invalid or underpowered = inconclusive; negative harm = rollback; otherwise iterate or hold.


## E09 — Reactivation notification

**Eligibility:** consented dormant accounts before campaign

**Control:** no message

**Treatment:** single opt-in return message

**Enrollment Start:** 2025-09-01

**Enrollment End:** 2025-09-15

**Unit:** player

**Layer:** CRM layer; no coercive rewards

**Primary Metric:** reactivation_rate

**Baseline Or Sd:** 0.08

**Mde:** 0.02

**Guardrails:** [{'metric_id': 'experiment_optout_rate', 'max_adverse_change': 0.01}, {'metric_id': 'experiment_active_days', 'max_adverse_change': -0.2}]

**Assignment:** stable salted hash of experiment and unit; stratify by region/device or server size; freeze eligible set before assignment

**Estimator:** ITT risk difference

**Decision Rule:** Ship only if 95% CI lower bound > 0, point estimate meets MDE and all adverse guardrail bounds pass; invalid or underpowered = inconclusive; negative harm = rollback; otherwise iterate or hold.


## E10 — Guild discovery

**Eligibility:** eligible nonmembers in preassigned servers

**Control:** existing guild directory

**Treatment:** guild discovery recommendations

**Enrollment Start:** 2025-10-01

**Enrollment End:** 2025-10-01

**Unit:** server

**Layer:** world layer; server-isolated guilds

**Primary Metric:** experiment_active_days

**Baseline Or Sd:** 3.0

**Mde:** 0.4

**Guardrails:** [{'metric_id': 'd7_retention', 'max_adverse_change': -0.02}, {'metric_id': 'support_ticket_rate', 'max_adverse_change': 0.01}]

**Assignment:** stable salted hash of experiment and unit; stratify by region/device or server size; freeze eligible set before assignment

**Estimator:** ITT mean difference with cluster-level inference

**Decision Rule:** Ship only if 95% CI lower bound > 0, point estimate meets MDE and all adverse guardrail bounds pass; invalid or underpowered = inconclusive; negative harm = rollback; otherwise iterate or hold.


## E11 — Client optimization

**Eligibility:** eligible device tier accounts before session

**Control:** standard client

**Treatment:** optimized rendering flag

**Enrollment Start:** 2025-05-01

**Enrollment End:** 2025-05-14

**Unit:** player

**Layer:** technical layer; stable device compatibility

**Primary Metric:** crash_free_player_rate

**Baseline Or Sd:** 0.94

**Mde:** 0.015

**Guardrails:** [{'metric_id': 'latency_p95', 'max_adverse_change': 20.0}, {'metric_id': 'd7_retention', 'max_adverse_change': -0.02}]

**Assignment:** stable salted hash of experiment and unit; stratify by region/device or server size; freeze eligible set before assignment

**Estimator:** ITT risk difference

**Decision Rule:** Ship only if 95% CI lower bound > 0, point estimate meets MDE and all adverse guardrail bounds pass; invalid or underpowered = inconclusive; negative harm = rollback; otherwise iterate or hold.


## E12 — Content cadence

**Eligibility:** eligible preassigned server populations

**Control:** one release batch

**Treatment:** staggered content release

**Enrollment Start:** 2025-11-01

**Enrollment End:** 2025-11-01

**Unit:** server

**Layer:** world layer mutually exclusive E07/E10

**Primary Metric:** experiment_active_days

**Baseline Or Sd:** 5.0

**Mde:** 0.6

**Guardrails:** [{'metric_id': 'content_exhaustion_rate', 'max_adverse_change': 0.03}, {'metric_id': 'd7_retention', 'max_adverse_change': -0.02}]

**Assignment:** stable salted hash of experiment and unit; stratify by region/device or server size; freeze eligible set before assignment

**Estimator:** ITT mean difference with cluster-level inference

**Decision Rule:** Ship only if 95% CI lower bound > 0, point estimate meets MDE and all adverse guardrail bounds pass; invalid or underpowered = inconclusive; negative harm = rollback; otherwise iterate or hold.

## Validation library
Independent A/A, null, harmful, beneficial, heterogeneous, novelty, SRM and underpowered fixtures; repeated simulation report Monte Carlo SE and CI coverage/type-I error. For cluster experiments aggregate by randomization unit or use explicitly weighted cluster estimator and randomization inference. Primary outcome assignment anchor overrides registration-based dashboard labels; define unit-level outcome schema in Phase 1. Guardrail feasibility and cluster power are open gate items. Observational DiD/IPW/matching only if assumptions and overlap diagnostics are documented; no claim of causal identification by default.
