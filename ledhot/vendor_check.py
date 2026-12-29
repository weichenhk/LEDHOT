"""Optional, local-only reading of already registered vendor sites when the public edition lags."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import hashlib
from datetime import datetime, timedelta
from pathlib import Path

from .catalog import CHANNELS, key_of
from .collect import collect_source
from .editor import load_notes, select
from .filings import read_json, write_json
from .sources import SOURCES, report
from .publication import ACTIVE, freshness


def source_keys(scope):
    return [key for key, s in SOURCES.items() if key in ACTIVE and s.kind=="厂商官网" and (s.publisher or key) in scope]


def required_keys(data, scope, now: datetime, direct=False):
    if direct or not data.get("updated") or data.get("offline"):
        return source_keys(scope)
    if freshness(data["updated"], now) != "current":
        return source_keys(scope)
    state = {s["id"]:s["status"] for s in data["sources"]}
    return [k for k in source_keys(scope) if state.get(k)!="ok"]


def reconcile(key, old, rows, samples, state, now, catalog):
    """No release inference from menu names. Match the last public list before looking for changes."""
    today=now.date().isoformat()
    previous=old.get("catalogs",{})
    saved=old.get("observations",[])
    records=[]
    for row in old.get("reports",[]):
        try:
            if row["source"]==key:
                records.append(report(key,row["url"],row["title"],row["day"],row.get("time","")))
        except (TypeError,ValueError,KeyError):
            continue
    selected=select(records,rows,now,load_notes())
    channels={}
    for name, channel in CHANNELS.items():
        if channel.source!=key:
            continue
        baseline=catalog.get(name,{}).get("values",[])
        history=previous.get(name,{})
        current=samples.get(name) or []
        known=set(history.get("known",[]))|{key_of(s) for s in baseline}
        prior=history.get("values") or baseline
        if prior and len(current)<len(prior)*.55:
            current=[]
        if known and current:
            additions=[v for v in current if key_of(v) not in known]
            if additions:
                saved.append(dict(channel=name,day=today,names=additions))
        channels[name]=dict(known=sorted(known|{key_of(s) for s in current}),values=current or prior)
    expiry=(now.date()-timedelta(days=44)).isoformat()
    return dict(lastCheck=now.isoformat(timespec="seconds"),status=state["status"],
                lastFull=now.isoformat(timespec="seconds") if state["status"]=="ok" else old.get("lastFull"),
                reports=[r.export() for r in selected if r.day>=expiry],
                observations=[v for v in saved if v["day"]>=expiry],catalogs=channels)


def unseen(key, record, data, catalog, now):
    co=SOURCES[key].publisher or key
    public_links={r["url"] for e in data["events"]+data["archive"] for r in e["reports"]}
    expiry=(now.date()-timedelta(days=44)).isoformat()
    for r in record.get("reports",[]):
        if r["day"]<expiry or r["url"] in public_links:
            continue
        row=report(key,r["url"],r["title"],r["day"],r.get("time",""))
        uid=hashlib.sha256(row.url.encode()).hexdigest()[:16]
        yield dict(id="vendor-"+uid,day=row.day,clock="官网标注日",kind="本机补查",
                   title=row.title,text=row.title,url=row.url,company=co)
    for snap in record.get("observations",[]):
        channel=CHANNELS.get(snap["channel"])
        if not channel or channel.source!=key or snap["day"]<expiry:
            continue
        published={key_of(v) for v in catalog.get(snap["channel"],{}).get("values",[])}
        names=[v for v in snap["names"] if key_of(v) not in published]
        if not names:
            continue
        title=channel.name+" · "+"、".join(names)
        uid=hashlib.sha256((snap["channel"]+title).encode()).hexdigest()[:16]
        yield dict(id="vendor-list-"+uid,company=co,title=title,text=title,day=snap["day"],
                   clock="本机首次观察日",kind="目录变化",url=channel.url)


def supplement(data,scope,now,cache:Path,*,offline=False,direct=False):
    """Results never leave the computer. Failures do not erase older observations."""
    keys=[] if offline else required_keys(data,scope,now,direct)
    catalog={r["id"]:r for r in data["control"]["catalogs"]}
    details=[]
    leads=[]
    cache.mkdir(exist_ok=True,parents=True)
    if keys:
        print(f"本机补查 {len(keys)} 个厂商来源。只读取公开列表，不会向网站发布。",flush=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            for key,(rows,state,samples) in zip(keys,pool.map(collect_source,keys),strict=True):
                path=cache/(key+".json")
                updated=reconcile(key,read_json(path,{}),rows,samples,state,now,catalog)
                write_json(path,updated)
    for key in source_keys(scope):
        prior=read_json(cache/(key+".json"),{})
        if not prior:
            continue
        entries=list(unseen(key,prior,data,catalog,now))
        leads.extend(entries)
        details.append(dict(id=key,name=SOURCES[key].name,active=key in keys,status=prior["status"],
                            checked=prior["lastCheck"],lastFull=prior.get("lastFull"),count=len(entries)))
    return leads,details
