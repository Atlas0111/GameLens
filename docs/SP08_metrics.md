# SP08 — Metric Dictionary

Authoritative draft: `contracts/metrics.json`. All metrics use UTC, zero denominator null, approved dimensions only, same as_of/release ID. Source mart is logical serving model; underlying inputs must be retained at correct grain. Monetary inputs cents, display USD. Sum additive quantities only; ratios recompute numerator and denominator; distinct counts cannot be summed; percentiles recompute from appropriate observations; snapshots select end day; estimates never sum.

| Domain | Metric | Definition | Source mart | Aggregation |
| --- | --- | --- | --- | --- |
| M01 | dau | Distinct players with qualified gameplay on UTC day | mart_player_daily | distinct |
| M01 | wau | Distinct qualified players in trailing 7 days | mart_player_daily | distinct |
| M01 | mau | Distinct qualified players in trailing 30 days | mart_player_daily | distinct |
| M01 | new_players | Count accounts created in window | mart_player_daily | sum |
| M01 | returning_players | Distinct active players registered before window start | mart_player_daily | distinct |
| M01 | stickiness | DAU / trailing 30-day MAU (same end day) | mart_player_daily | ratio |
| M01 | gross_bookings | Sum settled gross_minor excluding refunds | mart_revenue_daily | sum |
| M01 | net_receipts | Gross less refunds, tax net of reversals and fees net of reversals | mart_revenue_daily | sum |
| M01 | arpdau | Daily net receipts / DAU | mart_executive_kpi | ratio |
| M02 | sessions | Count valid sessions | mart_player_daily | sum |
| M02 | sessions_per_dau | Valid sessions / DAU | mart_player_daily | ratio |
| M02 | playtime_minutes | Sum validated foreground active seconds / 60 | mart_player_daily | sum |
| M02 | minutes_per_active | Playtime minutes / distinct active players | mart_player_daily | ratio |
| M02 | active_days_per_player | Active player-days / eligible players | mart_player_daily | ratio |
| M02 | d1_retention | Exact D1 active / D1-mature registrations | mart_retention_cohort | ratio |
| M02 | d3_retention | Exact D3 active / D3-mature registrations | mart_retention_cohort | ratio |
| M02 | d7_retention | Exact D7 active / D7-mature registrations | mart_retention_cohort | ratio |
| M02 | d14_retention | Exact D14 active / D14-mature registrations | mart_retention_cohort | ratio |
| M02 | d30_retention | Exact D30 active / D30-mature registrations | mart_retention_cohort | ratio |
| M02 | rolling_d7_to_d30 | Any activity D7–D30 / D30-mature registrations | mart_retention_cohort | ratio |
| M02 | activation_rate | D0–D1 first tutorial completion and first combat win / D1-mature registrations | mart_player_lifetime | ratio |
| M02 | dormancy_rate | Previously activated accounts with 7–29 inactive days / activated accounts as-of | mart_player_lifetime | ratio |
| M02 | churn_proxy_rate | Previously activated accounts with >=30 inactive days / activated accounts as-of | mart_player_lifetime | ratio |
| M02 | reactivation_rate | Eligible dormant or churn-proxy accounts returning within 14 days / eligible mature accounts | mart_player_lifetime | ratio |
| M02 | median_time_to_churn | Kaplan–Meier median time to first 30-day inactivity confirmation; censor at cut-off | mart_player_lifetime | distribution |
| M03 | tutorial_start_rate | Registrations starting tutorial D0–D1 / mature registrations | mart_ftue_funnel | ratio |
| M03 | tutorial_completion_rate | Registrations completing tutorial D0–D1 / mature registrations | mart_ftue_funnel | ratio |
| M03 | tutorial_step_conversion | Distinct players completing step / distinct players reaching step in ordered window | mart_ftue_funnel | ratio |
| M03 | tutorial_skip_rate | Distinct tutorial starters skipping any step / starters | mart_ftue_funnel | ratio |
| M03 | time_to_value_p50 | Median minutes registration to first combat win among achievers; report censoring separately | mart_ftue_funnel | distribution |
| M03 | time_to_value_24h | Players achieving first combat win within 24h / mature registrations | mart_ftue_funnel | ratio |
| M03 | feature_eligibles | Distinct accounts eligible for selected feature at anchor | mart_feature_adoption | distinct |
| M03 | feature_adoption_d7 | Eligible accounts using feature within 7 days / 7-day mature eligibles | mart_feature_adoption | ratio |
| M03 | feature_repeat_rate | Adopters using feature on >=2 days in 14-day window / mature adopters | mart_feature_adoption | ratio |
| M04 | level_attempts | Count valid level starts | mart_level_performance | sum |
| M04 | level_win_rate | Completed attempts / terminal attempts | mart_level_performance | ratio |
| M04 | level_fail_rate | Failed attempts / terminal attempts | mart_level_performance | ratio |
| M04 | level_abandon_rate | Abandoned attempts / terminal attempts | mart_level_performance | ratio |
| M04 | retry_rate | Players reattempting failed level within 24h / mature players failing | mart_level_performance | ratio |
| M04 | level_duration_p50 | Median duration of terminal attempts | mart_level_performance | distribution |
| M04 | attempts_to_first_win | Median attempts through first win among winners | mart_level_performance | distribution |
| M04 | progression_milestone_d14 | Eligible accounts reaching defined level 10 in 14 days / mature eligible accounts | mart_progression_daily | ratio |
| M04 | xp_per_active_day | Total earned XP / active player-days | mart_progression_daily | ratio |
| M04 | content_exhaustion_rate | Active players clearing all available campaign levels / active players | mart_progression_daily | ratio |
| M05 | refunds | Sum posted refund_minor | mart_revenue_daily | sum |
| M05 | tax_net | Sum tax_minor less refund tax reversals | mart_revenue_daily | sum |
| M05 | platform_fees_net | Sum fees including signed corrections less refund fee reversals | mart_revenue_daily | sum |
| M05 | paying_players | Distinct players with a settled order in period | mart_monetization_sku | distinct |
| M05 | payer_rate | Active players with settled order / active players in same window | mart_player_daily | ratio |
| M05 | arppu | Gross bookings / distinct paying players | mart_monetization_sku | ratio |
| M05 | orders | Count settled orders | mart_monetization_sku | sum |
| M05 | orders_per_payer | Settled orders / distinct paying players | mart_monetization_sku | ratio |
| M05 | aov | Gross bookings / settled orders | mart_monetization_sku | ratio |
| M05 | first_purchase_d14 | Registered players with first settled order in D0–D14 / mature registrations | mart_purchase_funnel | ratio |
| M05 | repeat_purchase_d30 | First payers with second settled order within 30 days / mature first payers | mart_purchase_funnel | ratio |
| M05 | store_visit_rate | Distinct active store visitors / active players | mart_purchase_funnel | ratio |
| M05 | offer_checkout_rate | Exposed players initiating checkout within 24h / mature exposed players | mart_purchase_funnel | ratio |
| M05 | checkout_success_rate | Successful checkout attempts / terminal checkout attempts | mart_purchase_funnel | ratio |
| M05 | refund_order_rate | Orders with any refund within 30 days / mature settled orders | mart_monetization_sku | ratio |
| M05 | top_1pct_payer_share | Gross spend of top ceil(1% of payers) / gross spend; stable player-id tie-break | mart_monetization_sku | distribution |
| M05 | sku_revenue_share | Selected SKU gross bookings / total gross bookings in same slice | mart_monetization_sku | ratio |
| M06 | event_participation_rate | Eligible players joining event / event eligible players | mart_liveops_event | ratio |
| M06 | event_completion_rate | Participants completing all required missions / participants | mart_liveops_event | ratio |
| M06 | reward_claim_rate | Eligible reward entitlements claimed / earned entitlements | mart_liveops_event | ratio |
| M06 | event_active_days | Total distinct player/event active days | mart_liveops_event | sum |
| M06 | pass_purchase_rate | Eligible season players purchasing pass / eligible season players | mart_season_performance | ratio |
| M06 | pass_completion_rate | Pass participants reaching final tier / participants | mart_season_performance | ratio |
| M06 | pass_gross_bookings | Settled gross bookings for pass SKUs | mart_season_performance | sum |
| M06 | post_event_active_rate | Participants active in 7 days after event / mature participants | mart_liveops_event | ratio |
| M06 | event_incremental_receipts | ITT difference in cumulative net receipts per assigned eligible unit x target eligible units | mart_experiment_outcomes | estimate |
| M06 | non_event_receipt_delta | ITT difference in non-event net receipts per assigned eligible unit | mart_experiment_outcomes | estimate |
| M07 | currency_sources | Sum positive currency credits by currency (no cross-currency sum) | mart_economy_daily | sum |
| M07 | currency_sinks | Absolute sum of debits by currency | mart_economy_daily | sum |
| M07 | currency_net_flow | Signed currency ledger sum | mart_economy_daily | sum |
| M07 | source_sink_ratio | Non-adjustment currency sources / non-adjustment sinks by currency | mart_economy_daily | ratio |
| M07 | currency_balance_total | Sum closing balances across players as-of by currency | mart_economy_daily | snapshot |
| M07 | currency_balance_p50 | Median player closing balance as-of by currency | mart_economy_daily | distribution |
| M07 | currency_balance_p90 | 90th percentile player closing balance as-of by currency | mart_economy_daily | distribution |
| M07 | item_sources | Sum acquired quantity per item type | mart_economy_daily | sum |
| M07 | item_sinks | Sum consumed quantity per item type | mart_economy_daily | sum |
| M07 | resource_shortage_rate | Insufficient-resource upgrade requests / all upgrade requests | mart_economy_daily | ratio |
| M08 | installs | Count distinct installation IDs | mart_acquisition_cohort | distinct |
| M08 | paid_installs | Count installs classified paid | mart_acquisition_cohort | distinct |
| M08 | marketing_spend | Sum daily modeled paid acquisition spend in USD cents | mart_acquisition_cohort | sum |
| M08 | cpi | Spend / paid installs for same channel/campaign/time | mart_acquisition_cohort | ratio |
| M08 | cac | Spend / attributed newly registered accounts | mart_acquisition_cohort | ratio |
| M08 | ltv_d30 | Cumulative D0–D30 net receipts / D30-mature registered cohort | mart_acquisition_cohort | ratio |
| M08 | ltv_d90 | Cumulative D0–D90 net receipts / D90-mature registered cohort | mart_acquisition_cohort | ratio |
| M08 | roas_d30 | D0–D30 net receipts of paid install cohort / corresponding cohort spend | mart_acquisition_cohort | ratio |
| M08 | roas_d90 | D0–D90 net receipts of paid install cohort / corresponding cohort spend | mart_acquisition_cohort | ratio |
| M08 | payback_day | First mature age when cumulative cohort net receipts >= matched cohort spend; else null | mart_acquisition_cohort | snapshot |
| M09 | guild_participation_rate | Active guild members / active players | mart_social_daily | ratio |
| M09 | guild_join_rate | Eligible nonmembers joining within 14 days / mature eligible nonmembers | mart_social_daily | ratio |
| M09 | coop_participation_rate | Active players completing coop / active players | mart_social_daily | ratio |
| M09 | coop_completions | Count completed cooperative missions (dedupe party/mission) | mart_social_daily | sum |
| M09 | friend_engagement_rate | Active players with accepted friend or coop interaction / active players | mart_social_daily | ratio |
| M09 | guild_leave_rate | Members leaving within window / members at window start | mart_social_daily | ratio |
| M10 | crash_free_session_rate | Valid sessions without detected crash / valid sessions | mart_experience_daily | ratio |
| M10 | crash_free_player_rate | Active players without detected crash / active players | mart_experience_daily | ratio |
| M10 | latency_p95 | 95th percentile sampled latency ms; report sampling coverage | mart_experience_daily | distribution |
| M10 | network_error_rate | Sessions with network error / valid sessions | mart_experience_daily | ratio |
| M10 | payment_success_rate | Settled payment attempts / terminal payment attempts | mart_experience_daily | ratio |
| M10 | support_ticket_rate | Players with support ticket / active players | mart_experience_daily | ratio |
| M10 | survey_rating_mean | Sum valid ratings / responding players (latest per player/window) | mart_experience_daily | ratio |
| M10 | survey_response_rate | Respondents / invited players | mart_experience_daily | ratio |
| M11 | forecast_mae | Mean absolute error on holdout target dates | mart_forecast_inputs | estimate |
| M11 | forecast_rmse | Square root of mean squared errors | mart_forecast_inputs | estimate |
| M11 | forecast_wape | Sum absolute errors / sum absolute actual values | mart_forecast_inputs | ratio |
| M11 | forecast_bias | Mean prediction minus actual | mart_forecast_inputs | estimate |
| M11 | forecast_interval_coverage | Holdout actuals within interval / holdout observations | mart_forecast_inputs | ratio |
| M12 | experiment_itt_effect | Treatment minus control mean of unit outcome including nonexposed assigned units | mart_experiment_outcomes | estimate |
| M12 | experiment_ci_lower | Lower bound of prespecified 95% CI | mart_experiment_outcomes | estimate |
| M12 | experiment_ci_upper | Upper bound of prespecified 95% CI | mart_experiment_outcomes | estimate |
| M12 | experiment_srm_p | Chi-square allocation goodness-of-fit p-value | mart_experiment_outcomes | estimate |
| M12 | experiment_exposure_rate | Assigned eligible units with actual exposure / assigned eligible units | mart_experiment_outcomes | ratio |
| M12 | experiment_power | Planned probability of rejecting null at MDE under registered assumptions | mart_experiment_outcomes | estimate |
| M12 | experiment_net_receipts_per_eligible | Cumulative net receipts / assigned eligible players (zero for no purchase) | mart_experiment_outcomes | ratio |
| M12 | experiment_active_days | Mean active days in fixed follow-up across assigned eligible players | mart_experiment_outcomes | ratio |
| M12 | experiment_optout_rate | Assigned eligible players opting out in window / assigned eligible players | mart_experiment_outcomes | ratio |

## Critical contracts
Revenue bridge uses gross bookings, not net ARPDAU, with identical player/window scope: gross = active payers × orders per payer × AOV; active payer = DAU × payer rate (day). Report off-session orders separately if present. Retention maturity and attribution rules in SP03. D7 for existing-player experiments is assignment day +7 activity, not registration cohort D7; experiment outcome computation uses ITT eligible denominator, including nonexposed; guardrail ratios retain appropriate denominator and prespecified bounds. Distinct counts must be calculated for requested filter combination. Every metric requires unit-level SQL fixture, null case and filter test in P2. Machine registry is draft, not computed evidence.

## Implementation status (v0.2.0)
See `contracts/metric_implementation_status.json`: 13 metric concepts exercised through bounded SQLite fixtures, 106 definition-only. Production SQL is pending for all 119. No release-grade measurement layer claimed.
