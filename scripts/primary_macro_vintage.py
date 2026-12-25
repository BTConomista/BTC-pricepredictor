"""Approved, append-only observation vintages. No downloads or model fit."""
from __future__ import annotations

import argparse
import calendar
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re

SCHEMA="primary-macro-observation-v1"
SCOPE="forward_observation_audit_only"
MAX_BYTES=2*1024*1024
PATH=re.compile(r"reports/data-publications/primary-macro-[0-9]{4}-[0-9]{2}-[0-9]{2}\.json")
HEX40=re.compile(r"[0-9a-f]{40}")
HEX64=re.compile(r"[0-9a-f]{64}")
VERSIONS={"new_observation","advance_estimate","second_estimate","third_estimate","revision","final_estimate","first_estimate"}


def sha(raw): return hashlib.sha256(raw).hexdigest()
def git_blob(raw): return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()


def strict_json(raw):
    def pairs(xs):
        result={}
        for k,v in xs:
            if k in result: raise ValueError("duplicate JSON key")
            result[k]=v
        return result
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=lambda x: (_ for _ in ()).throw(ValueError("nonfinite JSON")))


def read(path):
    if path.is_symlink() or not path.is_file(): raise ValueError("expected regular file")
    with path.open("rb") as f: raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES: raise ValueError("artifact too large")
    return raw


def utc(s):
    if not isinstance(s,str) or "T" not in s: raise ValueError("explicit UTC timestamp required")
    t=datetime.fromisoformat(s.replace("Z","+00:00"))
    if t.utcoffset()!=timedelta(0): raise ValueError("explicit UTC timestamp required")
    return t.astimezone(timezone.utc)


def iso(t): return t.isoformat().replace("+00:00","Z")


def day(s):
    if not isinstance(s,str) or date.fromisoformat(s).isoformat()!=s: raise ValueError("invalid ISO date")
    return date.fromisoformat(s)


def period(s,freq):
    """Return ordinal and actual last date of an explicitly defined period."""
    if freq=="quarterly":
        if not isinstance(s,str) or not re.fullmatch(r"[0-9]{4}-Q[1-4]",s): raise ValueError("invalid quarter")
        year,q=int(s[:4]),int(s[-1]);m=3*q
        return year*4+q-1,date(year,m,calendar.monthrange(year,m)[1])
    d=day(s)
    if freq=="monthly":
        if d.day!=1: raise ValueError("monthly label must be first date")
        return d.year*12+d.month-1,date(d.year,d.month,calendar.monthrange(d.year,d.month)[1])
    if freq=="week-ending-saturday":
        if d.weekday()!=5: raise ValueError("weekly period must end Saturday")
        return d.toordinal()//7,d
    if freq=="daily": return d.toordinal(),d
    raise ValueError("explicit supported frequency required")


def str_field(x,key):
    v=x[key]
    if not isinstance(v,str) or not v.strip(): raise ValueError(f"invalid {key}")
    return v


def decimal_value(v):
    if not isinstance(v,str): raise ValueError("exact decimal string required")
    try: result=Decimal(v)
    except InvalidOperation as e: raise ValueError("invalid decimal") from e
    if not result.is_finite(): raise ValueError("nonfinite observation")
    return result


@dataclass(frozen=True)
class Observation:
    key: tuple
    observation_period: str
    ordinal: int
    end_date: date
    value: str
    release_date: date
    release_at: datetime|None
    version_kind: str
    captured_at: datetime
    verified_at: datetime
    public_seen_at: datetime
    registered_at: datetime
    known_at: datetime
    artifact_sha256: str
    artifact_commit: str
    source_url: str

    def version(self):
        return (self.release_date,self.release_at)

    def json(self):
        return {"source":self.key[0],"series":self.key[1],"unit":self.key[2],
                "frequency":self.key[3],"kind":"observation","observation_period":self.observation_period,
                "value":self.value,"release_date":str(self.release_date),
                "released_at_utc":None if self.release_at is None else iso(self.release_at),
                "version_kind":self.version_kind,"known_at_utc":iso(self.known_at),
                "captured_at_utc":iso(self.captured_at),"verified_at_utc":iso(self.verified_at),
                "public_seen_at_utc":iso(self.public_seen_at),"registered_at_utc":iso(self.registered_at),
                "artifact_sha256":self.artifact_sha256,"artifact_commit":self.artifact_commit,
                "source_url":self.source_url}


def approval_identity(x):
    return tuple(str_field(x,k) for k in ("source_url","series","unit","observation_period","version_kind"))


