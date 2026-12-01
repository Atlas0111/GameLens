"""C03 private descriptive FTUE diagnostic; no causal ship decision."""
from collections import Counter,defaultdict
from datetime import datetime,timezone,timedelta
from pathlib import Path
from canonical_config import read
SQL=Path(__file__).with_name("analysis.sql").read_text()
STEPS=tuple(read("config/canonical_rules.json")["tutorial"]["steps"])
def require(ok,msg):
    if not ok:raise ValueError(msg)
def ratio(a,b):return a/b if b else None
def traversal(rows,registered,cutoff,steps=STEPS):
    """Greedy earliest completed attempt after predecessor completion."""
    attempts=defaultdict(list);reached=set();completed=set();skipped=False
    for step,start,end,outcome,attempt in rows:
        require(step in steps and registered<=start<cutoff,"invalid tutorial start")
        require(end is None or end>=start,"negative attempt duration")
        reached.add(step)
        if end is not None and end<cutoff:
            if outcome=="completed":
                completed.add(step);attempts[step].append((start,end,attempt))
            elif outcome=="skipped":skipped=True
    prefix=[];cursor=registered
    for step in steps:
        valid=[(end,start,attempt) for start,end,attempt in attempts[step] if start>=cursor]
        if not valid:break
        cursor=min(valid)[0];prefix.append(step)
    reason="ordered_complete" if len(prefix)==len(steps) else "skip_observed" if skipped else "no_step_started" if not reached else "incomplete_by_d1"
    return prefix,reached,completed,reason
def validate(c,metrics):
    at=datetime(2024,1,1,tzinfo=timezone.utc);cutoff=at+timedelta(days=2);one=at+timedelta(seconds=1);two=at+timedelta(seconds=2)
    p,r,s,reason=traversal([(STEPS[1],at,one,"completed","early"),(STEPS[0],one,two,"completed","first")],at,cutoff)
    assert p==[STEPS[0]] and len(s)==2 and reason=="incomplete_by_d1"
    assert traversal([],at,cutoff)[3]=="no_step_started"
    assert traversal([(STEPS[0],at,one,"skipped","skip")],at,cutoff)[3]=="skip_observed"
    assert traversal([(STEPS[0],at,cutoff,"completed","late")],at,cutoff)[0]==[]
    players={}
    for u,p,registered,end,step,start,finish,outcome,attempt in c.execute(SQL).fetchall():
        key=(u,p)
        cutoff=datetime.combine(end,datetime.min.time(),tzinfo=timezone.utc)
        row=players.setdefault(key,(registered,cutoff,[]))
        require(row[:2]==(registered,cutoff),"inconsistent cohort")
        if step is not None:row[2].append((step,start,finish,outcome,attempt))
    raw_reached=Counter();raw_completed=Counter();ordered=Counter();outcomes=Counter()
    for registered,cutoff,rows in players.values():
        prefix,reached,completed,reason=traversal(rows,registered,cutoff)
        raw_reached.update(reached);raw_completed.update(completed);ordered.update(prefix);outcomes[reason]+=1
    source=c.execute("SELECT step_id,sum(mature_registrations),sum(reached_players),sum(completed_players) FROM mart_ftue_funnel WHERE step_id<>'ALL' GROUP BY 1").fetchall()
    require({s for s,*_ in source}==set(STEPS),"missing step mart")
    for step,n,reached,completed in source:
        require((n,reached,completed)==(len(players),raw_reached[step],raw_completed[step]),"step count mismatch")
    funnel=[];previous=len(players)
    for step in STEPS:
        n=ordered[step];require(n<=previous,"nonmonotone ordered funnel")
        funnel.append({"step":step,"mature_registrations":len(players),"ordered_completed":n,"prior_ordered_completed":previous,"ordered_transition_rate":ratio(n,previous),"raw_reached":raw_reached[step],"raw_completed":raw_completed[step],"raw_completion_given_reached":ratio(raw_completed[step],raw_reached[step])})
        previous=n
    require(sum(outcomes.values())==len(players),"outcome population mismatch")
    difficulty=[]
    for level,version,starts,terminal,wins,fails,abandons in c.execute("SELECT level_id,version_id,sum(valid_starts),sum(terminal_attempts),sum(wins),sum(fails),sum(abandons) FROM mart_level_performance GROUP BY 1,2 ORDER BY 1,2").fetchall():
        require(wins+fails+abandons==terminal<=starts,"terminal outcome mismatch")
        difficulty.append({"level":level,"version":version,"starts":starts,"terminal":terminal,"wins":wins,"fails":fails,"abandons":abandons,"win_rate":ratio(wins,terminal)})
    n=sum(r["terminal"] for r in difficulty);w=sum(r["wins"] for r in difficulty)
    require(ratio(w,n)==metrics["level_win_rate"],"level rate mismatch")
    return {"case_id":"C03","status":"candidate_private_fixture_only","mature_population":len(players),"ordered_funnel":funnel,"mutually_exclusive_d1_outcomes":dict(outcomes),"level_version_difficulty":difficulty,"time_to_value_24h":metrics["time_to_value_24h"],"d7_retention":metrics["d7_retention"],"progression_milestone_d14":metrics["progression_milestone_d14"],"decision":"hold_pending_powered_E01_E02_and_guardrails","limitations":"D0-D1 mature registrations, chronological ordered completions, raw step flags separately reconciled. Incomplete by D1 is not permanent abandonment. Attempt-weighted descriptive difficulty, no independent-player inference or causal claim. Skill, retry stratification and full guardrails pending. Not approved for publication."}
