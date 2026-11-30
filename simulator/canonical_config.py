"""Versioned candidate Aether configuration compiler; no simulator or production data."""
import json
from datetime import date,timedelta
from pathlib import Path
from math import isqrt
ROOT=Path(__file__).resolve().parents[1]
def read(p):return json.loads((ROOT/p).read_text())
def day(s):return date.fromisoformat(s)
def stamp(d):return d.isoformat()+"T00:00:00Z"
class GameConfig:
    def __init__(self):
        self.game=read("config/game.json")
        self.rules=read("config/canonical_rules.json")
        self.start=day(self.game["start"]);self.stop=day(self.game["end"])+timedelta(days=1)
        self.u=self.game["universe_id"]
        self.versions=self.rules["versions"]
        self.validate()
    def validate(self):
        g,r=self.game,self.rules
        assert g["currency"]=="USD" and g["timezone"]=="UTC" and not g["advertising_enabled"] and not g["trading_enabled"]
        assert g["level_cap"]==50 and g["season_days"]==60 and self.stop>self.start
        assert r["status"]=="unfrozen_candidate" and len(r["tutorial"]["steps"])==5
        assert len(set(r["tutorial"]["steps"]))==5
        for key in ("features","versions","items","skus","offers","liveops"):
            ids=[x["id"] for x in r[key]];assert len(ids)==len(set(ids)),key
        dates=[day(x["start"]) for x in self.versions];caps=[x["available_level_cap"] for x in self.versions]
        assert dates==sorted(set(dates)) and dates[0]==self.start and dates[-1]<self.stop
        assert caps==sorted(caps) and 1<=caps[0]<=caps[-1]==g["level_cap"]
        items={x["id"]:x for x in r["items"]}
        skus={x["id"]:x for x in r["skus"]}
        for sku in skus.values():
            assert type(sku["price_minor"]) is int and sku["price_minor"]>0
            assert sku["type"] in ("cosmetic","bundle","pass","gem_pack")
            if "item_id" in sku:assert items[sku["item_id"]]["type"]=="cosmetic"
            if sku["type"]=="gem_pack":assert sku["gem_quantity"]>0
        assert sum(x["type"]=="pass" for x in skus.values())==1
        assert items[r["pass"]["paid_final_tier_item_id"]]["type"]=="cosmetic"
        for o in r["offers"]:
            assert o["sku_id"] in skus and skus[o["sku_id"]]["type"]!="pass"
            assert self.start<=day(o["start"])<day(o["end_exclusive"])<=self.stop
        for e in r["liveops"]:assert self.start<=day(e["start"])<day(e["end_exclusive"])<=self.stop
        assert all(1<=x["min_level"]<=g["level_cap"] for x in r["features"])
    def xp_threshold(self,level):
        if not 1<=level<=self.game["level_cap"]:raise ValueError("level outside catalog")
        c=self.rules["progression"]["xp_threshold_coefficient"]
        return isqrt(c*c*(level-1)**3)
    def level_for_xp(self,xp,at):
        if xp<0:raise ValueError("negative XP")
        cap=self.version_at(at)["available_level_cap"]
        return max(l for l in range(1,cap+1) if self.xp_threshold(l)<=xp)
    def upgrade_cost(self,level):
        p=self.rules["progression"]
        if not 1<=level<=p["max_upgrade_level"]:raise ValueError("upgrade outside catalog")
        return p["upgrade_base_gold"]+p["upgrade_quadratic_gold"]*level**2
    def win_reward(self,level):
        if not 1<=level<=self.game["level_cap"]:raise ValueError("invalid level")
        p=self.rules["progression"]
        return {"gold":p["win_gold_base"]+p["win_gold_per_level"]*level,"xp":p["win_xp_base"]+p["win_xp_per_level"]*level}
    def version_at(self,at):
        if not self.start<=at<self.stop:raise ValueError("outside observation")
        return next(v for v in reversed(self.versions) if day(v["start"])<=at)
    def feature_unlocked(self,feature,level,tutorial_completed=False,tutorial_skipped=False):
        f=next(x for x in self.rules["features"] if x["id"]==feature)
        return level>=f["min_level"] and (not f.get("tutorial_gate") or tutorial_completed or tutorial_skipped)
    def settlement(self,gross):
        if type(gross) is not int or gross<0:raise ValueError("invalid gross cents")
        f=self.rules["finance"]
        tax=gross*f["tax_inclusive_numerator"]//f["tax_inclusive_denominator"]
        fee=(gross-tax)*f["platform_fee_numerator"]//f["platform_fee_denominator"]
        return {"gross_minor":gross,"tax_minor":tax,"fee_minor":fee,"net_receipts_minor":gross-tax-fee}
    def seasons(self):
        start=self.start;i=1
        while start<self.stop:
            end=start+timedelta(days=self.game["season_days"])
            yield {"season_id":f"season_{i:02d}","starts_at":stamp(start),"ends_at":stamp(end),"tier_count":self.rules["pass"]["tier_count"]}
            start=end;i+=1
    def dimensions(self):
        g,r=self.game,self.rules
        out={}
        out["dim_date"]=[{"date_key":d.isoformat(),"year":d.year,"month":d.month,"weekday":d.isoweekday()} for d in (self.start+timedelta(days=i) for i in range((self.stop-self.start).days))]
        out["dim_platform"]=[{"platform_id":p,"platform_name":p,"device_tier":None} for p in g["platforms"]]
        out["dim_region"]=[{"region_id":p,"region_name":p} for p in g["regions"]]
        out["dim_currency"]=[{"currency_id":c,"currency_name":c} for c in g["currencies"]]
        out["dim_game_version"]=[]
        out["dim_level"]=[];out["dim_feature"]=[]
        for i,v in enumerate(self.versions):
            next_start=self.versions[i+1]["start"] if i+1<len(self.versions) else None
            start=stamp(day(v["start"]))
            for p in g["platforms"]:
                out["dim_game_version"].append({"version_id":v["id"],"platform_id":p,"released_at":start,"retired_at":stamp(day(next_start)) if next_start else None})
            for l in range(1,v["available_level_cap"]+1):
                out["dim_level"].append({"version_id":v["id"],"level_id":f"L{l:02d}","difficulty":round(r["progression"]["difficulty_base"]+r["progression"]["difficulty_per_level"]*l,8),"available_from":start})
            for f in r["features"]:
                out["dim_feature"].append({"version_id":v["id"],"feature_id":f["id"],"min_level":f["min_level"],"available_from":start})
        out["dim_item"]=[{"item_id":x["id"],"item_type":x["type"],"item_name":x["name"]} for x in r["items"]]
        out["dim_season"]=list(self.seasons())
        out["dim_sku"]=[]
        for sku in r["skus"]:
            intervals=[(stamp(self.start),stamp(self.stop),None)]
            if sku["type"]=="pass":
                intervals=[(s["starts_at"],s["ends_at"],s["season_id"]) for s in out["dim_season"]]
            for start,end,season in intervals:
                for region in g["regions"]:
                    for platform in g["platforms"]:
                        out["dim_sku"].append({"sku_id":sku["id"],"region_id":region,"platform_id":platform,"valid_from":start,"valid_to":end,"price_minor":sku["price_minor"],"sku_type":sku["type"],"currency_code":g["currency"],"season_id":season})
        out["dim_offer"]=[{"offer_id":x["id"],"sku_id":x["sku_id"],"valid_from":stamp(day(x["start"])),"valid_to":stamp(day(x["end_exclusive"])),"eligibility_rule_id":x["eligibility_rule_id"]} for x in r["offers"]]
        out["dim_liveops_event"]=[{"liveops_id":x["id"],"starts_at":stamp(day(x["start"])),"ends_at":stamp(day(x["end_exclusive"])),"eligibility_rule_id":x["eligibility_rule_id"]} for x in r["liveops"]]
        return {k:[dict(x,universe_id=self.u) for x in rows] for k,rows in out.items()}
