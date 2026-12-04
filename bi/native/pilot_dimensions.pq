// Create query named DimDate
let
    Source = Table.SelectColumns(executive_daily, {"date"}),
    Result = Table.Distinct(Source)
in
    Result

// Create query named DimCohortDate
let
    Source = Table.SelectColumns(retention_cohort, {"registration_date"}),
    Result = Table.Distinct(Source)
in
    Result

// Create query named DimRegistrationRegion
let
    Source = Table.SelectColumns(activity_daily, {"registration_region"}),
    Result = Table.Distinct(Source)
in
    Result

// Create query named DimMarket
let
    Source = Table.SelectColumns(revenue_daily, {"market"}),
    Result = Table.Distinct(Source)
in
    Result

// Create query named DimPlatform
let
    Source = Table.SelectColumns(revenue_daily, {"platform"}),
    Result = Table.Distinct(Source)
in
    Result

// Create query named DimAge
let
    Source = Table.SelectColumns(retention_cohort, {"age_day"}),
    Result = Table.Distinct(Source)
in
    Result

// Create query named DimPeriod
let
    Source = Table.SelectColumns(activity_period, {"period"}),
    Result = Table.Distinct(Source)
in
    Result
