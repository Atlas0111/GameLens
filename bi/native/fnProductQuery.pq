// Separate integrated evidence file, NOT the isolated PilotFolder source.
// Create text parameter ProductFile and function fnProductQuery.
(queryId as text) as table =>
let
    Allowed = {"ftue_ordered", "ftue_outcomes", "level_difficulty"},
    Checked = if List.Contains(Allowed,queryId) then queryId else error "Unapproved product table",
    Payload = Json.Document(File.Contents(ProductFile)),
    Rows = if Payload[schema]="private_native_product_v1" and Payload[publication]="private_only" and Payload[synthetic]=true then Record.Field(Payload,Checked) else error "Invalid product envelope",
    Schemas = [
      ftue_ordered = {{"step",type text},{"mature_registrations",Int64.Type},{"ordered_completed",Int64.Type},{"prior_ordered_completed",Int64.Type},{"ordered_transition_rate",type number},{"raw_reached",Int64.Type},{"raw_completed",Int64.Type},{"raw_completion_given_reached",type number}},
      ftue_outcomes = {{"outcome",type text},{"players",Int64.Type}},
      level_difficulty = {{"level",type text},{"version",type text},{"starts",Int64.Type},{"terminal",Int64.Type},{"wins",Int64.Type},{"fails",Int64.Type},{"abandons",Int64.Type},{"win_rate",type number}}
    ],
    Schema = Record.Field(Schemas,Checked),
    Typed = Table.TransformColumnTypes(Table.FromRecords(Rows,List.Transform(Schema,each _{0}),MissingField.Error),Schema,"en-US")
in
    Typed
