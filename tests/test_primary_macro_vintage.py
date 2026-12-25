"""No source data: synthetic releases, revisions, availability and permissions."""
import copy
import json
from pathlib import Path
import sys
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import primary_macro_vintage as M

def stamp(d): return d+"T12:00:00Z"
def record(period="2025-01-01",release="2025-02-01",capture="2025-02-02",value="3.1",unit="index",version="new_observation"):
    return {"series":"Synthetic CPI","unit":unit,"observation_period":period,"value":value,
            "release_date":release,"released_at":stamp(release),"source_url":"https://example.invalid/release",
            "captured_at_utc":stamp(capture),"availability_no_earlier_than_utc":stamp(capture),
            "version_kind":version}
def build(tmp,groups,*,reg_at="2025-02-03",freq="monthly",mutator=None):
    folder=tmp/"reports/data-publications";folder.mkdir(parents=True,exist_ok=True)
    records=[]
    for i,rs in enumerate(groups,1):
        p=f"reports/data-publications/primary-macro-2025-03-{i:02d}.json"
        raw=json.dumps(rs).encode();(tmp/p).write_bytes(raw)
        approvals=[]
        for r in rs:
            ap={k:r[k] for k in ("source_url","series","unit","observation_period","version_kind")}
            ap.update(source="synthetic",frequency=freq,kind="observation",rights_evidence="synthetic",definition_evidence="synthetic")
            approvals.append(ap)
        records.append({"path":p,"sha256":M.sha(raw),"git_blob_sha1":M.git_blob(raw),"commit":"a"*40,
                        "approval":"verified_noncommercial_derived_research","verification_evidence":"synthetic",
                        "publication_evidence":"synthetic","verified_at_utc":stamp(reg_at),
                        "public_seen_at_utc":stamp(reg_at),"registered_at_utc":stamp(reg_at),"approved_rows":approvals})
    registry={"schema":M.SCHEMA,"scope":M.SCOPE,"created_at_utc":stamp(reg_at),"artifacts":records}
    if mutator: mutator(registry)
    raw=json.dumps(registry).encode();path=tmp/"registry.json";path.write_bytes(raw)
    return path,M.sha(raw)
def load(tmp,groups,**kwargs):
    p,h=build(tmp,groups,**kwargs)
    return M.register(tmp,p,h)
K=("synthetic","Synthetic CPI","index","monthly")
def query(rows,t,**kwargs):
    return M.query(rows,K,M.utc(t),max_release_age_days=kwargs.pop("max_release_age_days",120),
                   max_period_age_days=kwargs.pop("max_period_age_days",150),**kwargs)
def test_no_before_known_max(tmp_path):
    rows=load(tmp_path,[[record()]],mutator=lambda r:r["artifacts"][0].update(public_seen_at_utc="2025-02-03T11:00:00Z",verified_at_utc="2025-02-03T10:00:00Z"))
    assert query(rows,"2025-02-03T11:59:59Z")["status"]=="unavailable"
    got=query(rows,"2025-02-03T12:00:00Z")
    assert got["rows"][0]["observation"]["value"]=="3.1"

def test_late_revision_no_backdating_or_old_period_displacement(tmp_path):
    jan=record()
    feb=record("2025-02-01","2025-03-01","2025-03-02","4.1")
    rev=record("2025-01-01","2025-03-05","2025-03-06","3.2",version="revision")
    rev["previous_estimate_value"]="999"
    def adjust(r):
        for a,d in zip(r["artifacts"],["2025-02-03","2025-03-03","2025-03-07"]):
            a.update(verified_at_utc=stamp(d),public_seen_at_utc=stamp(d),registered_at_utc=stamp(d))
    rows=load(tmp_path,[[jan],[feb],[rev]],reg_at="2025-03-07",mutator=adjust)
    a=query(rows,"2025-03-04T00:00:00Z",lags=(0,1))
    b=query(rows,"2025-03-08T00:00:00Z",lags=(0,1))
    assert [x["observation"]["value"] for x in a["rows"]]==["4.1","3.1"]
    assert [x["observation"]["value"] for x in b["rows"]]==["4.1","3.2"]
    assert len(rows)==3 and not any(r.value=="999" for r in rows)

def test_old_release_recapture_does_not_override_revision(tmp_path):
    jan=record()
    rev=record(release="2025-02-04",capture="2025-02-05",value="3.2",version="revision")
    late=copy.deepcopy(jan);late.update(captured_at_utc=stamp("2025-02-07"),availability_no_earlier_than_utc=stamp("2025-02-07"))
    rows=load(tmp_path,[[jan],[rev],[late]],reg_at="2025-02-08")
    assert len(rows)==2
    assert query(rows,"2025-02-09T00:00:00Z")["rows"][0]["observation"]["value"]=="3.2"

def test_distinct_units_and_no_missing_lag_imputation(tmp_path):
    a=record();b=record(unit="percent",value="0.3")
    march=record("2025-03-01","2025-04-01","2025-04-02","4.2")
    rows=load(tmp_path,[[a,b,march]],reg_at="2025-04-03")
    got=query(rows,"2025-04-04T00:00:00Z",lags=(0,1,2))
    assert [x["status"] for x in got["rows"]]==["known","unavailable","known"]
    assert got["rows"][2]["observation"]["value"]=="3.1"
    assert M.query(rows,("synthetic","Synthetic CPI","percent","monthly"),M.utc("2025-04-04T00:00:00Z"),max_release_age_days=90,max_period_age_days=120)["rows"][0]["observation"]["value"]=="0.3"

