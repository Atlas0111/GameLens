// Power Query function fnPilotQuery. Create text parameter PilotFolder pointing
// to the locally verified build/phase0c/bi_export_pilot directory.
// Create separate queries named after each allowed query ID and apply explicit types.
(queryId as text) as table =>
let
    Allowed = {"executive_daily", "activity_daily", "activity_period", "revenue_daily", "retention_cohort"},
    Validated = if List.Contains(Allowed, queryId) then queryId else error "Unapproved query",
    Payload = Json.Document(File.Contents(PilotFolder & "/" & Validated & ".json")),
    Rows = if Payload[query_id] = Validated then Payload[rows] else error "Query identity mismatch",
    Result = Table.FromRecords(Rows)
in
    Result
