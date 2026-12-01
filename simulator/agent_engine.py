"""Private deterministic player-state primitives; no canonical events emitted."""
from dataclasses import dataclass,field
from datetime import date,timedelta
from hashlib import sha256
from math import log,log1p,sqrt,cos,pi,exp,isfinite
import json
from canonical_config import GameConfig,read

FIXTURE_UNIVERSE="aether-agent-fixture-v1"
def uniform(seed,universe,player,subsystem,day,counter):
    raw=json.dumps([seed,universe,player,subsystem,str(day),counter],separators=(",",":")).encode()
    # midpoint of a 53-bit interval, avoid exact 0 or 1
    n=int.from_bytes(sha256(raw).digest()[:8],"big")>>12
    return (n+0.5)/2**52

def normal(seed,u,p,subsystem,day,counter):
    a=uniform(seed,u,p,subsystem,day,2*counter)
    b=uniform(seed,u,p,subsystem,day,2*counter+1)
    return sqrt(-2*log(a))*cos(2*pi*b)

def logistic(x):
    if x>=0:return 1/(1+exp(-x))
    z=exp(x);return z/(1+z)

@dataclass(frozen=True)
class Traits:
    engagement:float
    skill:float
    spending_propensity:float
    price_sensitivity:float
    social_preference:float
    available_time:float
    frustration_sensitivity:float

@dataclass
class State:
    player_id:str
    registered_on:date
    traits:Traits=field(repr=False)
    level:int=1
    xp:int=0
    gold:int=0
    gems:int=0
    upgrade_level:int=0
    frustration:float=0
    crash_memory:float=0
    completed_steps:int=0
    tutorial_skipped:bool=False
    first_win:bool=False
    last_day:date|None=None
    last_active:date|None=None
    recent_days:list=field(default_factory=list)
    wins:int=0
    failures:int=0
    active_days:int=0
    cleared_level:int=0
    day_sessions:int=0
    day_attempts:int=0
    current_session_attempts:int=0
    session_open:bool=False
    session_seconds:int=0
    session_remaining:int=0
    day_active:bool=False
    ledger:list=field(default_factory=list,repr=False)
    ledger_index:dict=field(default_factory=dict,repr=False)

