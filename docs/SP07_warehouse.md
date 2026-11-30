# SP07 — Data Warehouse Specification

Logical core and mart registry in `contracts/warehouse.json`. Raw immutable Parquet -> dbt staging (typed/deduped) -> core dimensions/facts -> marts -> semantic -> approved export. DuckDB local/CI. All keys scoped to universe_id; no cross-universe joins. Player history and membership use half-open validity intervals. Fact-to-fact joins only after aggregating to target grain.

## Core tables
| Table | Grain | Local primary key | Source |
| --- | --- | --- | --- |
| dim_date | UTC calendar day | date_key | calendar configuration |
| dim_player | account in universe | player_id | account_created |
| dim_player_history | account attribute validity interval | player_id,valid_from | dim_player; account_linked; profile_changed |
| dim_identity | device/account mapping validity interval | identity_id,valid_from | dim_player; account_linked; install_attributed |
| dim_platform | platform and device tier | platform_id | game config |
| dim_region | market | region_id | game config |
| dim_channel | acquisition source | channel_id | acquisition config |
| dim_campaign | marketing campaign | campaign_id | acquisition config |
| dim_game_version | version/platform rollout | version_id,platform_id | calendar config |
| dim_level | level/version | level_id,version_id | game config |
| dim_feature | feature/version | feature_id,version_id | game config |
| dim_item | item type | item_id | economy config |
| dim_currency | currency type | currency_id | economy config |
| dim_sku | SKU/market/platform price validity | sku_id,region_id,platform_id,valid_from | commerce config |
| dim_offer | offer validity interval | offer_id,valid_from | commerce config |
| dim_liveops_event | event instance | liveops_id | calendar config |
| dim_season | season instance | season_id | calendar config |
| dim_experiment | experiment protocol version | experiment_id,protocol_version | experiment registry |
| dim_guild | guild | guild_id | guild_created |
| fact_player_event | accepted canonical event | event_id | raw events |
| fact_session | session | session_id | session_start; session_end; heartbeat |
| fact_install | installation | install_id | install_attributed |
| fact_level_attempt | level attempt | attempt_id | level_started; level_completed; level_failed; level_abandoned |
| fact_tutorial_step | tutorial step attempt | step_attempt_id | tutorial_started; tutorial_step_completed; tutorial_skipped; tutorial_step_started |
| fact_progression | state transition | progression_id | xp_earned; player_level_up; equipment_upgraded |
| fact_currency_transaction | currency ledger line | currency_txn_id | currency_earned; currency_spent; currency_adjusted |
| fact_inventory_transaction | inventory ledger line | inventory_txn_id | item_acquired; item_consumed |
| fact_purchase | order | order_id | purchase_completed |
| fact_payment_event | payment state or adjustment | payment_event_id | checkout_started; purchase_completed; purchase_refunded; payment_failed; fee_posted |
| fact_ad_impression | ad impression | impression_id | ad_impression; disabled in canonical configuration |
| fact_offer_exposure | offer exposure | exposure_id | offer_viewed |
| fact_liveops_participation | player/event | player_id,liveops_id | event_joined; event_mission_completed; reward_claimed |
| fact_battle_pass_progress | pass transition | pass_txn_id | pass_progressed; reward_claimed |
| fact_social_interaction | social interaction | interaction_id | friend_added; party_created; coop_completed; guild_joined |
| fact_guild_membership | member validity interval | player_id,guild_id,valid_from | guild_joined; guild_left |
| fact_technical_event | technical event | event_id | game_crashed; network_error; payment_failed; performance_sampled |
| fact_marketing_spend | day/channel/campaign/market | date_key,channel_id,campaign_id,region_id | daily marketing ledger |
| fact_experiment_assignment | experiment/randomization unit | experiment_id,unit_id | experiment_assigned |
| fact_experiment_exposure | experiment exposure | exposure_id | experiment_exposed |
| fact_player_feedback | feedback record | feedback_id | survey_submitted; support_ticket_created |

