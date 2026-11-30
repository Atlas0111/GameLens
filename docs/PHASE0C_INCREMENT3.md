# Phase 0C increment 3 — core and telemetry candidate revision

Baseline PR #2 merged at 7721063; main CI passed (46401739513).
Existing 60 event names and 40 canonical core tables are preserved. Schema v1 is still a pre-freeze draft: required-field changes are intentionally breaking to earlier draft payloads; no canonical dataset exists or is migrated. Do not interpret this as compatibility with arbitrary earlier fixtures.

## Candidate decisions
- Payment attempt ID is stable from checkout through terminal state; retries use a new attempt ID for the same order. Offer linkage is nullable for direct store purchases. Refund/correction IDs are independent of transport event ID. USD only.
- Pre-account install has nullable player ID and verified linking; never synthesize a registered player. Initial attribution fixed once. Account registration supplies server and consent.
- Heartbeat interval is [interval_start,event_timestamp); active_seconds must fit interval. Session IDs must match payload and envelope. UTC split and overlap resolution still need a production implementation.
- Reward entitlement, survey invitation and cooperative mission IDs establish correlation keys. Survey rating scale 1–5 is a candidate choice. Tutorial completion derives from required ordered steps; the required-step catalog remains open.
- Core candidate includes nullability, source declaration, direct universe-scoped FK candidates, and conditional/temporal rules. A nullable FK does not mean unknown required data can be silently zero-filled.
- Event-to-core source map reflects declared logical source targets only, not full field-level transformation SQL.

## Acceptance
CI validates the actual JSON Schema (Draft 2020-12), all 60 positive and missing-required-payload negative fixtures, specific pre-account/server assignment and commerce constraints, core PK/FK references, and event mapping coverage. No full warehouse DDL, complete temporal FK checks, event replay, business ledger invariants, private-support physical mappings or 119 production SQL claims. Existing experiment protocols unchanged. No freeze or deployment.
