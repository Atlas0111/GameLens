"""Event-name dispatch for the existing Draft 2020-12 contract.

Optimization only: retain the complete envelope and matching original conditional.
Unsupported schema shapes and malformed event discriminators use the reference
validator. No event sampling, weaker schema, skipped format checking or coercion.
"""
from jsonschema import Draft202012Validator, FormatChecker

_ROOT_KEYS={"$schema","type","additionalProperties","required","properties","allOf"}
_UNSAFE={"$ref","$dynamicRef","$recursiveRef","$id","$anchor","$dynamicAnchor","unevaluatedProperties","unevaluatedItems"}

def _safe(node):
    if isinstance(node,dict):
        return not (_UNSAFE & node.keys()) and all(_safe(v) for v in node.values())
    if isinstance(node,list):return all(_safe(v) for v in node)
    return True

class EventValidator:
    def __init__(self,schema):
        Draft202012Validator.check_schema(schema)
        self.reference=Draft202012Validator(schema,format_checker=FormatChecker())
        self.by_name={}
        # Only optimize mutually exclusive exact discriminator conditionals.
        if set(schema)!=_ROOT_KEYS or schema["type"]!="object" or "event_name" not in schema["required"] or not _safe(schema):return
        enum=schema["properties"].get("event_name",{}).get("enum")
        if not isinstance(enum,list) or not all(isinstance(x,str) for x in enum):return
        branches={}
        for branch in schema["allOf"]:
            if set(branch)!={"if","then"}:return
            cond=branch["if"]
            try:name=cond["properties"]["event_name"]["const"]
            except (KeyError,TypeError):return
            if not isinstance(name,str) or cond!={"properties":{"event_name":{"const":name}}} or name in branches:return
            branches[name]=branch
        if set(branches)!=set(enum):return
        # Keep original root and complete matching branch, including nested allOf.
        self.by_name={name:Draft202012Validator(dict(schema,allOf=[branch]),format_checker=self.reference.format_checker) for name,branch in branches.items()}
    def _validator(self,event):
        name=event.get("event_name") if isinstance(event,dict) else None
        return self.by_name.get(name,self.reference) if isinstance(name,str) else self.reference
    def validate(self,event):
        return self._validator(event).validate(event)
    def is_valid(self,event):
        return self._validator(event).is_valid(event)