class AgentEngine:
    def __init__(self,seed=202601,universe=FIXTURE_UNIVERSE):
        self.game=GameConfig();self.cfg=read("config/agent_rules.json")
        self.seed=seed;self.universe=universe
        assert self.cfg["status"]=="uncalibrated_candidate"
        assert self.cfg["latent"]["names"]==list(Traits.__dataclass_fields__)
        assert all(-1<=x<=1 for x in self.cfg["latent"]["engagement_loadings"])
    def draw(self,s,subsystem,day,counter=0):
        return uniform(self.seed,self.universe,s.player_id,subsystem,day,counter)
    def create(self,player_id,registered_on):
        if not self.game.start<=registered_on<self.game.stop:raise ValueError("registration outside observation")
        common=normal(self.seed,self.universe,player_id,"traits",registered_on,0)
        vals=[loading*common+sqrt(1-loading**2)*normal(self.seed,self.universe,player_id,"traits",registered_on,i+1) for i,loading in enumerate(self.cfg["latent"]["engagement_loadings"])]
        s=State(player_id,registered_on,Traits(*vals))
        self.post(s,"gold",self.game.rules["progression"]["initial_gold"],"registration_grant",registered_on,"registration")
        return s
    def post(self,s,currency,amount,reason,day,ref):
        if currency not in ("gold","gems") or type(amount) is not int or not amount:raise ValueError("invalid ledger posting")
        if not self.game.start<=day<self.game.stop or day<s.registered_on:raise ValueError("invalid posting day")
        key=(currency,ref,reason)
        if key in s.ledger_index:
            if s.ledger_index[key]==(amount,day):return False
            raise ValueError("conflicting ledger reference")
        balance=getattr(s,currency)+amount
        if balance<0:raise ValueError("insufficient balance")
        setattr(s,currency,balance);s.ledger.append((*key,amount,day));s.ledger_index[key]=(amount,day)
        return True
    def activated(self,s):
        return s.completed_steps==len(self.game.rules["tutorial"]["steps"]) and s.first_win
    def feature(self,s,name):
        return self.game.feature_unlocked(name,s.level,s.completed_steps==len(self.game.rules["tutorial"]["steps"]),s.tutorial_skipped)
    def lifecycle(self,s,day):
        if not self.activated(s):return "never_activated"
        if s.last_active is None:return "never_activated"
        gap=(day-s.last_active).days
        return "churn_proxy" if gap>=30 else "dormant" if gap>=7 else "recently_active"
    def activity_probability(self,s,day,campaign_cap=None):
        if day<s.registered_on:raise ValueError("before registration")
        p=self.cfg["activity"];age=(day-s.registered_on).days
        if age==0:return p["initial_probability"]
        recent=any(1<=(day-d).days<=7 for d in s.recent_days)
        exhausted=s.cleared_level>=(campaign_cap if campaign_cap is not None else self.game.version_at(day)["available_level_cap"])
        return logistic(p["intercept"]+p["engagement"]*s.traits.engagement+p["recent_activity"]*recent+p["age_log"]*log1p(age)+p["frustration"]*s.frustration+p["crash_memory"]*s.crash_memory+p["content_exhausted"]*exhausted)
    def begin_day(self,s,day,activity_multiplier=1,campaign_cap=None):
        if day<s.registered_on or not self.game.start<=day<self.game.stop:raise ValueError("outside observation")
        if s.session_open:raise ValueError("session must close")
        expected=s.registered_on if s.last_day is None else s.last_day+timedelta(days=1)
        if day!=expected:raise ValueError("days must advance consecutively")
        s.last_day=day
        s.frustration*=self.cfg["combat"]["daily_frustration_decay"]
        s.crash_memory*=self.cfg["technical"]["daily_crash_decay"]
        s.recent_days=[d for d in s.recent_days if (day-d).days<=7]
        s.level=self.game.level_for_xp(s.xp,day)
        s.day_sessions=s.day_attempts=0;s.day_active=False
        probability=self.activity_probability(s,day,campaign_cap)
        probability=probability*activity_multiplier/(1-probability+probability*activity_multiplier)
        return self.draw(s,"activity",day)<probability
    def start_session(self,s,day):
        p=self.cfg["session"]
        if s.last_day!=day or s.session_open or s.day_sessions>=p["max_sessions_per_day"]:raise ValueError("invalid session start")
        seconds=max(p["min_seconds"],min(p["max_seconds"],round(p["time_intercept_seconds"]+p["time_trait_seconds"]*s.traits.available_time)))
        s.day_sessions+=1;s.session_open=True;s.current_session_attempts=0;s.session_seconds=seconds;s.session_remaining=seconds
        return seconds
    def end_session(self,s,day,crashed=False):
        if s.last_day!=day or not s.session_open:raise ValueError("no open session")
        s.session_open=False
        if crashed:s.crash_memory=min(self.cfg["technical"]["max_crash_memory"],s.crash_memory+1)
    def complete_step(self,s,step):
        steps=self.game.rules["tutorial"]["steps"]
        if s.tutorial_skipped or s.completed_steps>=len(steps) or step!=steps[s.completed_steps]:raise ValueError("out of order tutorial")
        s.completed_steps+=1
    def skip_tutorial(self,s):
        if s.completed_steps==len(self.game.rules["tutorial"]["steps"]):raise ValueError("completed tutorial")
        s.tutorial_skipped=True
    def combat_probability(self,s,level,day):
        if not 1<=level<=self.game.version_at(day)["available_level_cap"]:raise ValueError("unavailable level")
        p=self.cfg["combat"];g=self.game.rules["progression"]
        difficulty=g["difficulty_base"]+g["difficulty_per_level"]*level
        return logistic(p["intercept"]+p["skill"]*s.traits.skill+p["equipment_per_upgrade"]*s.upgrade_level-difficulty+p["frustration"]*s.frustration)
    def attempt(self,s,day,level,win_odds_multiplier=1,gold_override=None):
        p=self.cfg["combat"]
        if s.last_day!=day or not s.session_open or s.current_session_attempts>=p["max_attempts_per_session"] or s.session_remaining<p["attempt_seconds"]:raise ValueError("attempt budget")
        cap=self.game.version_at(day)["available_level_cap"]
        if not 1<=level<=min(s.cleared_level+1,cap):raise ValueError("campaign locked")
        prob=self.combat_probability(s,level,day)
        if win_odds_multiplier!=1:prob=prob*win_odds_multiplier/(1-prob+prob*win_odds_multiplier)
        idx=s.day_attempts;s.day_attempts+=1;s.current_session_attempts+=1;s.session_remaining-=p["attempt_seconds"]
        win=self.draw(s,"combat",day,idx)<prob
        if not s.day_active:
            s.day_active=True;s.active_days+=1;s.last_active=day;s.recent_days.append(day)
        ref=f"{s.player_id}:{day}:attempt:{idx}"
        if win:
            reward=self.game.win_reward(level);s.wins+=1;s.first_win=True;s.cleared_level=max(s.cleared_level,level)
            s.xp+=reward["xp"];s.level=self.game.level_for_xp(s.xp,day)
            self.post(s,"gold",reward["gold"] if gold_override is None else gold_override,"combat_win",day,ref)
            s.frustration=max(0,s.frustration-p["win_relief"])
        else:
            s.failures+=1;s.frustration=min(p["max_frustration"],s.frustration+p["loss_frustration"]*exp(max(-1,min(1,s.traits.frustration_sensitivity))))
        return win
    def upgrade(self,s,day):
        if s.last_day!=day or not s.session_open:raise ValueError("upgrade outside session")
        nxt=s.upgrade_level+1
        if nxt>self.game.rules["progression"]["max_upgrade_level"]:return False
        cost=self.game.upgrade_cost(nxt)
        if s.gold<cost:return False
        self.post(s,"gold",-cost,"equipment_upgrade",day,f"{s.player_id}:upgrade:{nxt}")
        s.upgrade_level=nxt;return True
    def purchase_probability(self,s,price_minor):
        if price_minor<=0:raise ValueError("invalid price")
        if not self.feature(s,"store"):return 0.0
        p=self.cfg["commerce"];sensitivity=exp(max(-2,min(2,p["price_sensitivity"]*s.traits.price_sensitivity)))
        return logistic(p["intercept"]+p["spending_trait"]*s.traits.spending_propensity-p["price_log_penalty"]*sensitivity*log1p(price_minor/100))
    def observed_snapshot(self,s):
        # Explicit allowlist: no latent traits, private frustration or spending propensity.
        return {"player_id":s.player_id,"registered_on":s.registered_on.isoformat(),"level":s.level,"xp":s.xp,"gold":s.gold,"gems":s.gems,"upgrade_level":s.upgrade_level,"active_days":s.active_days,"wins":s.wins,"failures":s.failures,"activated":self.activated(s),"last_active":s.last_active.isoformat() if s.last_active else None}
