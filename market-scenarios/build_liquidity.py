"""Generate verified rates/FX/energy context; unrelated to the Bitcoin models."""
import argparse
import csv
from datetime import date, datetime, timezone
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import re
from xml.etree import ElementTree as ET

UTC=timezone.utc
CFTC="https://www.cftc.gov/dea/futures/"
TREASURY="https://home.treasury.gov/resource-center/data-chart-center/interest-rates/pages/xml"
CONTRACTS={
    "eurusd":("eur","099741","leveraged_funds","lev_money_positions_", "", "financial_lf.htm","long EUR vs USD"),
    "usdjpy":("cme_jpy","097741","leveraged_funds","lev_money_positions_", "", "financial_lf.htm","long JPY vs USD: opposite direction to USD/JPY"),
    "wti":("wti","067651","managed_money","m_money_positions_","_all","petroleum_lf.htm","long WTI physical futures"),
    "us_natural_gas":("natgas","023651","managed_money","m_money_positions_","_all","nat_gas_lf.htm","long NYMEX natural gas futures"),
}

def i(ts):
    d=datetime.fromisoformat(ts.replace("Z","+00:00"))
    if d.tzinfo is None:
        raise ValueError("publication timestamp must be timezone aware")
    return d.astimezone(UTC)

def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def treasury_rows(path,fields):
    rows={}
    for e in ET.parse(path).findall(".//{*}properties"):
        d={c.tag.split("}")[-1]:c.text for c in e}
        k=date.fromisoformat(d["NEW_DATE"][:10])
        if k in rows:
            raise ValueError("duplicate Treasury date")
        vals=tuple(Decimal(d[f]) for f in fields)
        if not all(v.is_finite() for v in vals):
            raise ValueError("nonfinite Treasury yield")
        rows[k]=vals
    return rows

def treasury(nominal,real,month,cutoff):
    n=treasury_rows(nominal,("BC_2YEAR","BC_10YEAR"))
    r=treasury_rows(real,("TC_10YEAR",))
    days=[x for x in n.keys()&r.keys() if x<=cutoff.date() and x.strftime("%Y%m")==month]
    if not days:
        raise ValueError("no matched Treasury date in requested month")
    d=max(days); a,b=n[d]; c=r[d][0]
    return dict(observation_date=d.isoformat(), source="U.S. Treasury", units="percent except 10y–2y basis points",
                par_2y_pct=str(a),par_10y_pct=str(b),par_real_10y_pct=str(c),
                nominal_10y_minus_2y_bp=str(100*(b-a)),nominal_10y_minus_real_10y_pp=str(b-c),
                release_time_verified=False, kind="yield_curve_not_policy_expectation",
                interpretation="Nominal minus real is a simple same-maturity inflation compensation proxy, not a pure inflation expectation.",
                available_no_later_than_utc=cutoff.isoformat(),
                sources=[dict(url=f"{TREASURY}?data=daily_treasury_{kind}_curve&field_tdr_date_value_month={month}",sha256=hash_file(p))
                         for kind,p in (("yield",nominal),("real_yield",real))])

def fx(path, dates, source_url, cutoff):
    txt=path.read_text()
    date1,date2=date.fromisoformat(dates[0]),date.fromisoformat(dates[1])
    if date1>date2 or date2>cutoff.date() or f"Release Date: {date2:%B} {date2.day}, {date2.year}" not in txt:
        raise ValueError("H.10 source release date mismatch")
    rows=re.findall("<tr>(.*?)</tr>",txt,re.S)
    cols=re.findall(r'<th id="a([3-7])"[^>]*>\s*([^<>]+?)\s*</th>',txt)
    if len(cols)<5:
        raise ValueError("missing H.10 weekly headers")
    col,label=cols[4]
    if " ".join(label.replace(".","").split()) != f"{date1:%b} {date1.day}":
        raise ValueError("H.10 observation date does not match last column")
    output={}
    for country,key,unit in (("EMU MEMBERS","eurusd","USD per EUR"),("JAPAN","usdjpy","JPY per USD")):
        selected=[x for x in rows if re.search(r'<th id="r1"[^>]*>\s*\*?'+country+r'\s*</th>',x)]
        if len(selected)!=1:
            raise ValueError("ambiguous H.10 row")
        val,=re.findall(r'<td headers="a'+col+r' a1 r1">\s*([0-9.]+)\s*</td>',selected[0])
        output[key]=dict(value=val,unit=unit,observation_date=date1.isoformat(),
                         release_date=date2.isoformat(),source="Federal Reserve Board H.10",
                         source_url=source_url,sha256=hash_file(path),kind="weekly_release_of_daily_fx_reference_not_close_or_forecast")
    return output

