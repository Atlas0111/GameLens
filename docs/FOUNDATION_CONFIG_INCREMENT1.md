# Canonical foundation — configuration compiler (closure increment 1)

Baseline PR #9 merged at 7a8f9ec; main CI 46464684221 passed. Formal freeze and Phase 1 entry remain blocked. This increment is implementation work under F01/F02/F03, not gate approval.

## Source rules
SP02 supplies progression formulas, feature gates, 50-level maximum, five tutorial steps, 60-day seasons and USD price list; SP03 supplies inclusive modeled tax and platform fee formulas. config/game.json supplies the fixed calendar, platforms, markets and universe. Existing event/metric/experiment registries are unchanged.

New numerical/catalog assumptions are explicit in config/canonical_rules.json: initial gold, upgrade cap, difficulty, version-specific content cap, gem quantities, item IDs, offer eligibility, pass rewards and event eligibility. They require calibration/review and are not industry benchmarks. Last season extends beyond observation; no claim that its outcomes mature. Weekday uses ISO 1–7. Store requires tutorial completion or explicit skip, but activation still requires completion and combat win. Paid cosmetics/pass do not grant combat power.

## Implementation
GameConfig compiles 12 candidate dimensions with deterministic IDs and dates; exact integer XP threshold via integer square root; costs, rewards, unlock and settlement functions. Schema, non-nullability, PK, direct FK, version boundaries and price validity tested. SKU base price remains invariant across market/platform; pass SKU is effective-dated per season. Dimension output is private and is not a canonical event data release. No marketing dimensions, player identity, reward claim engine, actual item grant, event generation, scenario effect application, experiment assignment, full temporal FK or partial refund implementation in this increment.

Next: executable agent state and event generation on representative bounded workloads, then field-level source transformations. Keep pilot universe isolated. No formal approval, no phase transition, no release.
