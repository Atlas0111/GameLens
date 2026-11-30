"""Bounded synthetic event prototype; separate universe, no calibrated effects."""
import argparse
import json
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
UNIVERSE="aether-phase0c-pilot-v1"
START=datetime(2024,2,1,tzinfo=timezone.utc)
DAYS=21
def uniform(seed,*key):
    raw=json.dumps([seed,*key],separators=(",",":")).encode()
    return int.from_bytes(sha256(raw).digest()[:8],"big")/2**64

def generate(seed=202601,players=300):
    events=[]
    for i in range(players):
        p=f"p{i:05d}"
        region=("NA","EU","APAC","LATAM")[i%4]
        platform=("iOS","Android","PC")[i%3]
        reg=i%7
        level=1
        gold=0
        def emit(name,t,props,sid=None):
            eid=sha256(json.dumps([UNIVERSE,seed,p,name,t.isoformat(),props],sort_keys=True,separators=(",",":")).encode()).hexdigest()
            events.append({"event_id":eid,"event_name":name,"schema_version":1,"universe_id":UNIVERSE,"scenario_id":"S01","player_id":p,"session_id":sid,"event_timestamp":t.isoformat(),"ingested_at":(t+timedelta(seconds=1)).isoformat(),"platform":platform,"game_version":"pilot-1","region":region,"properties":props})
        emit("account_created",START+timedelta(days=reg,hours=8),{"registration_source":"synthetic","account_type":"standard","server_id":f"s{i%400:03d}","consent":uniform(seed,p,"consent")<0.7})
        for d in range(reg,DAYS):
            if uniform(seed,p,d,"active")> (0.85 if d==reg else 0.28):continue
            t=START+timedelta(days=d,hours=23 if i%17==0 else 10,minutes=59 if i%17==0 else 0)
            sid=f"{p}-s{d}"
            aid=f"{p}-a{d}"
            lid=f"L{level:02d}"
            emit("session_start",t,{"session_id":sid,"device_tier":"low" if i%3==0 else "standard"},sid)
            emit("level_started",t+timedelta(seconds=5),{"attempt_id":aid,"level_id":lid,"difficulty":"standard"},sid)
            win=uniform(seed,p,d,"win")<0.65
            end=t+timedelta(seconds=125)
            outcome={"attempt_id":aid,"level_id":lid,"duration_seconds":120}
            if not win:outcome["reason"]="defeat"
            emit("level_completed" if win else "level_failed",end,outcome,sid)
            if win:
                emit("xp_earned",end+timedelta(seconds=1),{"progression_id":aid+"-xp","xp_delta":10,"source_id":aid},sid)
                if level<50:
                    emit("player_level_up",end+timedelta(seconds=2),{"progression_id":aid+"-lv","old_level":level,"new_level":level+1},sid)
                    level+=1
                gold+=10
                emit("currency_earned",end+timedelta(seconds=3),{"currency_txn_id":aid+"-credit","currency_id":"gold","amount":10,"reason":"combat","reference_id":aid},sid)
                if gold>=5 and uniform(seed,p,d,"spend_gold")<0.5:
                    gold-=5
                    emit("currency_spent",end+timedelta(seconds=4),{"currency_txn_id":aid+"-debit","currency_id":"gold","amount":5,"reason":"upgrade","reference_id":aid},sid)
            if uniform(seed,p,d,"purchase")<0.07:
                oid=f"{p}-o{d}"; pay=oid+"-attempt"; sku="pilot_cosmetic"
                emit("checkout_started",end+timedelta(seconds=5),{"payment_event_id":pay+"-start","payment_attempt_id":pay,"order_id":oid,"sku_id":sku,"offer_exposure_id":None},sid)
                gross=500; tax=gross*5//105; fee=(gross-tax)*15//100
                if uniform(seed,p,d,"payment_failure")<0.2:
                    emit("payment_failed",end+timedelta(seconds=6),{"payment_event_id":pay+"-fail","payment_attempt_id":pay,"order_id":oid,"error_code":"pilot_declined"},sid)
                else:
                    emit("purchase_completed",end+timedelta(seconds=6),{"payment_event_id":pay+"-settle","payment_attempt_id":pay,"order_id":oid,"sku_id":sku,"gross_minor":gross,"tax_minor":tax,"fee_minor":fee,"currency_code":"USD","offer_exposure_id":None},sid)
                    if d<DAYS-2 and uniform(seed,p,d,"refund")<0.2:
                        emit("purchase_refunded",end+timedelta(days=1,seconds=6),{"payment_event_id":pay+"-refund","refund_id":oid+"-r1","order_id":oid,"refund_minor":gross,"tax_reversal_minor":tax,"fee_reversal_minor":fee,"currency_code":"USD"})
            emit("heartbeat",t+timedelta(seconds=180),{"session_id":sid,"active_seconds":180,"interval_start":t.isoformat()},sid)
            emit("session_end",t+timedelta(seconds=181),{"session_id":sid,"end_reason":"normal"},sid)
    return sorted(events,key=lambda x:(x["event_timestamp"],x["event_id"]))

def write(events,path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",encoding="utf-8") as f:
        for event in events:f.write(json.dumps(event,sort_keys=True,separators=(",",":"))+"\n")

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--seed",type=int,default=202601)
    p.add_argument("--players",type=int,default=300,choices=[30,300])
    a=p.parse_args()
    events=generate(a.seed,a.players)
    path=ROOT/"build/phase0c/events.jsonl"
    write(events,path)
    print(json.dumps({"universe":UNIVERSE,"seed":a.seed,"players":a.players,"events":len(events),"sha256":sha256(path.read_bytes()).hexdigest()}))
if __name__=="__main__":main()
