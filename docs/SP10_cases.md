# SP10 — Flagship Case Registry

Eight cases only. Each uses canonical data, one central decision, explicit alternative explanations, reproducible SQL/optional Python, 5–10 meaningful visuals, executive summary, robustness, limits, decision memo and post-release measurement plan. No findings are authored before computation.

## C01 — Revenue Growth & Monetization Strategy

**Stakeholder:** Monetization lead

**Question:** After a shop update, which driver explains booking change and which offer merits further rollout?

**Domains:** M01, M05

**Experiments:** E03, E04, E05

**Metrics:** gross_bookings, net_receipts, payer_rate, arppu, orders_per_payer, aov, refund_order_rate, sku_revenue_share

**Methods:** Activity, conversion, frequency and basket decomposition; isolate SKU mix and high-spend sensitivity; use E03–E05 for causal claims.

**Validation:** Revenue bridge with exact residual zero; compare 28-day windows, matched weekdays and cohort mix; report active-order exceptions.

**Decision:** Retain or revise offers using ITT net receipts and refund/retention guardrails.

**Deliverables:** executive_summary.md, analysis.sql, analysis.py (where required), figures.json, results.json, decision_memo.md, reproduction.md


## C02 — Player Lifecycle, Retention & Churn

**Stakeholder:** Product lead

**Question:** Which lifecycle friction is actionable for sustained engagement?

**Domains:** M02

**Experiments:** E01, E09

**Metrics:** d1_retention, d7_retention, d30_retention, activation_rate, churn_proxy_rate, reactivation_rate, median_time_to_churn

**Methods:** Registration cohorts; censor-aware survival; out-of-time churn model; randomized recall vs holdout.

**Validation:** Separate never activated and dormant; feature cutoff before outcome; calibration and precision at contact budget.

**Decision:** Prioritize activation or eligible recall based on validated incremental return, not predicted risk alone.

**Deliverables:** executive_summary.md, analysis.sql, analysis.py (where required), figures.json, results.json, decision_memo.md, reproduction.md


## C03 — FTUE, Gameplay & Progression Optimization

**Stakeholder:** Game design lead

**Question:** Which early-game friction should be reduced without trivializing progression?

**Domains:** M03, M04

**Experiments:** E01, E02

**Metrics:** tutorial_step_conversion, time_to_value_24h, feature_adoption_d7, level_win_rate, retry_rate, d7_retention, progression_milestone_d14

**Methods:** Ordered step funnels, competing abandonment, difficulty by level/version and skill proxy; E01/E02 independent eligibility.

**Validation:** D0–D1 mature cohorts; no repeated-player independent tests; observe content exhaustion and guardrails.

**Decision:** Ship only if retention improves and progression guardrails pass.

**Deliverables:** executive_summary.md, analysis.sql, analysis.py (where required), figures.json, results.json, decision_memo.md, reproduction.md


## C04 — LiveOps Incrementality & Content Strategy

**Stakeholder:** LiveOps lead

**Question:** Does the season/event create durable incremental value rather than displace spend?

**Domains:** M06, M04

**Experiments:** E06, E07, E12

**Metrics:** event_participation_rate, pass_purchase_rate, pass_gross_bookings, event_incremental_receipts, non_event_receipt_delta, content_exhaustion_rate, post_event_active_rate

**Methods:** Randomized holdout, event and post-event windows, total vs SKU-specific receipts; observational event study only as supporting evidence.

**Validation:** Include nonparticipants in ITT; cluster if shared world; check pretrends, content availability and seasonal overlap.

**Decision:** Choose event cadence and reward design using full-window incrementality.

**Deliverables:** executive_summary.md, analysis.sql, analysis.py (where required), figures.json, results.json, decision_memo.md, reproduction.md


## C05 — Virtual Economy & Progression Balancing

**Stakeholder:** Economy designer

**Question:** Can an adjustment restore progression pacing without resource oversupply?

**Domains:** M07, M04

**Experiments:** E08

**Metrics:** currency_sources, currency_sinks, source_sink_ratio, currency_balance_p90, resource_shortage_rate, progression_milestone_d14

**Methods:** Ledger identity; balances by tenure; source/sink decomposition; counterfactual parameter sweep; E08.

**Validation:** No negative inventory; separate currencies; detect heavy-tail balances; report simulation-only conclusions.

**Decision:** Choose reward/sink configuration subject to progression and retention constraints.

**Deliverables:** executive_summary.md, analysis.sql, analysis.py (where required), figures.json, results.json, decision_memo.md, reproduction.md


## C06 — User Acquisition, LTV & Growth Economics

**Stakeholder:** Growth lead

**Question:** Which acquisition budget allocation is defensible under uncertain LTV?

**Domains:** M08, M11

**Experiments:** 

**Metrics:** cpi, cac, ltv_d30, ltv_d90, roas_d90, payback_day, marketing_spend

**Methods:** Mature install cohorts, temporal LTV prediction, cost reconciliation, budget scenarios with diminishing returns assumptions.

**Validation:** Separate first-install and account anchors; organic no paid ROAS; no causal channel claim; sensitivity to cost and LTV.

**Decision:** Recommend conditional budget scenarios, not proven marginal ROI.

**Deliverables:** executive_summary.md, analysis.sql, analysis.py (where required), figures.json, results.json, decision_memo.md, reproduction.md


## C07 — Player Experience & Social Engagement

**Stakeholder:** Product and engineering leads

**Question:** Which interventions improve sustained participation by reducing technical and social friction?

**Domains:** M09, M10

**Experiments:** E10, E11

**Metrics:** guild_participation_rate, coop_participation_rate, crash_free_player_rate, latency_p95, support_ticket_rate, d7_retention

**Methods:** Reliability segmented by version/device; social participation by eligibility; compare independent E10/E11 interventions.

**Validation:** Do not interpret guild association as causal; cluster interference checks; missing crash telemetry sensitivity.

**Decision:** Rank technical remediation and social discovery interventions on evidence and cost.

**Deliverables:** executive_summary.md, analysis.sql, analysis.py (where required), figures.json, results.json, decision_memo.md, reproduction.md


## C08 — Business Performance, Forecasting & Root Cause Analysis

**Stakeholder:** Executive team

**Question:** What caused an unexpected receipts decline and what is the revised outlook?

**Domains:** M01, M10, M11

**Experiments:** 

**Metrics:** dau, net_receipts, arpdau, payment_success_rate, forecast_mae, forecast_wape, forecast_bias, forecast_interval_coverage

**Methods:** Anomaly alerts; reconcile payment ledger and driver bridge; rolling-origin baseline versus candidate forecasts; scenarios.

**Validation:** Exclude future information; report outage onset uncertainty; known-future calendar only; show interval coverage.

**Decision:** Escalate incident, prioritize mitigation, revise forecast with uncertainty.

**Deliverables:** executive_summary.md, analysis.sql, analysis.py (where required), figures.json, results.json, decision_memo.md, reproduction.md
