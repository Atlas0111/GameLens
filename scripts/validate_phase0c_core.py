"""Phase 0C schema and core contract checks; no production transformations."""
import copy
import sys,time
import json
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"simulator"))
from event_validation import EventValidator
def load(name):
    return json.loads((ROOT/"contracts"/name).read_text())

def value(s):
    if "const" in s: return s["const"]
    if "enum" in s: return s["enum"][0]
    if s.get("format")=="date-time": return "2024-01-01T00:00:00Z"
    t=s.get("type")
    if isinstance(t,list): t=t[0]
    if t=="string": return "fixture"
    if t=="integer": return s.get("minimum",1)
    if t=="number": return s.get("minimum",1.0)
    if t=="boolean": return True
    if t=="object": return {}
    if t=="null": return None
    raise AssertionError(s)

def main():
    events=load("events.json")
    schema=load("event.schema.json")
    core=load("physical_core_candidate.json")
    mapping=load("event_core_mapping_phase0c.json")
    Draft202012Validator.check_schema(schema)
    validator=Draft202012Validator(schema,format_checker=FormatChecker())
    examples={}
    for e in events:
        name=e["name"]
        b=next(x for x in schema["allOf"] if x["if"]["properties"]["event_name"]["const"]==name)
        properties=b["then"]["properties"]["properties"]["properties"]
        example={k:value(schema["properties"][k]) for k in schema["required"]}
        example["event_name"]=name
        example["properties"]={k:value(properties[k]) for k in e["required_payload"]}
        validator.validate(example)
        examples[name]=example
        for field in e["required_payload"]:
            bad=copy.deepcopy(example)
            del bad["properties"][field]
            assert not validator.is_valid(bad),(name,field)
    def changed(name, payload=None, **envelope):
        example=copy.deepcopy(examples[name])
        example.update(envelope)
        example["properties"].update(payload or {})
        return example
    assert validator.is_valid(changed("install_attributed",player_id=None))
    assert validator.is_valid(changed("experiment_assigned",{"unit_type":"server"},player_id=None,session_id=None))
    assert not validator.is_valid(changed("experiment_assigned",{"unit_type":"server"}))
    assert not validator.is_valid(changed("purchase_completed",{"currency_code":"EUR"}))
    assert not validator.is_valid(changed("currency_spent",{"amount":-1}))
    assert not validator.is_valid(changed("survey_submitted",{"rating":6}))
    assert not validator.is_valid(changed("heartbeat",session_id=None))
    assert not validator.is_valid(changed("account_created",event_timestamp="invalid"))
    # Full reference contract stays authoritative. Check dispatch on valid events
    # and systematic envelope/payload mutations for all 60 event types.
    fast=EventValidator(schema);assert set(fast.by_name)==set(examples)
    candidates=[None,[],{},{"event_name":[]},{"event_name":"not_a_known_event"}]
    for example in examples.values():
        candidates.append(example)
        for field in example:
            bad=copy.deepcopy(example);del bad[field];candidates.append(bad)
            bad=copy.deepcopy(example);bad[field]=None;candidates.append(bad)
        for field in example["properties"]:
            bad=copy.deepcopy(example);del bad["properties"][field];candidates.append(bad)
            bad=copy.deepcopy(example);bad["properties"][field]=None;candidates.append(bad)
        bad=copy.deepcopy(example);bad["properties"]["unexpected_field"]=1;candidates.append(bad)
        bad=copy.deepcopy(example);bad["unexpected_field"]=1;candidates.append(bad)
    candidates.extend([changed("experiment_assigned",{"unit_type":"server"},player_id=None,session_id=None),changed("experiment_assigned",{"unit_type":"server"}),changed("purchase_completed",{"currency_code":"EUR"}),changed("currency_spent",{"amount":-1}),changed("survey_submitted",{"rating":6}),changed("heartbeat",session_id=None),changed("account_created",event_timestamp="invalid"),changed("install_attributed",player_id=None)])
    for i,event in enumerate(candidates):
        assert fast.is_valid(event)==validator.is_valid(event),("dispatch mismatch",i)
    fallback=copy.deepcopy(schema);fallback["allOf"].append({"properties":{"event_id":{"minLength":100}}})
    fallback_fast=EventValidator(fallback)
    assert not fallback_fast.by_name and not fallback_fast.is_valid(examples["account_created"])
    # Benchmark same known-valid events without introducing a noisy speed gate.
    sample=list(examples.values())*20
    start=time.perf_counter()
    for event in sample:validator.validate(event)
    baseline=time.perf_counter()-start
    start=time.perf_counter()
    for event in sample:fast.validate(event)
    optimized=time.perf_counter()-start
    print(json.dumps({"event_validation_equivalence_cases":len(candidates),"benchmark_events":len(sample),"reference_seconds":round(baseline,4),"dispatch_seconds":round(optimized,4),"speedup":round(baseline/optimized,2)}))
    tables={x["name"]:x for x in core}
    assert len(tables)==40 and len(events)==60
    for c in core:
        fields={x["name"]:x for x in c["columns"]}
        assert len(fields)==len(c["columns"])
        assert c["primary_key"][0]=="universe_id"
        assert all(not fields[x]["nullable"] for x in c["primary_key"])
        for fk in c["foreign_keys"]:
            target=tables[fk["references"]]
            assert fk["columns"][0]==fk["reference_columns"][0]=="universe_id"
            assert set(fk["columns"])<=fields.keys()
            assert fk["reference_columns"]==target["primary_key"]
            target_fields={x["name"]:x for x in target["columns"]}
            assert all(fields[a]["type"]==target_fields[b]["type"] for a,b in zip(fk["columns"],fk["reference_columns"]))
    assert len(mapping)==60 and {x["event_name"] for x in mapping}==set(examples)
    assert all("fact_player_event" in x["targets"] and set(x["targets"])<=tables.keys() for x in mapping)
    print("PASS: 60 event schema positive fixtures, required payload negatives, 8 boundary checks, 40 core candidates, event source coverage")
if __name__=="__main__":
    main()
