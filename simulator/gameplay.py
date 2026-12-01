"""Integrated acquisition, identity and gameplay fixture; not canonical release."""
from datetime import datetime,timedelta,timezone
from hashlib import sha256
from collections import defaultdict
import json
from acquisition import Acquisition,project,stable_id
from agent_engine import AgentEngine
from canonical_config import read
from commerce import Commerce,UNIVERSE as COMMERCE_UNIVERSE
from liveops import LiveOps,UNIVERSE as LIVEOPS_UNIVERSE
from social import schedule_social

UNIVERSE="aether-gameplay-fixture-v1"
def generate(n=300,seed=202601,reverse=False,commerce=False,liveops=False,experiment=False,private_forced_arm=None,pricing_experiment=False,navigation_experiment=False,pass_experiment=False,event_experiment=False,event_plan=None,batch_experiment=None,cluster_plan=None,integrated=False,scenario_enabled=True,player_indices=None,defer_social=False):
    if (player_indices is not None or defer_social) and not integrated:raise ValueError("batch generation is integrated-only")
    if player_indices is not None:
        player_indices=list(player_indices)
        if len(set(player_indices))!=len(player_indices) or any(type(i) is not int or not 0<=i<n for i in player_indices):raise ValueError("invalid player indices")
    if integrated and any((experiment,pricing_experiment,navigation_experiment,pass_experiment,event_experiment,batch_experiment,cluster_plan,event_plan,private_forced_arm)):raise ValueError("integrated candidate has no joint experiments yet")
    scenario=None
    if integrated:
        from scenario_policy import ScenarioPolicy
        scenario=ScenarioPolicy(scenario_enabled);liveops=True
    if batch_experiment not in (None,"E08","E09","E10","E11","E12"):raise ValueError("unknown batch experiment")
    if batch_experiment and (experiment or pricing_experiment or navigation_experiment or pass_experiment or event_experiment):raise ValueError("batch experiments isolated")
    if cluster_plan and (cluster_plan.exp!=batch_experiment):raise ValueError("wrong cluster plan")
    if batch_experiment:
        from experiment_batch import PlayerTrial,universe_for,campaign_cap
        if batch_experiment=="E10":liveops=True
    if private_forced_arm not in (None,"control","treatment") or private_forced_arm and not experiment:raise ValueError("invalid private replay")
    if event_plan is not None and not event_experiment:raise ValueError("event plan without experiment")
    if event_experiment and (experiment or pricing_experiment or navigation_experiment or pass_experiment):raise ValueError("event experiment isolated")
    if event_experiment:
        from event_experiment import UNIVERSE as EVENT_UNIVERSE
        liveops=True
    if pass_experiment and (experiment or pricing_experiment or navigation_experiment):raise ValueError("pass experiment isolated")
    if pass_experiment:
        from pass_experiment import PassTrial,UNIVERSE as PASS_UNIVERSE
        liveops=True
    if navigation_experiment and (experiment or pricing_experiment or liveops):raise ValueError("navigation experiment isolated")
    if navigation_experiment:
        from navigation_experiment import NavigationTrial,UNIVERSE as NAV_UNIVERSE
    if pricing_experiment and (experiment or liveops):raise ValueError("pricing experiment isolated")
    if pricing_experiment:
        from pricing_experiment import PricingTrial,UNIVERSE as PRICE_UNIVERSE
    if experiment and (commerce or liveops):raise ValueError("E01 fixture isolated from other interventions")
    if experiment:
        from experiment_runtime import E01,UNIVERSE as EXP_UNIVERSE
    commerce=commerce or liveops or pricing_experiment or navigation_experiment
    universe=scenario.cfg["universe"] if integrated else universe_for(batch_experiment) if batch_experiment else EVENT_UNIVERSE if event_experiment else PASS_UNIVERSE if pass_experiment else NAV_UNIVERSE if navigation_experiment else PRICE_UNIVERSE if pricing_experiment else EXP_UNIVERSE if experiment else LIVEOPS_UNIVERSE if liveops else COMMERCE_UNIVERSE if commerce else UNIVERSE
    ac=Acquisition(seed,universe,scenario=scenario)
    indices=range(n) if player_indices is None else player_indices
    events=ac.generate(n, sorted(indices,reverse=reverse))
    cutoff=datetime.combine(ac.g.stop,datetime.min.time(),tzinfo=timezone.utc)
    players=project(events,cutoff,universe)["dim_player"]
    eng=AgentEngine(seed,universe);cfg=read("config/gameplay_rules.json")
    consent={e["player_id"]:e["properties"]["consent"] for e in events if e["event_name"]=="account_created"}
    snapshots=[]
    for p in sorted(players,key=lambda r:r["player_id"],reverse=reverse):
        pid=p["player_id"];registered=datetime.fromisoformat(p["registered_at"]);reg=registered.date()
        platform=p["registration_platform_id"];region=p["registration_region_id"]
        s=eng.create(pid,reg);features=set();tutorial_started=False
        trial=E01(universe,pid,region,reg,private_forced_arm) if experiment else None
        stop=ac.g.stop if integrated else min(reg+timedelta(days=cfg["observation_days_per_account"]),ac.g.stop)
        if event_plan:stop=min(ac.g.stop,event_plan.stop_for(pid,stop))
        if cluster_plan:stop=min(ac.g.stop,cluster_plan.stop_for(pid,stop))
        pricing=PricingTrial(universe,pid,region) if pricing_experiment else None
        nav=NavigationTrial(universe,pid,region) if navigation_experiment else None
        pass_trial=PassTrial(universe,pid,region) if pass_experiment else None
        shop=Commerce(eng,s,stop,season_enabled=liveops,pricing=pricing,navigation=nav,pass_trial=pass_trial,scenario=scenario) if commerce else None
        ops=LiveOps(eng,s,shop,pass_trial=pass_trial,event_experiment=event_experiment,event_plan=event_plan,server=p["server_id"],scenario=scenario) if liveops else None
        device="low" if eng.draw(s,"device",reg)<cfg["session"]["low_device_share"] else "standard"
        batch=PlayerTrial(batch_experiment,pid,region,consent[pid],device) if batch_experiment in ("E08","E09","E11") else None
        recalled=False
        def emit(name,t,props,sid=None):
            events.append({"event_id":stable_id(universe,seed,pid,name,t.isoformat(),props),"universe_id":universe,"scenario_id":scenario.tag(name,t.date(),props) if scenario else "S01","player_id":pid,"platform":platform,"region":region,"game_version":ac.g.version_at(t.date())["id"],"event_name":name,"schema_version":1,"session_id":sid,"event_timestamp":t.isoformat(),"ingested_at":(t+timedelta(seconds=1)).isoformat(),"properties":props})
        def posting(row,t,sid=None):
            currency,ref,reason,amount,day=row
            emit("currency_earned" if amount>0 else "currency_spent",t,{"currency_txn_id":stable_id(pid,currency,ref,reason),"currency_id":currency,"amount":abs(amount),"reason":reason,"reference_id":ref},sid)
        posting(s.ledger[0],registered+timedelta(minutes=2))
        if trial:trial.assign(registered+timedelta(minutes=3),emit)
        for offset in range((stop-reg).days):
            day=reg+timedelta(days=offset)
            if day>=ac.g.stop:break
            old_level=s.level
            if batch:batch.assign(day,s,eng,emit)
            cap=campaign_cap(batch_experiment,cluster_plan,p["server_id"],day,eng.game.version_at(day)["available_level_cap"]) if batch_experiment else None
            multiplier=batch.activity_multiplier(day) if batch else 1
            if scenario:
                multiplier*=scenario.activity(day,s.cleared_level>=eng.game.version_at(day)["available_level_cap"])
                if scenario.on("S14",day) and not recalled and consent[pid] and eng.lifecycle(s,day)=="dormant":
                    recalled=True;props={"campaign_id":"s14_recall_fixture"}
                    stamp=datetime.combine(day,datetime.min.time(),tzinfo=timezone.utc)+timedelta(seconds=2)
                    emit("notification_sent",stamp,props)
                    if eng.draw(s,"s14_open",day)<scenario.params["S14"]["open_probability"]:
                        emit("reactivation_opened",stamp+timedelta(seconds=1),props)
                        multiplier*=scenario.params["S14"]["activity_odds_multiplier"]
            wants_session=eng.begin_day(s,day,multiplier,cap)
            quest_done=False
            if s.level!=old_level:
                emit("player_level_up",datetime.combine(day,datetime.min.time(),tzinfo=timezone.utc),{"progression_id":stable_id(pid,str(day),"version_unlock"),"old_level":old_level,"new_level":s.level})
            if pricing:pricing.begin_day(day,datetime.combine(day,datetime.min.time(),tzinfo=timezone.utc),emit)
            if nav:nav.begin_day(day,datetime.combine(day,datetime.min.time(),tzinfo=timezone.utc),emit,s,shop.ever_paid)
            if pass_trial:pass_trial.begin_day(day,datetime.combine(day,datetime.min.time(),tzinfo=timezone.utc),emit,s,old_level>=10)
            if shop:shop.due(day,emit)
            if not wants_session:continue
            for si,hour in enumerate(cfg["session"]["start_hours"]):
                if si and eng.draw(s,"extra_session",day,si)>=eng.cfg["session"]["extra_session_probability"]:break
                start=datetime(day.year,day.month,day.day,hour,tzinfo=timezone.utc)
                sid=f"{pid}:{day}:s{si}";budget=eng.start_session(s,day)
                emit("login",start,{"auth_method":"verified_account"})
                emit("session_start",start+timedelta(seconds=1),{"session_id":sid,"device_tier":device},sid)
                st=start+timedelta(seconds=1);t=st+timedelta(seconds=1)
                if batch and batch.exp=="E11" and batch.in_window(day):
                    if batch.expose(day,t,emit,sid):t+=timedelta(seconds=1)
                    emit("performance_sampled",t,{"latency_ms":batch.latency(day),"device_tier":device},sid);t+=timedelta(seconds=1)
                if cluster_plan and batch_experiment=="E12" and cluster_plan.expose(pid,day,t,emit,sid):t+=timedelta(seconds=1)
                if integrated:
                    emit("performance_sampled",t,{"latency_ms":120 if device=="low" else 70,"device_tier":device},sid);t+=timedelta(seconds=1)
                def room(seconds):
                    return (t-st).total_seconds()+seconds+10<=budget
                def unlock():
                    nonlocal t
                    for f in eng.game.rules["features"]:
                        name=f["id"]
                        if name not in features and eng.feature(s,name):
                            emit("feature_unlocked",t,{"feature_id":name},sid);features.add(name);t+=timedelta(seconds=1)
                wins_before=s.wins
                steps=eng.game.rules["tutorial"]["steps"];version=eng.game.rules["tutorial"]["version"]
                if s.completed_steps<len(steps) and not s.tutorial_skipped:
                    if not tutorial_started:
                        if trial and trial.expose(day,t,emit,sid):t+=timedelta(seconds=1)
                        tutorial_started=True
                        emit("tutorial_started",t,{"tutorial_version":trial.version(version) if trial else version},sid);t+=timedelta(seconds=1)
                    if trial:version=trial.version(version);trial.omit_redundant(s,steps)
                    while s.completed_steps<len(steps) and room(cfg["tutorial"]["step_seconds"]):
                        idx=s.completed_steps;step=steps[idx];aid=f"{sid}:tutorial:{idx}"
                        emit("tutorial_step_started",t,{"step_attempt_id":aid,"step_id":step,"tutorial_version":version},sid)
                        t+=timedelta(seconds=cfg["tutorial"]["step_seconds"])
                        u=eng.draw(s,"tutorial",day,si*10+idx)
                        if u<cfg["tutorial"]["skip_probability"]:
                            eng.skip_tutorial(s);emit("tutorial_skipped",t,{"step_attempt_id":aid,"step_id":step},sid);t+=timedelta(seconds=1);break
                        if u>=cfg["tutorial"]["skip_probability"]+(scenario.tutorial(day,cfg["tutorial"]["completion_probability"]) if scenario else cfg["tutorial"]["completion_probability"]):break
                        eng.complete_step(s,step);emit("tutorial_step_completed",t,{"step_attempt_id":aid,"step_id":step},sid);t+=timedelta(seconds=1)
                        if trial:trial.omit_redundant(s,steps)
                unlock()
                if s.completed_steps==len(steps) or s.tutorial_skipped:
                    for j in range(eng.cfg["combat"]["max_attempts_per_session"]):
                        duration=eng.cfg["combat"]["attempt_seconds"]
                        if not room(duration+8) or s.session_remaining<duration:break
                        lvl=min(s.cleared_level+1,cap if cap is not None else eng.game.version_at(day)["available_level_cap"])
                        idx=s.day_attempts;aid=f"{pid}:{day}:attempt:{idx}";lid=f"L{lvl:02d}"
                        emit("level_started",t,{"attempt_id":aid,"level_id":lid,"difficulty":"standard"},sid)
                        prevxp=s.xp;prevlevel=s.level;before=len(s.ledger)
                        win=eng.attempt(s,day,lvl,scenario.combat_odds(day,lvl) if scenario else 1,scenario.gold(day,eng.game.win_reward(lvl)["gold"]) if scenario else None);t+=timedelta(seconds=duration)
                        props={"attempt_id":aid,"level_id":lid,"duration_seconds":duration}
                        if not win:props["reason"]="defeat"
                        emit("level_completed" if win else "level_failed",t,props,sid);t+=timedelta(seconds=1)
                        if win:
                            emit("xp_earned",t,{"progression_id":aid+":xp","xp_delta":s.xp-prevxp,"source_id":aid},sid);t+=timedelta(seconds=1)
                            if s.level!=prevlevel:
                                emit("player_level_up",t,{"progression_id":aid+":level","old_level":prevlevel,"new_level":s.level},sid);t+=timedelta(seconds=1)
                            for row in s.ledger[before:]:posting(row,t,sid);t+=timedelta(seconds=1)
                        if win and batch and batch.exp=="E08" and not quest_done and room(5):
                            if batch.expose(day,t,emit,sid):t+=timedelta(seconds=1)
                            eng.post(s,"gold",batch.quest_gold(day),"quest_reward",day,f"{pid}:{day}:quest")
                            posting(s.ledger[-1],t,sid);t+=timedelta(seconds=1);quest_done=True
                        unlock()
                    if room(8) and s.current_session_attempts and eng.draw(s,"upgrade_request",day,si)<cfg["session"]["upgrade_request_probability"]:
                        before=len(s.ledger);nxt=s.upgrade_level+1;success=eng.upgrade(s,day)
                        outcome="success" if success else "other_denial" if nxt>eng.game.rules["progression"]["max_upgrade_level"] else "insufficient_resource"
                        emit("upgrade_requested",t,{"request_id":sid+":upgrade","item_id":"starter_equipment","outcome":outcome},sid);t+=timedelta(seconds=1)
                        if success:
                            for row in s.ledger[before:]:posting(row,t,sid);t+=timedelta(seconds=1)
                            emit("equipment_upgraded",t,{"progression_id":sid+":equipment","item_id":"starter_equipment","upgrade_level":s.upgrade_level},sid);t+=timedelta(seconds=1)
                if shop and room(20):t=shop.visit(day,si,sid,t,emit,posting)
                if ops and room(30):t=ops.visit(day,si,sid,t,emit,posting,s.wins-wins_before,room)
                # Model actual elapsed foreground, not planned budget. No idle padding.
                crash_p=cfg["session"]["crash_probability_"+device]
                if scenario:crash_p=scenario.crash(day,device,crash_p)
                if batch and batch.exp=="E11":crash_p=batch.crash_probability(day,crash_p)
                crashed=eng.draw(s,"crash",day,si)<crash_p
                end=t+timedelta(seconds=2)
                if crashed:emit("game_crashed",t,{"crash_id":sid+":crash","error_code":"fixture_crash","device_tier":device},sid)
                emit("heartbeat",end-timedelta(seconds=1),{"session_id":sid,"active_seconds":int((end-timedelta(seconds=1)-st).total_seconds()),"interval_start":st.isoformat()},sid)
                emit("session_end",end,{"session_id":sid,"end_reason":"crash" if crashed else "normal"},sid)
                eng.end_session(s,day,crashed)
                if crashed:break
        snapshot=eng.observed_snapshot(s)
        if integrated:snapshot["observed_until_exclusive"]=stop.isoformat()
        if shop:snapshot.update(shop.snapshot())
        if ops:snapshot.update(ops.snapshot())
        snapshots.append(snapshot)
    if liveops and not defer_social:events.extend(schedule_social(events,seed,universe,cluster_plan if batch_experiment=="E10" else None,scenario=scenario))
    if cluster_plan:events.extend(cluster_plan.assignments())
    if event_plan:events.extend(event_plan.assignments())
    return sorted(events,key=lambda e:(e["event_timestamp"],e["event_id"])),sorted(snapshots,key=lambda r:r["player_id"])
