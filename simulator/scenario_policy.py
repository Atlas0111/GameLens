"""Candidate calendar policy; explicit mechanism parameters, no outcome targets."""
from datetime import date
from canonical_config import read

class ScenarioPolicy:
    def __init__(self,enabled=True):
        self.cfg=read("config/integrated_rules.json")
        self.enabled=enabled
        self.windows={r["id"]:(date.fromisoformat(r["start"]),date.fromisoformat(r["end"])) for r in read("config/scenarios.json")}
        self.params=self.cfg["parameters"]
    def on(self,key,day):
        a,b=self.windows[key]
        return self.enabled and a<=day<=b
    def tutorial(self,day,base):return self.params["S02"]["tutorial_completion_probability"] if self.on("S02",day) else base
    def combat_odds(self,day,level):return self.params["S03"]["win_odds_multiplier"] if self.on("S03",day) and level in self.params["S03"]["levels"] else 1
    def gold(self,day,base):
        p=self.params["S08"]
        return base*p["combat_gold_numerator"]//p["combat_gold_denominator"] if self.on("S08",day) else base
    def starter_weight(self,day,base):return self.params["S04"]["starter_weight"] if self.on("S04",day) else base
    def price(self,day,sku,base):return self.params["S05"]["basic_cosmetic_price_minor"] if self.on("S05",day) and sku=="cosmetic_basic" else base
    def pass_available(self,day):return not self.enabled or day>=date.fromisoformat(self.params["S06"]["pass_rollout"])
    def crash(self,day,device,base):
        return min(1,base*self.params["S10"][device+"_crash_multiplier"]) if self.on("S10",day) else base
    def payment(self,day,base):return self.params["S11"]["failure_probability"] if self.on("S11",day) else base
    def channel_weights(self,day,channels):return [self.params["S12"]["channel_weights"][k] if self.on("S12",day) else v["weight"] for k,v in channels.items()]
    def budget(self,day):return self.params["S12"]["paid_budget_multiplier"] if self.on("S12",day) else 1
    def activity(self,day,exhausted):return self.params["S13"]["exhausted_activity_odds_multiplier"] if exhausted and self.on("S13",day) else 1
    def guild(self,day,base):return self.params["S15"]["guild_join_probability"] if self.on("S15",day) else base
    def tag(self,name,day,props):
        groups=[("S02",name.startswith("tutorial_")),("S03",name.startswith("level_") and props.get("level_id") in ("L03","L04","L05")),("S04",name=="offer_viewed" or props.get("sku_id")=="starter_bundle"),("S05",props.get("sku_id")=="cosmetic_basic"),("S06",name=="pass_progressed" or props.get("sku_id")=="battle_pass" or props.get("reference_type")=="season"),("S07",name in ("event_joined","event_mission_completed") or props.get("reference_type")=="liveops"),("S08",name=="currency_earned" and props.get("reason")=="combat_win"),("S09",name=="player_level_up"),("S10",name in ("game_crashed","performance_sampled")),("S11",name in ("checkout_started","payment_failed","purchase_completed")),("S12",name in ("account_created","install_attributed","account_linked")),("S13",name in ("session_start","level_started")),("S14",name in ("notification_sent","reactivation_opened")),("S15",name.startswith("guild_")),("S16",name in ("session_start","game_crashed","payment_failed"))]
        return next((k for k,match in groups if match and self.on(k,day)),"S01")
