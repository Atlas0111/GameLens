"""Commerce component for bounded integrated event simulation."""
from collections import Counter,defaultdict
from datetime import datetime,timedelta,timezone,date
from acquisition import weighted,stable_id
from canonical_config import read

UNIVERSE="aether-commerce-fixture-v1"
def refund_delta(gross,tax,fee,already,amount):
    """Allocate reversals cumulatively in integer cents, residual on final refund."""
    if any(type(x) is not int for x in (gross,tax,fee,already,amount)) or gross<=0 or min(tax,fee,already)<0 or tax+fee>gross or amount<=0 or already+amount>gross:
        raise ValueError("invalid refund")
    return {"refund_minor":amount,"tax_reversal_minor":tax*(already+amount)//gross-tax*already//gross,"fee_reversal_minor":fee*(already+amount)//gross-fee*already//gross}

class Commerce:
    def __init__(self,eng,s,stop,season_enabled=False,pricing=None,navigation=None,pass_trial=None,scenario=None):
        self.eng=eng;self.s=s;self.stop=stop;self.cfg=read("config/commerce_rules.json")
        self.inventory=Counter();self.pending=defaultdict(list);self.ever_paid=False
        self.skus={x["id"]:x for x in eng.game.rules["skus"]}
        self.pricing=pricing;self.navigation=navigation;self.pass_trial=pass_trial;self.scenario=scenario
        self.pass_weight=read("config/liveops_rules.json")["pass_sku_weight"] if season_enabled else 0
        self.orders={};self.season_enabled=season_enabled;self.paid_seasons=set()
    def item(self,item,delta,reason,ref,t,emit,sid=None):
        if self.inventory[item]+delta<0:raise ValueError("negative inventory")
        self.inventory[item]+=delta
        emit("item_acquired" if delta>0 else "item_consumed",t,{"inventory_txn_id":stable_id(self.s.player_id,item,reason,ref),"item_id":item,"quantity":abs(delta),"reason":reason,"reference_id":ref},sid)
    def due(self,day,emit):
        for i,(oid,sku,settle) in enumerate(self.pending.pop(day,[])):
            t=datetime(day.year,day.month,day.day,10,30,tzinfo=timezone.utc)+timedelta(seconds=2*i)
            r=refund_delta(settle["gross_minor"],settle["tax_minor"],settle["fee_minor"],0,settle["gross_minor"])
            rid=oid+":refund"
            emit("purchase_refunded",t,dict(r,payment_event_id=rid+":posting",refund_id=rid,order_id=oid,currency_code="USD"))
            self.item(sku["item_id"],-1,"refund_revoke",oid,t+timedelta(seconds=1),emit)
            self.orders[oid]["refunded"]=True
    def visit(self,day,si,sid,t,emit,posting):
        s=self.s;e=self.eng;c=self.cfg
        if not s.day_active or not e.feature(s,"store") or e.draw(s,"store_visit",day,si)>=c["store_visit_probability"]:return t
        if self.pass_trial and e.feature(s,"season") and self.pass_trial.expose(day,t,emit,sid):t+=timedelta(seconds=1)
        if self.pricing and self.pricing.store(day,t,emit,sid):t+=timedelta(seconds=1)
        if self.navigation and self.navigation.store(day,t,emit,sid):t+=timedelta(seconds=1)
        emit("store_viewed",t,{"surface_id":self.navigation.surface(day) if self.navigation else "main_store"},sid);t+=timedelta(seconds=1)
        if self.navigation and not self.navigation.discovers(day,e.draw(s,"navigation_discovery",day,si)):return t
        gem=c["gem_cosmetic"]
        if s.gems>=gem["price_gems"] and not self.inventory[gem["item_id"]] and e.draw(s,"gem_redemption",day,si)<gem["choice_probability"]:
            ref=sid+":gem_redemption";e.post(s,"gems",-gem["price_gems"],"cosmetic_redemption",day,ref)
            posting(s.ledger[-1],t,sid);t+=timedelta(seconds=1)
            self.item(gem["item_id"],1,"gem_redemption",ref,t,emit,sid)
            return t+timedelta(seconds=1)
        offer=next((o for o in e.game.rules["offers"] if o["start"]<=day.isoformat()<o["end_exclusive"] and not self.ever_paid),None)
        exposure=None
        if offer:
            exposure=sid+":offer"
            emit("offer_viewed",t,{"exposure_id":exposure,"offer_id":offer["id"],"sku_id":offer["sku_id"]},sid);t+=timedelta(seconds=1)
        eligible=[x for x in self.skus.values() if x["id"] in c["sku_weights"] and (not x.get("item_id") or not self.inventory[x["item_id"]]) and (x["type"]!="bundle" or offer and offer["sku_id"]==x["id"])]
        season=None
        if self.season_enabled and e.feature(s,"season") and (not self.scenario or self.scenario.pass_available(day)):
            season=next(x["season_id"] for x in e.game.seasons() if x["starts_at"][:10]<=day.isoformat()<x["ends_at"][:10])
            if season not in self.paid_seasons:eligible.append(self.skus["battle_pass"])
        if not eligible:return t
        sku=weighted(e.draw(s,"sku_choice",day,si),eligible,[(self.scenario.starter_weight(day,c["sku_weights"]["starter_bundle"]) if self.scenario and x["id"]=="starter_bundle" else c["sku_weights"].get(x["id"],self.pass_weight)) for x in eligible])
        price=self.pricing.price(sku,day) if self.pricing else sku["price_minor"]
        if self.scenario:price=self.scenario.price(day,sku["id"],price)
        probability=e.purchase_probability(s,price)
        if self.pass_trial:
            probability=self.pass_trial.purchase_probability(day,sku["id"],probability,bool(self.inventory[e.game.rules["pass"]["paid_final_tier_item_id"]]))
        if e.draw(s,"purchase_intent",day,si)>=probability:return t
        oid=sid+":order";ex=exposure if offer and offer["sku_id"]==sku["id"] else None
        for attempt in range(2):
            pay=oid+f":attempt:{attempt}"
            common={"order_id":oid,"sku_id":sku["id"],"payment_attempt_id":pay,"offer_exposure_id":ex}
            emit("checkout_started",t,dict(common,payment_event_id=pay+":start"),sid);t+=timedelta(seconds=1)
            if e.draw(s,"payment_failure",day,si*2+attempt)<(self.scenario.payment(day,c["payment_failure_probability"]) if self.scenario else c["payment_failure_probability"]):
                emit("payment_failed",t,{"payment_event_id":pay+":fail","order_id":oid,"payment_attempt_id":pay,"error_code":"fixture_decline"},sid);t+=timedelta(seconds=1)
                if attempt==0 and e.draw(s,"payment_retry",day,si)<c["retry_probability"]:continue
                return t
            settled=e.game.settlement(price)
            props={k:settled[k] for k in ("gross_minor","tax_minor","fee_minor")}
            emit("purchase_completed",t,dict(common,**props,payment_event_id=pay+":settle",currency_code="USD"),sid);t+=timedelta(seconds=1)
            self.ever_paid=True;self.orders[oid]={"net":settled["net_receipts_minor"],"refunded":False}
            if sku["type"]=="pass":
                self.paid_seasons.add(season)
            elif sku["type"]=="gem_pack":
                e.post(s,"gems",sku["gem_quantity"],"purchase_grant",day,oid)
                posting(s.ledger[-1],t,sid);t+=timedelta(seconds=1)
            else:
                self.item(sku["item_id"],1,"purchase_grant",oid,t,emit,sid);t+=timedelta(seconds=1)
                due=day+timedelta(days=c["refund_delay_days"])
                if due<self.stop and e.draw(s,"cosmetic_refund",day,si)<c["cosmetic_refund_probability"]:
                    self.pending[due].append((oid,sku,settled))
            return t
        return t
    def snapshot(self):
        return {"inventory":dict(sorted(self.inventory.items())),"settled_orders":len(self.orders),"net_receipts_minor":sum(v["net"] for v in self.orders.values() if not v["refunded"])}
