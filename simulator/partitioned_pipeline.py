"""Disk-backed integrated event candidate. No artifact upload or publication."""
from pathlib import Path
from tempfile import TemporaryDirectory
from hashlib import sha256
import argparse,json,os,shutil,time
from collections import Counter
import duckdb
from gameplay import generate
from canonical_config import GameConfig,read
from scenario_policy import ScenarioPolicy
from social import schedule_social
from event_validation import EventValidator

ROOT=Path(__file__).resolve().parents[1]
FIELDS=("event_id","universe_id","scenario_id","player_id","platform","region","game_version","event_name","schema_version","session_id","event_timestamp","ingested_at","properties")
TYPES={k:("INTEGER" if k=="schema_version" else "JSON" if k=="properties" else "VARCHAR") for k in FIELDS}
COLUMNS=", ".join(FIELDS)
SCHEMA=", ".join(k+" "+v for k,v in TYPES.items())
JSON_COLUMNS="{"+", ".join("'"+k+"':'"+v+"'" for k,v in TYPES.items())+"}"
SOCIAL_NAMES=("account_created","session_start","session_end","level_started","game_crashed","feature_unlocked")
def canonical(event):return json.dumps(event,sort_keys=True,separators=(",",":"),ensure_ascii=True,allow_nan=False)
def row_event(row):
    e=dict(zip(FIELDS,row));e["properties"]=json.loads(e["properties"]);return e
def file_sha(path):
    digest=sha256()
    with path.open("rb") as stream:
        for block in iter(lambda:stream.read(1024*1024),b""):digest.update(block)
    return digest.hexdigest()
def quote(p):return "'"+str(p).replace("'","''")+"'"
def batches(cursor,amount=4096):
    while True:
        rows=cursor.fetchmany(amount)
        if not rows:break
        yield rows
def logical_hash(cursor,digest=None):
    if digest is None:digest=sha256()
    count=0
    for batch in batches(cursor):
        for row in batch:
            digest.update((canonical(row_event(row))+"\n").encode());count+=1
    return count,digest.hexdigest()
def source_hash(events):
    digest=sha256()
    for e in sorted(events,key=lambda e:(e["event_timestamp"],e["event_id"])):
        digest.update((canonical(e)+"\n").encode())
    return digest.hexdigest()
def append(con,table,rows,path,validator):
    if not rows:return
    with path.open("w",encoding="utf-8") as out:
        for e in rows:
            validator.validate(e);out.write(canonical(e)+"\n")
    con.execute(f"INSERT INTO {table} ({COLUMNS}) SELECT {COLUMNS} FROM read_json(?,format='newline_delimited',columns={JSON_COLUMNS})",[str(path)])
    path.unlink()
def verify_parquet(root,expected=None):
    root=Path(root)
    m=json.loads((root/"manifest.json").read_text())
    files=sorted(root.glob("events/event_month=*/event_name=*/*.parquet"))
    listed={f["path"]:f for f in m["files"]}
    if len(listed)!=len(m["files"]) or {p.relative_to(root).as_posix() for p in root.rglob("*.parquet")}!=set(listed) or {p.relative_to(root).as_posix() for p in files}!=set(listed):raise ValueError("partition file inventory mismatch")
    for p in files:
        f=listed[p.relative_to(root).as_posix()]
        if p.stat().st_size!=f["bytes"] or file_sha(p)!=f["sha256"]:raise ValueError("partition file checksum mismatch")
    with TemporaryDirectory(prefix=".gamelens-verify-",dir=root.parent) as spill, duckdb.connect() as con:
        con.execute("SET temp_directory="+quote(spill))
        con.execute("SET memory_limit='256MB'");con.execute("SET threads=1")
        con.execute("SET preserve_insertion_order=false")
        digest=sha256();count=0;actual_kinds=Counter()
        months=sorted({p.parent.parent.name for p in files})
        for month in months:
            src="read_parquet("+quote(root/"events"/month/"event_name=*/*.parquet")+",hive_partitioning=true)"
            n,bad=con.execute(f"SELECT count(*),count(*) FILTER(WHERE cast(event_month AS VARCHAR)<>substr(event_timestamp,1,7)) FROM {src}").fetchone()
            if bad:raise ValueError("partition month mismatch")
            actual_kinds.update(dict(con.execute(f"SELECT event_name,count(*) FROM {src} GROUP BY event_name").fetchall()))
            hashed,_=logical_hash(con.execute(f"SELECT {COLUMNS} FROM {src} ORDER BY event_timestamp,event_id"),digest)
            if hashed!=n:raise ValueError("partition row count mismatch")
            count+=n
        h=digest.hexdigest()
        if count!=m["events"] or dict(actual_kinds)!=m["event_counts"]:raise ValueError("partition row count or event count mismatch")
        if h!=m["logical_sha256"] or expected is not None and h!=expected:raise ValueError("logical content mismatch")
    return m
