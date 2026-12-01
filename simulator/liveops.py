"""Bounded LiveOps and season transitions integrated into agent state."""
from datetime import timedelta,date
from collections import defaultdict
from canonical_config import read

UNIVERSE="aether-liveops-fixture-v1"

def season_at(game,day):
    return next(s for s in game.seasons() if s["starts_at"][:10]<=day.isoformat()<s["ends_at"][:10])

class LiveOps:
    def __init__(self,eng,s,shop,pass_trial=None,event_experiment=False,event_plan=None,server=None,scenario=None):
        self.eng=eng;self.s=s;self.shop=shop;self.cfg=read("config/liveops_rules.json")
        self.pass_trial=pass_trial;self.event_experiment=event_experiment;self.event_plan=event_plan;self.server=server;self.scenario=scenario
        self.xp=defaultdict(int);self.joined=set();self.completed=set();self.entitled=set()
    def reward(self,ref,kind,reward,amount,t,emit,posting,sid,item=None):
        eid=f"{self.s.player_id}:{ref}:{reward}"
        if eid in self.entitled:return t
        self.entitled.add(eid)
        props={"entitlement_id":eid,"reward_id":reward,"reference_id":ref,"reference_type":kind}
        emit("reward_entitled",t,props,sid);t+=timedelta(seconds=1)
        emit("reward_claimed",t,dict(props,claim_id=eid+":claim"),sid);t+=timedelta(seconds=1)
        if amount:
            self.eng.post(self.s,"gold",amount,"reward_claim",t.date(),eid)
            posting(self.s.ledger[-1],t,sid)
        elif item:self.shop.item(item,1,"reward_claim",eid,t,emit,sid)
        return t+timedelta(seconds=1)
    def visit(self,day,si,sid,t,emit,posting,wins,room):
        e=self.eng;s=self.s;c=self.cfg
        if not s.day_active:return t
        if self.pass_trial and e.feature(s,"season") and room(5) and self.pass_trial.expose(day,t,emit,sid):t+=timedelta(seconds=1)
        if e.feature(s,"season") and wins and room(10) and (not self.scenario or self.scenario.pass_available(day)):
            season=season_at(e.game,day)["season_id"];p=e.game.rules["pass"]
            old=self.xp[season];new=min(old+wins*c["pass_xp_per_win"],p["tier_count"]*p["xp_per_tier"])
            if new>old:
                self.xp[season]=new
                tier=new//p["xp_per_tier"]
                emit("pass_progressed",t,{"pass_txn_id":sid+":pass","season_id":season,"xp_delta":new-old,"tier_after":tier},sid);t+=timedelta(seconds=1)
                for k in range(old//p["xp_per_tier"]+1,tier+1):
                    t=self.reward(season,"season",f"free_tier_{k}",p["free_gold_per_tier"],t,emit,posting,sid)
        if e.feature(s,"season") and room(4) and (not self.scenario or self.scenario.pass_available(day)):
            season=season_at(e.game,day)["season_id"];p=e.game.rules["pass"];item=p["paid_final_tier_item_id"]
            threshold=self.pass_trial.reward_tier(day) if self.pass_trial else p["tier_count"]
            if season in self.shop.paid_seasons and self.xp[season]>=threshold*p["xp_per_tier"] and not self.shop.inventory[item]:
                t=self.reward(season,"season","paid_final",0,t,emit,posting,sid,item)
        for event in e.game.rules["liveops"]:
            ref=event["id"]
            if not event["start"]<=day.isoformat()<event["end_exclusive"] or s.level<10 or not room(8):continue
            if self.event_experiment:
                if self.event_plan and self.event_plan.expose(s.player_id,day,t,emit,sid):t+=timedelta(seconds=1)
                if not self.event_plan or not self.event_plan.available(self.server,day):continue
            if ref not in self.joined and e.draw(s,"liveops_join",day,si)<c["event_join_probability"]:
                self.joined.add(ref);emit("event_joined",t,{"liveops_id":ref},sid);t+=timedelta(seconds=1)
            if ref in self.joined and ref not in self.completed and e.draw(s,"liveops_mission",day,si)<c["event_mission_probability"]:
                self.completed.add(ref);emit("event_mission_completed",t,{"liveops_id":ref,"mission_id":ref+":mission"},sid);t+=timedelta(seconds=1)
                t=self.reward(ref,"liveops","event_gold",c["event_reward_gold"],t,emit,posting,sid)
        return t
    def snapshot(self):
        return {"pass_xp":dict(self.xp),"paid_seasons":sorted(self.shop.paid_seasons),"reward_entitlements":len(self.entitled)}