def cot(root,confirmed,cutoff):
    output={}
    for market,(f,code,cohort,prefix,suffix,web,orientation) in CONTRACTS.items():
        p=root/f"cot_{f}.csv"
        with p.open(newline="") as file:
            rs=[r for r in csv.DictReader(file) if r["date"]==confirmed.isoformat()]
        if len(rs)!=1 or rs[0]["release_uncertain"].lower()!="false":
            raise ValueError(f"{market}: missing, ambiguous or unconfirmed dated positioning")
        r=rs[0]; published=i(r["available_at"])
        if published.date()<confirmed or published>cutoff:
            raise ValueError("position release unavailable at cutoff")
        oi,lo,sh=(int(r[x]) for x in ("open_interest_all",prefix+"long"+suffix,prefix+"short"+suffix))
        if oi<=0 or min(lo,sh)<0 or max(lo,sh)>oi:
            raise ValueError("invalid CFTC contracts")
        output[market]=dict(observation_date=confirmed.isoformat(),release_at_utc=published.isoformat(),
                            contract_code=code,cohort=cohort,orientation=orientation,long_contracts=lo,short_contracts=sh,
                            net_contracts=lo-sh,open_interest_contracts=oi,
                            net_as_pct_of_open_interest=round(100*(lo-sh)/oi,6),kind="positioning_not_expectation",
                            source="CFTC futures-only",source_url=CFTC+web,sha256=hash_file(p))
    return output

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--nominal",type=Path,required=True)
    p.add_argument("--real",type=Path,required=True)
    p.add_argument("--month",required=True)
    p.add_argument("--fx",type=Path,required=True)
    p.add_argument("--fx-observation",required=True)
    p.add_argument("--fx-release",required=True)
    p.add_argument("--fx-url",required=True)
    p.add_argument("--cot-dir",type=Path,required=True)
    p.add_argument("--cot-date",type=date.fromisoformat,required=True)
    p.add_argument("--inventory-release",type=Path,required=True)
    p.add_argument("--repo-sha",required=True)
    a=p.parse_args()
    now=datetime.now(UTC)
    results, errors={},{}
    for k,fun in (
        ("treasury_us",lambda:treasury(a.nominal,a.real,a.month,now)),
        ("fx_reference",lambda:fx(a.fx,(a.fx_observation,a.fx_release),a.fx_url,now)),
        ("futures_positioning",lambda:cot(a.cot_dir,a.cot_date,now)),
        ("energy_inventory",lambda:json.loads(a.inventory_release.read_text())),
    ):
        try:
            v=fun()
            if k=="energy_inventory":
                if not isinstance(v,list) or not v:
                    raise ValueError("no verified EIA reports")
                for e in v:
                    d=date.fromisoformat(e["observation_date"])
                    if e["kind"]!="official_inventory_not_price_or_expectation" or not d<=i(e["released_at_utc"]).date()<=now.date() or i(e["released_at_utc"])>now:
                        raise ValueError("invalid EIA vintage metadata")
            results[k]=v
        except (ValueError, KeyError, OSError, ArithmeticError, ET.ParseError) as e:
            errors[k]=str(e)
    if not results:
        raise ValueError(f"all source families unavailable: {errors}")
    out=dict(schema_version=1,captured_by_utc=now.isoformat(),repo_input_commit=a.repo_sha,
             blocks=results,unverified_blocks=errors,futures_curves_status="not_published_rights_unverified",
             note="Rates, FX references, trader positioning and inventories are separate from market-implied expectations and all Bitcoin models.")
    a.out.mkdir(parents=True,exist_ok=True)
    with (a.out/f"{now.date().isoformat()}.json").open("x",encoding="utf-8") as f:
        json.dump(out,f,indent=2,ensure_ascii=False,allow_nan=False);f.write("\n")

if __name__=="__main__":
    main()