## Marts
| Mart | Grain | Parents |
| --- | --- | --- |
| mart_player_daily | player/UTC day including registered inactive days | dim_player,fact_session,fact_player_event,fact_purchase,fact_payment_event,fact_progression |
| mart_player_lifetime | player/as-of date | mart_player_daily,fact_install |
| mart_retention_cohort | registration date/approved segment/age | mart_player_daily,dim_player |
| mart_revenue_daily | UTC date/approved commercial dimension | fact_purchase,fact_payment_event,dim_sku |
| mart_monetization_sku | date/SKU/market/platform | fact_purchase,fact_payment_event,fact_offer_exposure,dim_sku |
| mart_purchase_funnel | eligibility anchor/step/segment | fact_offer_exposure,fact_purchase,fact_payment_event,fact_player_event |
| mart_ftue_funnel | registration cohort/step/segment | fact_tutorial_step,fact_player_event,dim_player |
| mart_level_performance | date/level/version/segment | fact_level_attempt,dim_level |
| mart_feature_adoption | eligibility cohort/feature/age | fact_player_event,dim_feature,mart_player_daily |
| mart_progression_daily | player/day | fact_progression,fact_level_attempt,dim_level |
| mart_economy_daily | player/day/currency or item ledger type | fact_currency_transaction,fact_inventory_transaction,dim_currency,dim_item |
| mart_liveops_event | player/event instance | fact_liveops_participation,dim_liveops_event,mart_player_daily |
| mart_season_performance | player/season | fact_battle_pass_progress,dim_season,mart_player_daily |
| mart_acquisition_cohort | install cohort/channel/campaign/market/age | fact_install,fact_marketing_spend,mart_player_daily,dim_player |
| mart_social_daily | player/day | fact_social_interaction,fact_guild_membership,mart_player_daily |
| mart_experience_daily | day/platform/version/device tier | fact_technical_event,fact_session,fact_player_feedback,fact_payment_event |
| mart_experiment_outcomes | experiment/unit/window | fact_experiment_assignment,fact_experiment_exposure,mart_player_daily,mart_progression_daily,mart_economy_daily,mart_experience_daily,fact_technical_event,fact_session,fact_player_event,fact_purchase,fact_payment_event |
| mart_forecast_inputs | UTC date/target series | mart_player_daily,mart_revenue_daily,dim_season,dim_game_version |
| mart_executive_kpi | date/approved KPI slice | mart_player_daily,mart_revenue_daily,mart_retention_cohort,mart_experience_daily,mart_forecast_inputs |

## Dependency and physical design
Partition events by month and family; typed columns for common fields, extract payload per staging model. UTC date dimension full calendar. Player-day spine from registration to as_of, inactive rows explicit. Snapshot balances as-of, never sum across dates. Preserve eligible zero-outcome rows in experiment and offer/event cohorts; derive eligibility from pre-treatment state and calendar, not participation. Approved static breakdowns use exact distinct sets computed in warehouse; arbitrary cross-filter joins forbidden. Keep attribution bridge installation -> verified account; cost rows separate from player events. For SKU distinct payer distributions use private payer-level staging before export. If ads disabled, ad fact empty and excluded from public metrics.

## Replay and acceptance
Immutable event keys; ingestion watermark with overlap, dedupe then recompute impacted days/players/cohorts. Late signed refunds are separate postings. Rebuild and compare full vs incremental on a two-batch fixture plus replay. Core keys, FKs, interval overlaps, negative balance, terminal attempt uniqueness and payment ledger checks. Independent SQLite reference for daily activity, retention, booking/receipts and currency balance. Detailed physical SQL, column types and approved slice materialization tested in P1/P2; no claim these are already executable.

## Phase 0B draft additions
See `contracts/physical_core_candidate.json` for 40 candidate physical field inventories and `contracts/query_policy_candidate.json` for 19 explicit slice policies. The contracts do not yet define the complete physical marts, source joins or FK rules.