def register(root, registry_path, registry_sha):
    """Registry hash is supplied by independently trusted caller, not auto-generated here."""
    if not HEX64.fullmatch(registry_sha): raise ValueError("expected registry SHA256")
    raw=read(registry_path)
    if sha(raw)!=registry_sha: raise ValueError("registry digest mismatch")
    registry=strict_json(raw)
    if registry["schema"]!=SCHEMA or registry["scope"]!=SCOPE: raise ValueError("registry scope not approved")
    registry_created=utc(registry["created_at_utc"])
    artifacts=registry["artifacts"]
    if not isinstance(artifacts,list) or not artifacts: raise ValueError("no approved artifacts")
    out=[]; seen_paths=set()
    for a in artifacts:
        path=str_field(a,"path")
        if not PATH.fullmatch(path) or path in seen_paths: raise ValueError("invalid or duplicate artifact path")
        seen_paths.add(path)
        # Bind evidence to exact report bytes and ref, never a provider hostname or catalog tag.
        if a["approval"]!="verified_noncommercial_derived_research" or not HEX40.fullmatch(a["commit"]):
            raise ValueError("unapproved artifact")
        str_field(a,"verification_evidence")
        str_field(a,"publication_evidence")
        verified,public=utc(a["verified_at_utc"]),utc(a["public_seen_at_utc"])
        registered=utc(a["registered_at_utc"])
        if registered<max(verified,public) or registered>registry_created:
            raise ValueError("registration before evidence or after registry creation")
        file=root/path
        if any(p.is_symlink() for p in (root,root/"reports",root/"reports/data-publications")):
            raise ValueError("symlink artifact directory")
        b=read(file)
        if sha(b)!=a["sha256"] or git_blob(b)!=a["git_blob_sha1"]:
            raise ValueError("artifact digest mismatch")
        rows=strict_json(b)
        if not isinstance(rows,list) or not rows: raise ValueError("empty artifact")
        approvals={}
        for ap in a["approved_rows"]:
            id_=approval_identity(ap)
            if id_ in approvals: raise ValueError("duplicate approval")
            if ap["kind"]!="observation": raise ValueError("only actual observations permitted")
            str_field(ap,"source")
            str_field(ap,"rights_evidence")
            str_field(ap,"definition_evidence")
            period(ap["observation_period"],ap["frequency"])
            approvals[id_]=ap
        seen_rows=set()
        for row in rows:
            rid=approval_identity(row)
            if rid in seen_rows or rid not in approvals: raise ValueError("duplicate or unapproved observation")
            seen_rows.add(rid)
            ap=approvals[rid]
            if row["version_kind"] not in VERSIONS or row.get("kind","observation")!="observation":
                raise ValueError("unrecognized observation version")
            ordinal,end_date=period(row["observation_period"],ap["frequency"])
            release=day(row["release_date"])
            released=None if row["released_at"] is None else utc(row["released_at"])
            captured=utc(row["captured_at_utc"]);declared=utc(row["availability_no_earlier_than_utc"])
            if end_date>release or release>captured.date() or (released and (released.date()!=release or released>captured)):
                raise ValueError("observation/release/capture chronology invalid")
            if declared<captured or min(verified,public)<captured:
                raise ValueError("availability or evidence precedes capture")
            known=max(t for t in (released,captured,declared,verified,public,registered) if t is not None)
            decimal_value(row["value"])
            # previous_estimate_value deliberately not made a vintage.
            key=(ap["source"],row["series"],row["unit"],ap["frequency"])
            out.append(Observation(key,row["observation_period"],ordinal,end_date,row["value"],release,released,
                row["version_kind"],captured,verified,public,registered,known,a["sha256"],a["commit"],row["source_url"]))
        if seen_rows!=approvals.keys(): raise ValueError("missing approved observation")
    return validate_versions(out)


def verify_registry_extension(previous_raw,next_raw,previous_sha,next_sha):
    """Existing artifact approvals, timestamps and hashes cannot be rewritten."""
    if sha(previous_raw)!=previous_sha or sha(next_raw)!=next_sha:
        raise ValueError("registry digest mismatch")
    old,new=strict_json(previous_raw),strict_json(next_raw)
    for r in (old,new):
        if r["schema"]!=SCHEMA or r["scope"]!=SCOPE:
            raise ValueError("registry scope not approved")
    if utc(new["created_at_utc"])<utc(old["created_at_utc"]):
        raise ValueError("registry creation moved backwards")
    def index(r):
        items={a["path"]:a for a in r["artifacts"]}
        if len(items)!=len(r["artifacts"]): raise ValueError("duplicate artifact path")
        return items
    a,b=index(old),index(new)
    if any(b.get(k)!=v for k,v in a.items()):
        raise ValueError("old approvals must remain byte-semantically identical")
    for k in b.keys()-a.keys():
        if not utc(old["created_at_utc"])<=utc(b[k]["registered_at_utc"])<=utc(new["created_at_utc"]):
            raise ValueError("new approval is retrodated or future")
    return len(b)-len(a)

