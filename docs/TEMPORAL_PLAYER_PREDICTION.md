# Temporal player prediction — candidate evidence

Registration D0–D7 observed features predict D8–D37 qualified-activity absence and D90 signed account net receipts. Both tasks use D90-mature registrations; training labels must be complete before 2025-01-01, post-cutoff registrations form the test set, and overlapping labels are purged. The fixed activity-band candidate uses smoothed training group means; no holdout tuning. Report Brier score and expected precision at a fixed 10% contact budget with fractional tie handling, and LTV MAE/bias versus a training-only mean residual baseline. Empty populations are explicitly insufficient. Reconcile D90 labels to registration_ltv_detail and test label perturbation. Inactivity is not the official activation-conditioned churn metric. No causal recall or budget recommendation.

The existing integrated mart validator generates compact aggregate results, and case delivery includes them. No additional simulation, dependency or artifact.
