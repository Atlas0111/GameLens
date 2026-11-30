"""Deterministic candidate assignment registry; no treatment simulation."""
from dataclasses import dataclass
from datetime import date, timedelta
from hashlib import sha256
import json

@dataclass(frozen=True)
class Assignment:
    universe: str
    experiment: str
    unit: str
    unit_type: str
    stratum: str
    day: date
    variant: str
    followup_days: int
    layer: str
    members: tuple

class Registry:
    def __init__(self, policy, protocols):
        self.policy=policy
        self.specs={p["id"]:p for p in policy["protocols"]}
        self.protocols={p["id"]:p for p in protocols}
        self.rows={}
        self.exposures={}
        self.last_day={}
    def enroll(self, universe, experiment, unit, stratum, day, members, eligible):
        if not universe or not unit or not stratum: raise ValueError("empty identity")
        p=self.specs[experiment]; original=self.protocols[experiment]
        members=tuple(sorted(members))
        if len(set(members))!=len(members) or not members or any(not m for m in members):
            raise ValueError("invalid frozen membership")
        if p["unit"]=="player" and members!=(unit,): raise ValueError("player unit must equal member")
        key=(universe,experiment,unit)
        if key in self.rows:
            old=self.rows[key]
            if (old.stratum,old.day,old.members)!=(stratum,day,members): raise ValueError("immutable assignment")
            return old
        end=self.policy["enrollment_override"].get(experiment,{}).get("end",original["enrollment_end"])
        if not eligible or not date.fromisoformat(original["enrollment_start"])<=day<=date.fromisoformat(end):
            return None
        if day<self.last_day.get(universe,day): raise ValueError("enrollment must be chronological")
        for old in self.rows.values():
            if old.universe!=universe or old.layer!=p["layer"] or old.experiment==experiment: continue
            overlap=(unit==old.unit) if p["unit"]=="server" else bool(set(members)&set(old.members))
            if overlap and (p["layer"]=="ftue" or day<=old.day+timedelta(days=old.followup_days)):
                return None
        # Canonical JSON tuple avoids ambiguous concatenation and Python hash randomization.
        payload=json.dumps([self.policy["salt"],universe,experiment,p["unit"],stratum,unit],separators=(",",":"))
        u=int.from_bytes(sha256(payload.encode()).digest()[:8],"big")
        variant="control" if u < 2**63 else "treatment"
        row=Assignment(universe,experiment,unit,p["unit"],stratum,day,variant,p["followup_days"],p["layer"],members)
        self.rows[key]=row
        self.last_day[universe]=day
        return row
    def expose(self, universe, experiment, unit, player, variant, day, exposure_id):
        row=self.rows.get((universe,experiment,unit))
        if row is None or player not in row.members or variant!=row.variant or not row.day<=day<=row.day+timedelta(days=row.followup_days):
            raise ValueError("invalid exposure")
        key=(universe,exposure_id)
        value=(experiment,unit,player,variant,day)
        if key in self.exposures and self.exposures[key]!=value: raise ValueError("conflicting exposure id")
        self.exposures[key]=value
        return value

def mature_itt(rows, outcomes, as_of):
    """Complete-case inference prohibited; return assigned rows only when mature and all outcomes observed."""
    selected=[r for r in rows if r.day+timedelta(days=r.followup_days)<=as_of]
    result={"control":[],"treatment":[]}
    for r in selected:
        key=(r.universe,r.experiment,r.unit)
        if key not in outcomes or outcomes[key] is None: raise ValueError("missing mature outcome")
        result[r.variant].append(outcomes[key])
    return result