def test_explicit_period_and_staleness(tmp_path):
    rows=load(tmp_path,[[record()]])
    assert query(rows,"2025-02-04T00:00:00Z",period_label="2025-02-01")["status"]=="unavailable"
    assert query(rows,"2025-02-04T00:00:00Z",max_release_age_days=1)["status"]=="stale"
    assert query(rows,"2025-02-04T00:00:00Z",max_period_age_days=1)["status"]=="stale"

def test_conflicting_same_release_fails(tmp_path):
    with pytest.raises(ValueError,match="conflicting"):
        load(tmp_path,[[record()],[record(value="3.2")]])

def test_ambiguous_day_only_release_fails(tmp_path):
    a=record();b=record(value="3.2",version="revision");b["released_at"]=None
    with pytest.raises(ValueError,match="ambiguous"):
        load(tmp_path,[[a],[b]])

def test_day_only_release_valid_after_evidence(tmp_path):
    a=record();a["released_at"]=None
    rows=load(tmp_path,[[a]])
    assert query(rows,"2025-02-04T00:00:00Z")["rows"][0]["observation"]["released_at_utc"] is None

def test_digest_and_explicit_approval_gate(tmp_path):
    p,h=build(tmp_path,[[record()]])
    with pytest.raises(ValueError,match="registry digest"): M.register(tmp_path,p,"0"*64)
    (tmp_path/"reports/data-publications/primary-macro-2025-03-01.json").write_text("[]")
    with pytest.raises(ValueError,match="artifact digest"): M.register(tmp_path,p,h)
    with pytest.raises(ValueError,match="unapproved observation"):
        load(tmp_path,[[record()]],mutator=lambda r:r["artifacts"][0]["approved_rows"][0].update(unit="percent"))

def test_forbid_forecast_and_invalid_chronology(tmp_path):
    with pytest.raises(ValueError,match="only actual"):
        load(tmp_path,[[record()]],mutator=lambda r:r["artifacts"][0]["approved_rows"][0].update(kind="forecast"))
    a=record();a["released_at"]=stamp("2025-02-04")
    with pytest.raises(ValueError,match="chronology"): load(tmp_path,[[a]])
    a=record();a["availability_no_earlier_than_utc"]=stamp("2025-02-01")
    with pytest.raises(ValueError,match="precedes capture"): load(tmp_path,[[a]])

def test_extension_preserves_exact_old_approval(tmp_path):
    p,h=build(tmp_path,[[record()]])
    raw=p.read_bytes()
    b=json.loads(raw);b["created_at_utc"]=stamp("2025-02-04")
    x=json.dumps(b).encode()
    assert M.verify_registry_extension(raw,x,h,M.sha(x))==0
    b["artifacts"][0]["registered_at_utc"]=stamp("2025-02-04")
    x=json.dumps(b).encode()
    with pytest.raises(ValueError,match="old approvals"): M.verify_registry_extension(raw,x,h,M.sha(x))

def test_explicit_calendars_and_invalid_values():
    assert M.period("2025-Q1","quarterly")[0]-M.period("2024-Q4","quarterly")[0]==1
    assert M.period("2025-01-04","week-ending-saturday")[0]-M.period("2024-12-28","week-ending-saturday")[0]==1
    for s,f in [("2025-02-02","monthly"),("2025-Q5","quarterly"),("2025-01-03","week-ending-saturday")]:
        with pytest.raises(ValueError): M.period(s,f)
    for v in ("NaN","Infinity",1.3):
        with pytest.raises(ValueError): M.decimal_value(v)

def test_unsafe_path_and_duplicate_json(tmp_path):
    with pytest.raises(ValueError,match="invalid or duplicate"):
        load(tmp_path,[[record()]],mutator=lambda r:r["artifacts"][0].update(path="../outside.json"))
    with pytest.raises(ValueError,match="duplicate JSON key"): M.strict_json(b'{"x":1,"x":2}')

def test_extension_new_artifact_cannot_backdate_approval(tmp_path):
    p,h=build(tmp_path,[[record()]])
    raw=p.read_bytes()
    b=json.loads(raw);b["created_at_utc"]=stamp("2025-02-04")
    ap=copy.deepcopy(b["artifacts"][0]);ap["path"]="reports/data-publications/primary-macro-2025-03-02.json"
    ap["registered_at_utc"]=stamp("2025-02-02")
    b["artifacts"].append(ap)
    x=json.dumps(b).encode()
    with pytest.raises(ValueError,match="retrodated"): M.verify_registry_extension(raw,x,h,M.sha(x))
    ap["registered_at_utc"]=stamp("2025-02-04")
    x=json.dumps(b).encode()
    assert M.verify_registry_extension(raw,x,h,M.sha(x))==1

def test_missing_approved_row_fails(tmp_path):
    def mutate(r):
        ap=copy.deepcopy(r["artifacts"][0]["approved_rows"][0]);ap["series"]="other"
        r["artifacts"][0]["approved_rows"].append(ap)
    with pytest.raises(ValueError,match="missing approved"): load(tmp_path,[[record()]],mutator=mutate)

def test_exact_age_limits_and_future_freshness_still_no_old_fallback(tmp_path):
    rows=load(tmp_path,[[record()]])
    got=query(rows,"2025-02-04T00:00:00Z",max_release_age_days=3,max_period_age_days=4)
    assert got["status"]=="known"
    assert query(rows,"2025-02-05T00:00:00Z",max_release_age_days=3,max_period_age_days=4)["status"]=="stale"