def build(out,n=300,seed=202601,batch_size=50,reverse=False,server_row_limit=250000,scenario_enabled=True):
    """Private local output only. Refuse overwrite; clean partial builds on failure."""
    if type(n) is not int or n<1 or not 1<=batch_size<=500 or server_row_limit<1:raise ValueError("invalid profile or budget")
    out=Path(out).resolve()
    if out.exists():raise FileExistsError(out)
    out.parent.mkdir(parents=True,exist_ok=True)
    started=time.perf_counter();policy=ScenarioPolicy(scenario_enabled)
    validator=EventValidator(read("contracts/event.schema.json"))
    with TemporaryDirectory(prefix=".gamelens-",dir=out.parent) as tmp:
        work=Path(tmp);dest=work/"result";dest.mkdir();staging=work/"stage.duckdb"
        with duckdb.connect(str(staging)) as con:
            con.execute("SET memory_limit='256MB'");con.execute("SET threads=1")
            con.execute("SET temp_directory="+quote(work/"spill"))
            con.execute("SET preserve_insertion_order=false")
            con.execute(f"CREATE TABLE events ({SCHEMA})")
            starts=list(range(0,n,batch_size))
            if reverse:starts.reverse()
            peak_batch=0;peak_server=0
            for a in starts:
                events,states=generate(n,seed,reverse=reverse,integrated=True,scenario_enabled=scenario_enabled,player_indices=range(a,min(a+batch_size,n)),defer_social=True)
                peak_batch=max(peak_batch,len(events))
                append(con,"events",events,work/"batch.jsonl",validator)
                del events,states
            # Keep complete server histories together, not per-player shards.
            con.execute("CREATE TABLE roster AS SELECT player_id,json_extract_string(properties,'$.server_id') AS server_id FROM events WHERE event_name='account_created'")
            assert con.execute("SELECT count(*),count(DISTINCT player_id) FROM roster").fetchone()==(n,n)
            names=",".join(quote(x) for x in SOCIAL_NAMES)
            con.execute(f"CREATE TABLE social_input AS SELECT r.server_id,{','.join('e.'+k for k in FIELDS)} FROM events e JOIN roster r USING(player_id) WHERE e.event_name IN ({names}) ORDER BY r.server_id,e.event_timestamp,e.event_id")
            servers=con.execute("SELECT server_id,count(*) FROM social_input GROUP BY server_id ORDER BY server_id").fetchall()
            for server,rows in servers:
                if rows>server_row_limit:raise RuntimeError(f"social history exceeds row budget for {server}: {rows}")
                peak_server=max(peak_server,rows)
                group=[row_event(x) for x in con.execute(f"SELECT {COLUMNS} FROM social_input WHERE server_id=? ORDER BY event_timestamp,event_id",[server]).fetchall()]
                extra=schedule_social(group,seed,policy.cfg["universe"],scenario=policy)
                append(con,"events",extra,work/"batch.jsonl",validator)
                del group,extra
            con.execute("DROP TABLE social_input")
            total,unique=con.execute("SELECT count(*),count(DISTINCT event_id) FROM events").fetchone()
            if total!=unique:raise ValueError("duplicate event ID")
            rolling=sha256();count=0
            hash_months=[r[0] for r in con.execute("SELECT DISTINCT substr(event_timestamp,1,7) AS m FROM events ORDER BY m").fetchall()]
            for month in hash_months:
                nrows,_=logical_hash(con.execute(f"SELECT {COLUMNS} FROM events WHERE substr(event_timestamp,1,7)=? ORDER BY event_timestamp,event_id",[month]),rolling)
                count+=nrows
            digest=rolling.hexdigest();assert count==total
            kinds=dict(con.execute("SELECT event_name,count(*) FROM events GROUP BY event_name").fetchall())
            # The multi-partition COPY can retain a row-group buffer per partition
            # even with a cap on open files. Materialize only one month on disk,
            # then complete one single-file COPY before opening the next writer.
            months=[r[0] for r in con.execute("SELECT DISTINCT substr(event_timestamp,1,7) AS m FROM events ORDER BY m").fetchall()]
            payload_columns=", ".join(k for k in FIELDS if k!="event_name")
            partition_count=0;peak_partition_rows=0
            for month in months:
                con.execute(f"CREATE TABLE month_stage AS SELECT {COLUMNS} FROM events WHERE substr(event_timestamp,1,7)=?",[month])
                partitions=con.execute("SELECT event_name,count(*) FROM month_stage GROUP BY event_name ORDER BY event_name").fetchall()
                for kind,rows in partitions:
                    folder=dest/"events"/("event_month="+month)/("event_name="+kind)
                    folder.mkdir(parents=True)
                    file=folder/"data_0.parquet"
                    con.execute(f"COPY (SELECT {payload_columns} FROM month_stage WHERE event_name={quote(kind)}) TO {quote(file)} (FORMAT PARQUET,COMPRESSION ZSTD,ROW_GROUP_SIZE 16384)")
                    partition_count+=1;peak_partition_rows=max(peak_partition_rows,rows)
                con.execute("DROP TABLE month_stage")
        inventory=[]
        for p in sorted((dest/"events").rglob("*.parquet")):
            inventory.append({"path":p.relative_to(dest).as_posix(),"bytes":p.stat().st_size,"sha256":file_sha(p)})
        assert len(inventory)==partition_count
        manifest={"version":1,"universe":policy.cfg["universe"],"seed":seed,"players":n,"scenario_enabled":scenario_enabled,"calendar_start":"2024-01-01","calendar_end_exclusive":"2026-01-01","events":total,"event_counts":dict(sorted(kinds.items())),"logical_sha256":digest,"hash_encoding":"sorted event_timestamp,event_id; canonical JSON plus newline","partitions":["event_month","event_name"],"files":inventory,"file_bytes":sum(f["bytes"] for f in inventory),"peak_batch_rows":peak_batch,"peak_social_input_rows":peak_server,"server_row_limit":server_row_limit,"duckdb_memory_limit_mb":256,"write_strategy":"sequential_month_event_type","max_open_partition_writers":1,"partition_count":partition_count,"peak_partition_rows":peak_partition_rows,"batch_size":batch_size,"elapsed_seconds":round(time.perf_counter()-started,3),"limitations":"Private candidate; batch event lists and whole single-server social input bounded by configuration, DuckDB memory setting is not process RSS limit. Full scale not certified."}
        (dest/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")
        verify_parquet(dest,digest)
        if out.exists():raise FileExistsError(out)
        dest.rename(out)
    return manifest

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--out",required=True,type=Path);parser.add_argument("--profile",choices=("SMOKE","DEV","STANDARD"),default="SMOKE");parser.add_argument("--seed",type=int,default=202601);parser.add_argument("--batch-size",type=int,default=50);parser.add_argument("--allow-large-local-run",action="store_true")
    a=parser.parse_args()
    if a.profile!="SMOKE" and (not a.allow_large_local_run or os.getenv("GITHUB_ACTIONS")=="true"):parser.error("DEV/STANDARD require explicit local opt-in, never routine Actions")
    n=GameConfig().game["profiles"][a.profile]
    m=build(a.out,n,a.seed,a.batch_size);print(json.dumps({k:v for k,v in m.items() if k!="files"},indent=2))
if __name__=="__main__":main()
