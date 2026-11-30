# Phase 0C Increment 5 — event pilot and E02 sensitivity

Baseline PR #4 merged at 0ee1a49; main CI 46404261523 passed. E01 proxy recruitment 8,253 / 8,519; E02 3,730 / 3,565 and power 0.6452 / 0.6256. Do not choose favorable seeds or change MDE.

## E02 sensitivity
Preserve original protocol and candidate permanent FTUE exclusion, age <=30, MDE and target. Compare enrollment end dates May 15 (reference), May 24, May 31, June 15, on the same two seeds. May 24 finishes D7 within S02; later options remain in S03 but can overlap E03 enrollment/follow-up. Report E02/E03 player follow-up intersection; no automatic protocol selection. Proxy still lacks first level-entry event and effects.

## Isolated event pilot
300 synthetic accounts, 21 calendar days beginning Feb 1 2024, stable keyed SHA-256 draws, deterministic event IDs, account/session/combat/progression/gold/payment/full refund events. Cross-midnight sessions exercise splitting. Uses separate universe aether-phase0c-pilot-v1 and generic S01 label; no claim of calibrated S01 scenario or canonical universe data. No actual treatment injection or enrollment integration in this increment. Last sessions may extend into next UTC day; no full canonical cutoff policy is implied.

CI validates actual event schema, ordering, identity links, terminal uniqueness, nonnegative virtual balance, payment linkage, signed receipts reconciliation and heartbeat conservation. Generated JSONL stays in ignored build directory; only summary evidence uploaded. No raw player-level publication. No production SQL, Parquet or DuckDB yet. Next increment consumes this bounded stream in warehouse vertical slice.