def validate_versions(rows):
    grouped={}
    for r in rows:
        k=(r.key,r.ordinal,r.release_date)
        versions=grouped.setdefault(k,{})
        v=r.release_at
        # A day-only time cannot be ordered against another release on that day.
        if versions and (v is None or None in versions) and v not in versions:
            raise ValueError("ambiguous release order")
        if v in versions:
            old=versions[v]
            if decimal_value(r.value)!=decimal_value(old.value) or r.version_kind!=old.version_kind:
                raise ValueError("conflicting same-release version")
            if (r.known_at,r.artifact_sha256)<(old.known_at,old.artifact_sha256):
                versions[v]=r
        else: versions[v]=r
    result=[r for versions in grouped.values() for r in versions.values()]
    return sorted(result,key=lambda r:(r.key,r.ordinal,r.release_date,r.release_at or datetime.min.replace(tzinfo=timezone.utc),r.known_at))


def query(rows,key,asof,*,max_release_age_days,max_period_age_days,period_label=None,lags=(0,)):
    """Select latest reference period known by asof, then latest release for exact calendar lag."""
    if type(max_release_age_days) is not int or type(max_period_age_days) is not int or min(max_release_age_days,max_period_age_days)<0:
        raise ValueError("explicit nonnegative age limits required")
    if not lags or any(type(x) is not int or x<0 for x in lags) or len(set(lags))!=len(lags):
        raise ValueError("nonnegative unique calendar lags required")
    if key not in {r.key for r in rows}: raise ValueError("series/source/unit/frequency not registered")
    observed={}
    for r in rows:
        if r.key!=key or r.known_at>asof: continue
        old=observed.get(r.ordinal)
        if old is None or r.release_date>old.release_date or (
            r.release_date==old.release_date and r.release_at and old.release_at and r.release_at>old.release_at):
            observed[r.ordinal]=r
    want=period(period_label,key[3])[0] if period_label is not None else max(observed,default=None)
    base=observed.get(want)
    if base is None:
        return {"as_of_utc":iso(asof),"status":"unavailable","reason":"no_known_requested_period","rows":[]}
    if (asof.date()-base.release_date).days>max_release_age_days or (asof.date()-base.end_date).days>max_period_age_days:
        return {"as_of_utc":iso(asof),"status":"stale","reason":"explicit_age_limit","rows":[]}
    result=[]
    for lag in lags:
        r=observed.get(want-lag)
        result.append({"lag":lag,"status":"known" if r else "unavailable","observation":r.json() if r else None})
    return {"as_of_utc":iso(asof),"status":"known","rows":result}


def audit(rows,asof):
    return {"scope":SCOPE,"versions":len(rows),"series_unit_frequency_keys":len({r.key for r in rows}),
            "by_source":dict(sorted(Counter(r.key[0] for r in rows).items())),
            "known_at_as_of":sum(r.known_at<=asof for r in rows),"as_of_utc":iso(asof),
            "latest_known_at_utc":iso(max(r.known_at for r in rows)),
            "training_or_model_promotion":False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root",type=Path,required=True)
    p.add_argument("--registry",type=Path,required=True)
    p.add_argument("--registry-sha256",required=True)
    p.add_argument("--as-of",required=True)
    sub=p.add_subparsers(dest="action",required=True)
    sub.add_parser("audit")
    q=sub.add_parser("query")
    for x in ("source","series","unit","frequency"): q.add_argument("--"+x,required=True)
    q.add_argument("--max-release-age-days",required=True,type=int)
    q.add_argument("--max-period-age-days",required=True,type=int)
    q.add_argument("--period")
    q.add_argument("--lag",type=int,action="append")
    a=p.parse_args()
    try:
        rows=register(a.root,a.registry,a.registry_sha256)
        asof=utc(a.as_of)
        if asof>datetime.now(timezone.utc): raise ValueError("as-of cannot be in future")
        result=audit(rows,asof) if a.action=="audit" else query(rows,(a.source,a.series,a.unit,a.frequency),asof,
            max_release_age_days=a.max_release_age_days,max_period_age_days=a.max_period_age_days,
            period_label=a.period,lags=tuple(a.lag or [0]))
        print(json.dumps(result,indent=2,sort_keys=True,allow_nan=False))
    except (ValueError,TypeError,KeyError,OSError) as exc: p.exit(2,f"vintage gate: {exc}\n")

if __name__=="__main__": main()
