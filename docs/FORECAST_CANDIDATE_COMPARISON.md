# Candidate forecast comparison

The existing seasonal-naive baseline remains unchanged. A fixed four-week weekday mean candidate is evaluated for DAU and signed net receipts on identical 7/28-day rolling-origin blocks in the final 168 observed days. Every prediction uses only history available at its origin. Historical pseudo-origin errors produce lead-specific empirical intervals, with nonnegative bounds for DAU.

The private C08 report includes matched MAE differences, RMSE, WAPE, bias and coverage. Negative MAE difference favors the candidate descriptively; it does not authorize model promotion. Focused tests check exact weekly patterns, zero denominators, weekday indexing and future-outcome perturbation. No new simulation, package, artifact or external forecast. No model tuning on this holdout.
