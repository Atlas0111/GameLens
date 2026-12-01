# Flagship case candidate evidence inventory

C01–C08 now have private candidate analytical modules. The final design CI job inventories their reports in the existing analytical_marts_evidence.json, checks case identity, candidate-only status, required payload keys, source hashes, contract metric IDs and the presence of delivery files.

The inventory distinguishes global metric execution (including null denominators) from case-specific validation. It does not treat a present file or an empty aggregate as an accepted deliverable. Every full-delivery and public-release flag stays false. Advanced models, causal inference, business decisions, complete case deliverables and F01–F08 gates remain subject to separate review.

Reproduce via the existing Phase 0C data and final design stages; the inventory runs inside validate_measurement_coverage.py. No new simulation, artifact or dependency is introduced. Negative checks reject a failed report, a missing case and a forged approved status.
