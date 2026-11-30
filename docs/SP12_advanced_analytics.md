# SP12 — Advanced Analytics & Research

All models demonstrate methods on fictional data. Feature cutoff precedes target; no latent simulator attributes. Use temporal test split, no hyperparameter tuning on test set, preserve baseline and versioned seeds. Report failure or no improvement, not cherry-picked model results.

| ID | Capability | Case | Marts | Target/features | Baseline | Validation |
| --- | --- | --- | --- | --- | --- | --- |
| A01 | Behavioral Segmentation | C02 | mart_player_daily,mart_player_lifetime | 28-day lookback; standardized activity, progression, purchase features; exclude latent state | RFM rule baseline; clustering optional | temporal stability, coverage, profile interpretability |
| A02 | Survival & Churn Modeling | C02 | mart_player_daily,mart_player_lifetime | 30-day inactivity label with maturity; prediction landmark; exclude future and latent data | tenure/activity rule, logistic regression, optional tree | temporal train/validation/test; PR-AUC, Brier, calibration, lift; censor survival separately |
| A03 | Player LTV Prediction | C06 | mart_player_daily,mart_acquisition_cohort | first 7-day features predict D90 net receipts including zero spend; only mature labels | cohort mean and two-part regression | time split; MAE, bias by channel, interval and rank quality |
| A04 | DAU & Revenue Forecasting | C08 | mart_forecast_inputs | 7/28-day forecast, known-future calendar; no future outcomes | seasonal naive then ETS/ARIMA candidates | rolling origin; MAE, WAPE, bias, empirical coverage |
| A05 | Anomaly Detection | C08 | mart_executive_kpi,mart_experience_daily | day-level net receipts, DAU, payment success; robust seasonal residual | weekday median and MAD | synthetic incident labels held out; precision/recall, false alarms per month, delay |
| A06 | Scenario Simulation | C05,C06,C08 | mart_economy_daily,mart_acquisition_cohort,mart_forecast_inputs | parameter sweeps with paired seeds and budget constraints | status quo scenario | sensitivity intervals, ledger invariants, no real-world causal claim |

## External research registry
R01 Premium/AAA vs F2P models; R02 platform differences (PC/console/mobile); R03 live-service lifecycle and content; R04 market/genre/platform landscape; R05 DLC/expansions/battle pass/subscription. Use public primary sources (company filings, official public reports or licensed public datasets). Record publication date, observation period, geography, currency, definition and URL; do not mix external measures with synthetic outcomes. These topics are planned; no sources or findings yet.
