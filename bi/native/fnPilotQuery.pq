// Candidate M function; create text parameter PilotFolder. Run only on validated private exports.
(queryId as text) as table =>
let
    Schemas = [
        executive_daily = {{"date", type date}, {"dau", Int64.Type}, {"gross_bookings", Int64.Type}, {"refunds", Int64.Type}, {"net_receipts", Int64.Type}, {"arpdau", type number}},
        activity_daily = {{"date", type date}, {"registration_region", type text}, {"dau", Int64.Type}, {"sessions", Int64.Type}, {"playtime_minutes", type number}},
        activity_period = {{"start", type date}, {"end", type date}, {"registration_region", type text}, {"sessions", Int64.Type}, {"playtime_minutes", type number}, {"minutes_per_active", type number}, {"active_days_per_player", type number}, {"distinct_active_players", Int64.Type}, {"eligible_players", Int64.Type}, {"active_player_days", Int64.Type}},
        revenue_daily = {{"date", type date}, {"market", type text}, {"platform", type text}, {"gross_bookings", Int64.Type}, {"refunds", Int64.Type}, {"tax_net", Int64.Type}, {"platform_fees_net", Int64.Type}, {"net_receipts", Int64.Type}},
        retention_cohort = {{"registration_date", type date}, {"registration_region", type text}, {"age_day", Int64.Type}, {"metric_id", type text}, {"mature", type logical}, {"numerator", Int64.Type}, {"denominator", Int64.Type}, {"value", type number}}
    ],
    Schema = if Record.HasFields(Schemas, queryId) then Record.Field(Schemas, queryId) else error "Unapproved query",
    Payload = Json.Document(File.Contents(PilotFolder & "/" & queryId & ".json")),
    Rows = if Payload[query_id] = queryId then Payload[rows] else error "Query identity mismatch",
    Names = List.Transform(Schema, each _{0}),
    Checked = if List.AllTrue(List.Transform(Rows, each Value.Is(_, type record) and List.Count(Record.FieldNames(_)) = List.Count(Names) and List.ContainsAll(Record.FieldNames(_), Names))) then Rows else error "Unexpected columns",
    Typed = Table.TransformColumnTypes(Table.FromRecords(Checked, Names, MissingField.Error), Schema, "en-US"),
    Result = if queryId = "activity_period" then Table.AddColumn(Typed, "period", each Date.ToText([start], [Format="yyyy-MM-dd", Culture="en-US"]) & "/" & Date.ToText([end], [Format="yyyy-MM-dd", Culture="en-US"]), type text) else Typed
in
    Result
