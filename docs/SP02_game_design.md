# SP02 — Game Design Specification
## Product model
Project Aether is a fictional PvE progression RPG, iOS/Android/PC; one persistent account across devices. Servers isolate guilds and shared events, not real-time competitive matchmaking. Calendar is 2024-01-01–2025-12-31 inclusive, UTC. 50 progression levels, five tutorial steps, 60-day seasons; all are design assumptions. No client implementation. No paid randomized rewards, trading or advertising in baseline.

## Core loop
Login -> tutorial/quest or combat -> earn XP and nontradeable resources -> upgrade equipment -> unlock more content -> optional cooperative missions and seasonal objectives. Account begins level 1, empty inventory, gold grant posted as ledger transaction. Tutorial steps: movement, combat, ability, inventory, first quest; skip is explicit, activation requires completion and first combat win. Level 3–5 difficulty is tunable. Unlock guild at level 8, co-op at level 10, store after tutorial or explicit skip, season participation at level 10. Time-limited cosmetics do not increase combat power.

## Progression rules
Proposed level threshold XP(L)=100*(L-1)^1.5 rounded down; upgrade gold cost=50+25*upgrade_level^2; reward gold=20+5*level on win, XP=15+3*level; no XP for failed attempt except explicitly configured quests. Difficulty parameters versioned; level cap 50 and version-specific content availability. Skill and equipment change win probability, repeated failure changes frustration. A player may stop mid-session. Reward claims are idempotent by entitlement id. Content exhaustion only if all currently available campaign levels cleared.

## Economy & monetization
Gold is earned and spent on upgrades; gems purchased or limited free grants, spent on optional cosmetics; balances separate. Price catalog USD fictional: cosmetics $2.99/$4.99/$9.99, starter cosmetic bundle $4.99, pass $9.99, gem packs $4.99/$9.99/$19.99. Purchases optional, transparent; no randomized paid mechanics or payment-driven power. Pass has 30 tiers at 100 XP/tier; free and paid rewards defined separately. Guild membership effective-dated; cross-server interactions disabled.

## Versioning and acceptance
Config drives levels, difficulty, features, item catalog, rewards, SKUs, offers and seasons. Generate exact calendars from config in Phase 1. Assert that locked features are never used, no reward is claimed twice, no ledger balance below zero, and outcomes remain stochastic. Numeric game rules are candidate assumptions to calibrate in pilot, not real industry benchmarks.
