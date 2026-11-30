# SP06 — Telemetry & Tracking Plan

Authoritative draft: `contracts/events.json` and `contracts/event.schema.json` (JSON Schema 2020-12). Server events are authoritative for orders, rewards, XP and entitlement; client reliability telemetry may be missing. Required properties below are typed in schema; identifiers strings, durations and minor units integers. UTC timestamps must be parsed and validated, not merely string compared.

| Event | Trigger | Required payload |
| --- | --- | --- |
| account_created | server account committed | registration_source, account_type, server_id, consent |
| login | authenticated login | auth_method |
| account_linked | verified account-device link | identity_id, platform_id, install_id |
| profile_changed | observable profile changed | attribute, new_value |
| install_attributed | first install or reinstall observed | install_id, identity_id, channel_id, campaign_id, attribution_type |
| session_start | first authenticated game interaction | session_id, device_tier |
| session_end | session closed or timeout inferred | session_id, end_reason |
| heartbeat | foreground active heartbeat | session_id, active_seconds, interval_start |
| tutorial_started | tutorial starts | tutorial_version |
| tutorial_step_started | step attempt starts | step_attempt_id, step_id, tutorial_version |
| tutorial_step_completed | step succeeds | step_attempt_id, step_id |
| tutorial_skipped | step or tutorial skipped | step_attempt_id, step_id |
| level_started | attempt starts | attempt_id, level_id, difficulty |
| level_completed | attempt wins | attempt_id, level_id, duration_seconds |
| level_failed | attempt loses | attempt_id, level_id, duration_seconds, reason |
| level_abandoned | attempt terminated | attempt_id, level_id, duration_seconds |
| xp_earned | XP committed | progression_id, xp_delta, source_id |
| player_level_up | level changes | progression_id, old_level, new_level |
| equipment_upgraded | equipment upgrade committed | progression_id, item_id, upgrade_level |
| item_acquired | inventory credit | inventory_txn_id, item_id, quantity, reason, reference_id |
| item_consumed | inventory debit | inventory_txn_id, item_id, quantity, reason, reference_id |
| item_equipped | equipment slot updated | item_id, slot_id |
| currency_earned | currency credit | currency_txn_id, currency_id, amount, reason, reference_id |
| currency_spent | currency debit | currency_txn_id, currency_id, amount, reason, reference_id |
| currency_adjusted | signed adjustment | currency_txn_id, currency_id, amount, reason, reference_id |
| feature_unlocked | eligibility met | feature_id |
| feature_used | meaningful interaction | feature_id |
| store_viewed | store visible | surface_id |
| offer_viewed | offer rendered | exposure_id, offer_id, sku_id |
| checkout_started | payment attempt initiated | payment_event_id, order_id, sku_id, payment_attempt_id, offer_exposure_id |
| purchase_completed | server settlement | payment_event_id, order_id, sku_id, gross_minor, tax_minor, fee_minor, currency_code, payment_attempt_id, offer_exposure_id |
| purchase_refunded | refund posted | payment_event_id, order_id, refund_minor, tax_reversal_minor, fee_reversal_minor, currency_code, refund_id |
| fee_posted | signed fee correction | payment_event_id, order_id, fee_minor, currency_code, fee_adjustment_id |
| payment_failed | checkout failure | payment_event_id, order_id, error_code, payment_attempt_id |
| ad_impression | ad rendered (reserved) | impression_id, ad_placement, revenue_minor |
| event_joined | player opts in | liveops_id |
| event_mission_completed | mission completed | liveops_id, mission_id |
| reward_claimed | reward committed | claim_id, reward_id, reference_id, entitlement_id, reference_type |
| pass_progressed | battle pass XP changed | pass_txn_id, season_id, xp_delta, tier_after |
| friend_added | friend link accepted | interaction_id, other_player_id |
| guild_created | guild created | guild_id |
| guild_joined | membership begins | interaction_id, guild_id |
| guild_left | membership ends | guild_id |
| party_created | party assembled | interaction_id, party_id |
| coop_completed | cooperative mission completed | interaction_id, party_id, level_id, mission_id |
| game_crashed | crash detected | crash_id, error_code, device_tier |
| network_error | network failure | error_code, latency_ms |
| performance_sampled | sampled gameplay latency | latency_ms, device_tier |
| experiment_assigned | immutable assignment | experiment_id, unit_id, variant, protocol_version, unit_type, stratum_id |
| experiment_exposed | variant actually rendered | exposure_id, experiment_id, unit_id, variant, protocol_version |
| campaign_clicked | attributed marketing click | campaign_id, channel_id |
| reactivation_opened | message opened | campaign_id |
| notification_sent | eligible message delivered | campaign_id |
| notification_opted_out | player unsubscribed | campaign_id |
| survey_submitted | feedback recorded | feedback_id, rating, invitation_id, survey_id |
| support_ticket_created | ticket created | feedback_id, category |
| upgrade_requested | upgrade attempted | request_id, item_id, outcome |
| survey_invited | survey shown | survey_id, invitation_id |
| mission_completed | mission completion committed | mission_id, party_id |
| reward_entitled | reward earned | reward_id, reference_id, entitlement_id, reference_type |

## Collection rules
Common envelope: event_id, event_name, schema_version, universe_id, scenario_id, player_id, session_id nullable, event_timestamp, ingested_at, platform, game_version, region, properties. Pre-account installation has null player_id and a stable identity_id until verified link, never counted as registered account. Quarantine invalid events; dedupe exact repeats, reject conflicting same-ID payloads. Session_id required for gameplay and crash; server payment callbacks may be null. Unknown versions fail closed. Allow late arrivals, watermark by ingestion partition, rebuild affected event days and mature cohorts. Record raw immutable payload and rejection reason. No names, emails, IPs or device fingerprinting.

## Acceptance
Schema fixture for every event with valid/invalid payload; chronology, idempotency, foreign key and signed ledger tests. Payload type constraints beyond JSON shape (positive quantities, allowed enum values, reference validity) are Phase 1 business-rule tests.

## Phase 0B draft revision
`experiment_assigned` now requires `unit_type` and `stratum_id`. Server-level assignments carry null player/session, rather than fabricated player IDs. See machine-readable schema and PHASE0B_FEASIBILITY.md. Remaining event-level semantics are not frozen.

## Phase 0C draft revision
See `PHASE0C_INCREMENT3.md` for correlation keys, required payload changes and remaining semantic gaps. Schema v1 remains unfrozen; no canonical migration has been executed.
