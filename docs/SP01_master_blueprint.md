# SP01 — Product Requirements / Master Blueprint
Status: review candidate. Decision baseline: 8 flagship cases, no role-based navigation, independent repository, GitHub Actions and Cloudflare Pages.

## Product requirements
Users can inspect business trends, diagnose player/product friction, reproduce evidence and evaluate decisions. Landing page prioritizes business context and selected insights, not recruiting personas. All public copy in English. Simulated, external and hypothetical evidence labeled at point of use. Internal audience coverage: game data, BI, product, monetization, live operations and growth analysts.

## Business domains
| ID | Domain | Marts | Cases | Decision |
| --- | --- | --- | --- | --- |
| M01 | Executive Intelligence | mart_executive_kpi | C01,C08 | Business performance and incident triage |
| M02 | Player Lifecycle | mart_player_daily,mart_player_lifetime,mart_retention_cohort | C02 | Retention and reactivation |
| M03 | Product & FTUE | mart_ftue_funnel,mart_feature_adoption | C03 | Activation and feature discovery |
| M04 | Gameplay & Progression | mart_level_performance,mart_progression_daily | C03,C05 | Difficulty and content pacing |
| M05 | Monetization | mart_revenue_daily,mart_monetization_sku,mart_purchase_funnel | C01 | Conversion and receipts |
| M06 | Live Operations | mart_liveops_event,mart_season_performance | C04 | Incremental event value |
| M07 | Game Economy | mart_economy_daily | C05 | Resource supply and progression |
| M08 | Growth & Acquisition | mart_acquisition_cohort | C06 | Channel economics |
| M09 | Social & Multiplayer | mart_social_daily | C07 | Cooperative engagement |
| M10 | Player Experience | mart_experience_daily | C07,C08 | Reliability and friction |
| M11 | Forecasting & Planning | mart_forecast_inputs | C08,C06 | Forecast and scenario planning |
| M12 | Experimentation | mart_experiment_outcomes | C01,C02,C03,C04,C05,C07 | Valid intervention decisions |

## Non-goals
No real game client, live personal data, gambling, trading, production service SLA, uncontrolled arbitrary BI queries, or unverified results. No second canonical universe. Separate statistical scenarios may exist only as isolated validation fixtures.

## Delivery dependencies
P0 contracts and design -> P1 simulator/raw/core -> P2 semantic/marts -> P3 BI -> P4 cases, experiments, predictive methods -> P5 public releases. Each milestone accepts evidence, not number of files. Scope changes via ADR and versioned contracts.

## Presentation scope (ADR-0005)
One compact four-page native Power BI report for BI capability demonstration. Web remains the primary public portfolio across all 12 domains and 8 cases. No Power BI Service deployment requirement.

## Acceptance
Every domain has a decision, mart, metrics and planned test; every case has a single business question and decision; each experiment has a preregistration. Public site exposes approved aggregates only. Phase 0 freeze requires feasibility and sign-off; see gate.
