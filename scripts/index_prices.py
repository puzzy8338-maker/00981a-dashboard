"""Persistent TAIEX closing index (points). Backfill only missing announcement dates."""
from __future__ import annotations
import argparse
import os
import time
from datetime import datetime,timedelta,timezone
from common import DATA,now,read_json,write_json
from prices import Budget,iso,valid_close

CACHE=DATA/"index_prices.json"
STATUS=DATA/"index_status.json"
OFFICIAL_URL="https://www.twse.com.tw/rwd/zh/TAIEX/MI_5MINS_HIST"

def close_rows(js,month):
    if not isinstance(js,dict) or js.get("stat") not in ("OK",None):
        return
    cols=[str(f).strip() for f in (js.get("fields") or [])]
    dcol=next((i for i,v in enumerate(cols) if v in ("日期","Date")),None)
    ccol=next((i for i,v in enumerate(cols) if v in ("收盤指數","Closing Index")),None)
    if dcol is None or ccol is None:
        return
    for row in js.get("data") or []:
        if not isinstance(row,(list,tuple)) or len(row)<=max(dcol,ccol):
            continue
        d=iso(row[dcol]); close=valid_close(row[ccol])
        if d and d.startswith(month+"-") and close is not None:
            yield d,close

def missing_dates(dates,cache):
    return {d for d in dates if not isinstance(cache.get(d),list) or len(cache[d])<2 or valid_close(cache[d][0]) is None}

def official_month(budget,cache,month,dates):
    js=budget.get(OFFICIAL_URL,{"date":month.replace("-","")+"01","response":"json"})
    found=0
    for d,close in close_rows(js,month):
        if d in dates and d not in cache:
            cache[d]=[close,"TWSE TAIEX"]
            found+=1
    return found

def fallback_fm(budget,cache,dates):
    if not dates:return
    token=os.getenv("FINMIND_TOKEN","").strip()
    hdr={"Authorization":"Bearer "+token} if token else {}
    js=budget.get("https://api.finmindtrade.com/api/v4/data",
         {"dataset":"TaiwanStockPrice","data_id":"TAIEX","start_date":min(dates),"end_date":max(dates)},hdr)
    if not isinstance(js,dict):return
    for row in js.get("data") or []:
        # The response must be the actual cash index, not a futures contract.
        if row.get("stock_id") not in (None,"TAIEX"):continue
        d=iso(row.get("date"));v=valid_close(row.get("close"))
        if d in dates and v is not None and d not in cache:
            cache[d]=[v,"FinMind TAIEX"]

def fallback_yahoo(budget,cache,dates):
    if not dates:return
    a=datetime.fromisoformat(min(dates)).replace(tzinfo=timezone.utc)-timedelta(days=1)
    z=datetime.fromisoformat(max(dates)).replace(tzinfo=timezone.utc)+timedelta(days=2)
    js=budget.get("https://query1.finance.yahoo.com/v8/finance/chart/%5ETWII",
         {"period1":int(a.timestamp()),"period2":int(z.timestamp()),"interval":"1d"})
    if not isinstance(js,dict):return
    results=(js.get("chart") or {}).get("result") or []
    if not results:return
    r=results[0]
    if r.get("meta",{}).get("symbol") not in (None,"^TWII"):return
    quote=((r.get("indicators") or {}).get("quote") or [{}])[0]
    for ts,v in zip(r.get("timestamp") or [],quote.get("close") or []):
        d=datetime.fromtimestamp(ts,timezone(timedelta(hours=8))).date().isoformat(); v=valid_close(v)
        if d in dates and v is not None and d not in cache:
            cache[d]=[v,"Yahoo Finance ^TWII"]

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--max-requests",type=int,default=25)
    parser.add_argument("--seconds",type=int,default=180)
    args=parser.parse_args()
    model=read_json(DATA/"portfolio_index.json",{"days":[]})
    dates={d["date"] for d in model["days"]}
    if not dates:raise SystemExit("No portfolio dates")
    cache=read_json(CACHE,{})
    cache={d:v for d,v in cache.items() if isinstance(v,list) and len(v)>=2 and valid_close(v[0]) is not None}
    initial=missing_dates(dates,cache)
    if not initial:
        print(f"TAIEX coverage {len(dates)}/{len(dates)}; cached, no requests")
        if not STATUS.exists():
            write_json(STATUS,{"checked_at":now().isoformat(timespec="seconds"),"required":len(dates),"missing":0,"requests":0})
        return
    budget=Budget(args.max_requests,args.seconds)
    # The TWSE historical endpoint returns one calendar month per request.
    # Latest missing months first; pace official requests to avoid unnecessary load.
    months=sorted({d[:7] for d in initial},reverse=True)
    streak=0
    for m in months:
        if not budget.available() or budget.used>=budget.limit-2 or time.monotonic()>budget.end-28:break
        required=missing_dates(dates,cache)
        if not any(d.startswith(m+"-") for d in required):continue
        n=official_month(budget,cache,m,required)
        print(f"TWSE TAIEX {m}: +{n}",flush=True)
        streak=0 if n else streak+1
        if streak>=2:break
        if m!=months[-1]:time.sleep(2.5)
    # One bounded range request per fallback, never interpolate missing dates.
    if budget.available():fallback_fm(budget,cache,missing_dates(dates,cache))
    if budget.available():fallback_yahoo(budget,cache,missing_dates(dates,cache))
    miss=missing_dates(dates,cache)
    write_json(CACHE,cache,compact=True)
    write_json(STATUS,{"checked_at":now().isoformat(timespec="seconds"),"required":len(dates),
                       "missing":len(miss),"requests":budget.used,"missing_dates":sorted(miss)})
    print(f"TAIEX coverage {len(dates)-len(miss)}/{len(dates)}; requests {budget.used}",flush=True)
if __name__=="__main__":main()
