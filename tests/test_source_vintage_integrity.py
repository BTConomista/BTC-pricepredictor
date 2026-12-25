"""Regression cases for evidence and revision gates. All rows synthetic."""
import sys
from pathlib import Path
import pandas as pd
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import data_store as DS
import point_in_time as PIT

@pytest.fixture
def isolated(tmp_path,monkeypatch):
    monkeypatch.setattr(DS,"PUBLIC",tmp_path)
    monkeypatch.setattr(PIT,"ROOT",tmp_path)
    monkeypatch.setattr(PIT,"_CATALOG_CACHE",{})
    return tmp_path

def row(v):
    return pd.DataFrame({"date":["2026-01-01"],"available_at":["2026-01-02T00:00:00Z"],"value":[v]})

def test_one_dollar_revision_not_hidden_by_relative_tolerance(isolated):
    old=row(40800000000000);new=row(40800000000001)
    got=DS.keep_history("prova/value.csv",old,new,["date"])
    assert got.iloc[0]["value"]==40800000000001
    log=pd.read_csv(isolated/DS.REVISIONS,dtype=str)
    assert log.iloc[0]["old_value"]=="40800000000000"
    assert log.iloc[0]["new_value"]=="40800000000001"
    assert pd.Timestamp(log.iloc[0]["detected_at_utc"]).tzinfo is not None

def test_decimals_and_formatting_distinct(isolated):
    a=row("9007199254740993.01");b=row("9007199254740993.010")
    DS.keep_history("prova/value.csv",a,b,["date"])
    assert not (isolated/DS.REVISIONS).exists()
    c=row("9007199254740993.02")
    DS.keep_history("prova/value.csv",a,c,["date"])
    log=pd.read_csv(isolated/DS.REVISIONS,dtype=str)
    assert log.iloc[0]["new_value"]=="9007199254740993.02"

def test_initial_and_timezone_equivalent_duplicates_rejected(isolated):
    duplicate=pd.concat([row(1),row(2)],ignore_index=True)
    with pytest.raises(ValueError): DS.keep_history("x",None,duplicate,["date"])
    duplicate["date"]=["2026-01-01T00:00:00Z","2026-01-01T01:00:00+01:00"]
    with pytest.raises(ValueError): DS.keep_history("x",row(1),duplicate,["date"])
    bad=row(1);bad["date"]=None
    with pytest.raises(ValueError): DS._check(bad,"x")
    with pytest.raises(ValueError): DS.keep_history("x",None,bad,["date"])

@pytest.mark.parametrize("f",["fred/series.csv","alfred/series_vintages.csv","timeframes/yahoo/x_1h.csv",
                             "private/binance/x.csv","coinmetrics/x.csv","cmc_global/x.csv","defillama/x.csv",
                             "private/deribit/x.csv"])
def test_restricted_provider_before_any_read(isolated,monkeypatch,f):
    monkeypatch.setattr(PIT,"_CATALOG_CACHE",{f:"ok"})
    def no_read(*args,**kw):
        raise AssertionError("unexpected series read")
    monkeypatch.setattr(pd,"read_csv",no_read)
    with pytest.raises(PIT.PointInTimeError,match="quarantena"):
        PIT.load_pit(f,allow={"ok","vintage","rischio_hindsight","serve_vintage"})

def test_false_string_and_unknown_flags_are_not_verified():
    f=PIT._verified_flag(pd.Series(["True","False","unknown",None,True,False]))
    assert f.tolist()==[True,False,False,False,True,False]

def test_asof_rejects_conflicting_same_time_but_allows_exact_duplicate():
    df=pd.DataFrame({"available_at":pd.to_datetime(["2026-01-02T00:00:00Z"]*2,utc=True),"value":[1,2]})
    df.attrs.update(pit_status="ok",pit_file="synthetic/example")
    with pytest.raises(PIT.PointInTimeError,match="confliggenti"):
        PIT.asof(df,["2026-01-03T00:00:00Z"],["value"])
    df["value"]=1
    assert PIT.asof(df,["2026-01-03T00:00:00Z"],["value"]).iloc[0]["value"]==1

def test_transitive_revision_quarantine(isolated,monkeypatch):
    a,b,c="base/x.csv","timeframes/base/x_1h.csv","timeframes/base/x_4h.csv"
    (isolated/"timeframes").mkdir()
    pd.DataFrame({"file":[b,c],"base_file":[a,b]}).to_csv(isolated/"timeframes/catalog.csv",index=False)
    pd.DataFrame({"file":[a]}).to_csv(isolated/DS.REVISIONS,index=False)
    monkeypatch.setattr(PIT,"_CATALOG_CACHE",{c:"ok"})
    assert PIT._status_of(c)=="rivista_senza_vintage"

def test_quarantine_in_transitive_parent_even_without_revision(isolated,monkeypatch):
    x,y="timeframes/derived/x_4h.csv","timeframes/derived/x_1h.csv"
    (isolated/"timeframes").mkdir()
    pd.DataFrame({"file":[x,y],"base_file":[y,"fred/x.csv"]}).to_csv(isolated/"timeframes/catalog.csv",index=False)
    monkeypatch.setattr(PIT,"_CATALOG_CACHE",{x:"ok"})
    with pytest.raises(PIT.PointInTimeError,match="dipendenza|quarantena"):
        PIT._status_of(x)

def test_catalog_audit_never_approves_even_ok(isolated):
    import source_policy_audit as A
    f=isolated/"meta.csv"
    pd.DataFrame({"file":["fred/x.csv","fed_board/y.csv"],"source":["fred","fed_board"],"pit_status":["ok","ok"]}).to_csv(f,index=False)
    result=A.inspect_catalog(f)
    assert result["legacy_ok_but_quarantined"]==1
    assert result["approved_for_model_by_this_audit"]==0
    assert result["by_source_policy"]=={"primary_candidate_requires_exact_evidence":1,"quarantined":1}
    with pytest.raises(ValueError): A.provider_for("private/../fred/x.csv")

def test_unchanged_value_cannot_rewrite_availability(isolated):
    old=row(100);new=row(100)
    new["available_at"]="2026-01-01T04:00:00Z"
    result=DS.keep_history("x",old,new,["date"])
    assert result.iloc[0]["available_at"]=="2026-01-02T00:00:00Z"
    assert not (isolated/DS.REVISIONS).exists()

def test_revision_logging_cannot_be_disabled(isolated):
    with pytest.raises(ValueError,match="revisione non registrabile"):
        DS.keep_history("x",row(1),row(2),["date"],log_revisions=False)
    assert not (isolated/DS.REVISIONS).exists()

def test_unverified_clock_fixture_loaded_conservatively(isolated,monkeypatch):
    folder=isolated/"example";folder.mkdir()
    f="example/release.csv"
    (isolated/f).write_text("date,available_at,value,release_time_verified\n"
      "2026-01-01,2026-01-02T13:30:00Z,1,False\n"
      "2026-02-01,2026-02-02T13:30:00Z,2,unknown\n"
      "2026-03-01,2026-03-02T13:30:00Z,3,True\n")
    monkeypatch.setattr(PIT,"_CATALOG_CACHE",{f:"ok"})
    got=PIT.load_pit(f,unverified_time="end_of_day")
    assert got["available_at"].dt.hour.tolist()==[5,5,13]
