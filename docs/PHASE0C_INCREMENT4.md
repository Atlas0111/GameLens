# Phase 0C Increment 4 — experiment policy and recruitment sensitivity

Baseline PR #3 merged at a5bb7c5; main CI passed (46403326804). The 12 original preregistration drafts, MDEs, allocation and calendar remain unchanged. This is a candidate overlay, not a protocol approval.

## Decisions for review
E01 candidate enrollment ends 2024-03-29 instead of 2024-03-15, within S02. Final D7 day is 2024-04-05, overlapping E02. To protect against FTUE carryover, E02 excludes prior E01 assignments in both arms, even after follow-up. Candidate E02 new-account proxy uses age <=30 days; this threshold needs business signoff. E05 must exclude prior payers. E04/E05/E06 share a temporary exclusion layer through inclusive follow-up day; chronological priority, same-day experiment ID. Persistent commerce/season carryover still requires sensitivity review.

Assignment prototype uses SHA-256 fixed salted 50:50 Bernoulli assignment with stratum in key; stratum and membership immutable. Not exact balanced assignment. For server experiments freeze player membership before assignment, reject outsiders in exposure, retain all assigned members in ITT. Registry is in-memory and quadratic scanning is unsuitable for STANDARD scale; no persistence or production performance claim. Maturity and missing outcomes fail closed. Guardrail inference, cluster estimator, SRM, attrition and full effect recovery remain open. E11 has post-assignment activity selection risk; primary estimand needs explicit resolution.

## Evidence plan
CI runs protocol/assignment fixtures and fixed two-seed STANDARD recruitment sensitivity (202601, 202602) without changing MDEs or selecting seeds. Baseline proxy unchanged by default. Candidate counts and approximate power are printed and uploaded. No approval criterion based solely on recruitment: full event-level eligibility, actual assignments, guardrail power, variance and cluster inference must follow. Candidate can fail recruitment without failing software CI. No architecture freeze.
