"""Archive public research feeds as seen at collection time. No credentials or trading."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import io
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
from decimal import Decimal
from pathlib import Path
import subprocess
import time
from urllib.parse import urlencode
import zipfile

UTC = timezone.utc
def now():
    return datetime.now(UTC)

def epoch(d):
    return int(datetime.combine(d, datetime.min.time(), UTC).timestamp())

def source(url, **query):
    return url + ('?' + urlencode(query) if query else '')

def payload(url):
    for attempt in range(2):
        result = subprocess.run(
            ['curl', '--silent', '--show-error', '--fail', '--max-time', '30',
             '--max-filesize', '16000000', '--compressed', url],
            capture_output=True, check=False)
        retrieved = now()
        if result.returncode == 0:
            try:
                return json.loads(result.stdout), result.stdout, retrieved
            except ValueError:
                pass
        if attempt == 0:
            time.sleep(2)
    raise ValueError('download/JSON validation failed: ' + result.stderr.decode(errors='replace')[:250])

def raw_payload(url):
    """Bytes as served (zip archives), with the same curl options as payload()."""
    result = subprocess.run(
        ['curl', '--silent', '--show-error', '--fail', '--max-time', '60',
         '--max-filesize', '16000000', url],
        capture_output=True, check=False)
    if result.returncode != 0:
        raise ValueError('download failed: ' + result.stderr.decode(errors='replace')[:250])
    return result.stdout, now()

def inspect(rows, key, required=(), allow_empty=False):
    if not isinstance(rows, list) or (not rows and not allow_empty):
        raise ValueError('empty or invalid list')
    vals = [r[key] for r in rows]
    if len(set(vals)) != len(vals):
        raise ValueError(f'duplicate keys: {key}')
    fields = {f:sum(r.get(f) is not None for r in rows) for f in required}
    return dict(rows=len(rows), first=min(vals, default=None), last=max(vals, default=None),
                available_fields=fields, missing_fields=[f for f,n in fields.items() if not n])

CM='https://community-api.coinmetrics.io/v4/timeseries/asset-metrics'
METRICS=tuple('AdrActCnt AdrBalCnt BlkCnt CapMVRVCur CapMrktCurUSD FeeTotNtv FlowInExNtv FlowOutExNtv SplyExNtv HashRate IssTotNtv SplyCur TxCnt TxTfrCnt ROI30d volume_reported_spot_usd_1d'.split())
CMC='https://api.coinmarketcap.com/data-api/v3/global-metrics/quotes/historical'
LLAMA='https://stablecoins.llama.fi/stablecoincharts/all'
B='https://fapi.binance.com'
# Binance answers HTTP 451 to its REST API from restricted countries (US cloud servers included).
# The public archive is not restricted: closed UTC days, sha256 CHECKSUM per file, published the
# day after. Default source for Binance; the REST API only with --binance-api.
BV='https://data.binance.vision/'
O='https://www.okx.com'
ETF='https://www.tftc.io/bitcoin-etf-flows/data.json'
KRAKEN='https://futures.kraken.com/api/charts/v1/analytics/PF_XBTUSD/liquidation-volume'

def binance_archive_tasks(d):
    """Last three closed UTC days (overlap recovers a missed run) and the last closed month of funding.
    metrics = open interest and long/short ratios every 5 minutes; premium index 1m = input of the
    funding formula (official funding is only published in monthly files)."""
    for k in range(1, 4):
        day=(d-timedelta(days=k)).isoformat()
        yield 'binance_btcusdt_metrics_'+day,'data/futures/um/daily/metrics/BTCUSDT/BTCUSDT-metrics-'+day+'.zip'
        yield 'binance_btcusdt_premium_1m_'+day,'data/futures/um/daily/premiumIndexKlines/BTCUSDT/1m/BTCUSDT-1m-'+day+'.zip'
    month=(d.replace(day=1)-timedelta(days=1)).strftime('%Y-%m')
    yield 'binance_btcusdt_funding_'+month,'data/futures/um/monthly/fundingRate/BTCUSDT/BTCUSDT-fundingRate-'+month+'.zip'

def collect_archive(out, job):
    label,key=job
    url=BV+key
    try:
        raw,seen=raw_payload(url)
        expected=raw_payload(url+'.CHECKSUM')[0].decode().split()[0]
        if sha256(raw).hexdigest()!=expected:
            raise ValueError('sha256 does not match the published CHECKSUM')
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            lines=z.read(z.namelist()[0]).decode().splitlines()
        rows=len(lines)-(1 if lines and lines[0][:1].isalpha() else 0)
        if rows<=0:
            raise ValueError('empty file')
        name=label+'.zip'
        (out/name).write_bytes(raw)
        return dict(source=label,url=url,captured_at_utc=seen.isoformat(),file=name,
                    sha256=expected,checksum_verified=True,status='captured',rows=rows)
    except Exception as exc:
        # yesterday's daily file, or last month's funding in the first days of a month, can appear
        # late: a 404 then means "not published yet", not a failing source
        today=now().date()
        late='404' in str(exc) and (label.endswith((today-timedelta(days=1)).isoformat())
                                    or ('_funding_' in label and today.day<=5))
        return dict(source=label,url=url,captured_at_utc=now().isoformat(),
                    status='not_published_yet' if late else 'unverified',reason=str(exc))

def tasks(d, binance_api=False):
    if binance_api:
        yield 'binance_btcusdt_funding',source(B+'/fapi/v1/fundingRate',symbol='BTCUSDT',limit=24),lambda j:inspect(j,'fundingTime',('fundingRate',))
        yield 'binance_btcusdt_oi_5m',source(B+'/futures/data/openInterestHist',symbol='BTCUSDT',period='5m',limit=500),lambda j:inspect(j,'timestamp',('sumOpenInterest','sumOpenInterestValue'))
    yield 'okx_btcusdt_funding',source(O+'/api/v5/public/funding-rate-history',instId='BTC-USDT-SWAP',limit=30),lambda j:inspect(j['data'],'fundingTime',('realizedRate',))
    yield 'okx_btcusdt_oi_snapshot',source(O+'/api/v5/public/open-interest',instType='SWAP',instId='BTC-USDT-SWAP'),lambda j:inspect(j['data'],'ts',('oi','oiCcy','oiUsd'))
    for asset,metrics,start in [('btc',METRICS,'2009-01-03'),('eth',('CapMrktCurUSD',),'2015-07-30')]:
        yield 'coinmetrics_'+asset,source(CM,assets=asset,metrics=','.join(metrics),frequency='1d',start_time=start,page_size=10000,ignore_unsupported_errors='true'),lambda j,m=metrics: {**inspect(j['data'],'time',m),'pagination_pending':bool(j.get('next_page_url'))}
    for n,sid in [('total',None),('usdt',1),('usdc',2)]:
        yield 'defillama_stable_'+n,source(LLAMA,**({'stablecoin':sid} if sid else {})),lambda j:inspect(j,'date',('totalCirculatingUSD',))
    yield 'defillama_tvl','https://api.llama.fi/v2/historicalChainTvl',lambda j:inspect(j,'date',('tvl',))
    yield 'tftc_us_spot_btc_etf',ETF,etf_inspect
    # Closed UTC days only. Recover a missed run through the overlapping window.
    start,end=epoch(d-timedelta(days=3)),epoch(d)
    yield 'kraken_pf_xbtusd_hourly_liquidations',source(KRAKEN,since=start,to=end-1,interval=3600),lambda j: liquidation_inspect(j,start,end)

def liquidation_inspect(j,start,end):
    r=j['result']
    ts,values=r['timestamp'],r['data']
    if j.get('errors') or len(ts)!=len(values) or len(set(ts))!=len(ts):
        raise ValueError('Kraken invalid data or duplicate timestamp')
    by_time=dict(zip(ts,values))
    expected=set(range(start,end,3600))
    good={t for t in expected if t in by_time and by_time[t] is not None}
    if not good or any(not Decimal(str(by_time[t])).is_finite() or Decimal(str(by_time[t]))<0 for t in good):
        raise ValueError('Kraken has no valid closed hourly buckets')
    return dict(rows=len(ts),first=min(ts),last=max(ts),
                missing_closed_hours=len(expected-good), pagination_pending=bool(r.get('more')),
                partial=bool(expected-good) or bool(r.get('more')),
                closed_hours_with_nonzero=sum(Decimal(str(by_time[t]))>0 for t in good))

def etf_inspect(j):
    if j.get('license')!='https://creativecommons.org/licenses/by/4.0/':
        raise ValueError('check dataset and current licence')
    rows = next(v for v in j.values() if isinstance(v,list) and v and isinstance(v[0],dict) and 'date' in v[0] and 'netFlowUsd' in v[0])
    return {**inspect(rows,'date',('netFlowUsd','perEtfUsd')), 'attribution':j.get('attribution'), 'license':j['license']}

def cmc_tasks():
    high = int(now().timestamp())
    low = epoch(date(2013,4,28))
    while low < high:
        end=min(low+365*86400, high)
        yield f'cmc_global_{datetime.fromtimestamp(low,UTC):%Y%m%d}',source(CMC,format='chart',interval='1d',timeStart=low,timeEnd=end),lambda j:inspect(j['data']['quotes'],'timestamp',('quote','btcDominance','ethDominance'))
        low=end

def collect(out, run, job):
    label,url,check=job
    try:
        j, raw, seen=payload(url)
        info=check(j)
        name=label+'.json'
        (out/name).write_bytes(raw)
        if label == 'binance_btcusdt_oi_5m':
            ts = sorted(row['timestamp'] for row in j)
            info['missing_5m_inside_response'] = sum(max(0,(b-a)//300000-1) for a,b in zip(ts,ts[1:]))
        return dict(source=label,url=url,captured_at_utc=seen.isoformat(),file=name,
                    sha256=sha256(raw).hexdigest(),status='partial' if info.get('pagination_pending') or info.get('partial') or info.get('missing_fields') else 'captured',
                    **info)
    except Exception as exc:
        return dict(source=label,url=url,captured_at_utc=now().isoformat(),status='unverified',reason=str(exc))

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--binance-api',action='store_true',
                   help='also call the Binance REST API (HTTP 451 from restricted countries, US cloud included)')
    args=p.parse_args()
    started=now()
    run=started.strftime('%Y%m%dT%H%M%SZ')
    base=args.out
    base.mkdir(mode=0o700,parents=True,exist_ok=True)
    out=base/run
    out.mkdir(mode=0o700)
    with ThreadPoolExecutor(max_workers=6) as pool:
        future=pool.submit(lambda:list(map(lambda job:collect(out,run,job),tasks(started.date(),args.binance_api))))
        archive=pool.submit(lambda:[collect_archive(out,job) for job in binance_archive_tasks(started.date())])
        cmc=[]
        for job in cmc_tasks():
            cmc.append(collect(out,run,job))
            time.sleep(1.2)
        summary=future.result()+archive.result()+cmc
    coverage=dict(run=run,started_at_utc=started.isoformat(),completed_at_utc=now().isoformat(),
                  warning='These are snapshots of what each source returned. Do not backdate availability to observation timestamps.',
                  results=summary)
    (out/'manifest.json').write_text(json.dumps(coverage,indent=2,ensure_ascii=False)+'\n')
    with zipfile.ZipFile(base/f'btc-priority-{run}.zip','x',compression=zipfile.ZIP_DEFLATED) as z:
        for f in sorted(out.iterdir()): z.write(f, f.name)
    print(base/f'btc-priority-{run}.zip')
    for row in summary: print(row['source'],row['status'],row.get('rows'),row.get('first'),row.get('last'),row.get('missing_fields'),row.get('reason',''))
    return int(not any(x['status']=='captured' for x in summary))

if __name__=='__main__':
    raise SystemExit(main())
