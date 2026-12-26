"""Persistent unadjusted daily close cache, with bounded incremental repair."""
from __future__ import annotations
import argparse, collections, json, os, time, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone
from common import DATA, now, read_json, write_json
from portfolio import code,number
P=DATA/"prices.json"
S=DATA/"price_status.json"

class Budget:
    def __init__(self, count, seconds):
        self.limit=count; self.used=0; self.end=time.monotonic()+seconds
    def available(self):
        return self.used<self.limit and time.monotonic()<self.end
    def get(self,url,params=None,headers=None):
        if not self.available():return None
        self.used+=1
        if params:url+="?"+urllib.parse.urlencode(params)
        hdr={"User-Agent":"Mozilla/5.0","Accept":"application/json,text/plain,*/*",**(headers or {})}
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers=hdr),timeout=12) as r:
                return json.load(r)
        except Exception:
            return None
        finally:
            time.sleep(.18)

def valid_close(v):
    v=number(v)
    return v if v is not None and v>0 else None

def iso(d):
    if d is None:return None
    s=str(d).strip().replace("-","/").replace(".","/")
    try:
        if "/" not in s:return datetime.strptime(s,"%Y%m%d").date().isoformat()
        y,m,da=map(int,s.split("/"))
        return datetime(y+1911 if y<1911 else y,m,da).date().isoformat()
    except Exception:return None

def required_pairs(days):
    req=collections.defaultdict(set)
    prior=set()
    for d in days:
        current={h["code"] for h in d["holdings"]}
        for c in current|prior|{"00981A"}:
            req[c].add(d["date"])
        prior=current
    return req

def missing(req,prices):
    return {c:dates-set(prices.get(c,{})) for c,dates in req.items() if dates-set(prices.get(c,{}))}

def save(prices,c,d,v,source):
    p=valid_close(v)
    if p is not None and d:
        prices.setdefault(c,{})[d]=[p,source]

def finmind(b,prices,c,start,end):
    headers={}
    token=os.getenv("FINMIND_TOKEN","").strip()
    if token:headers["Authorization"]="Bearer "+token
    js=b.get("https://api.finmindtrade.com/api/v4/data",
             {"dataset":"TaiwanStockPrice","data_id":c,"start_date":start,"end_date":end},headers)
    if not isinstance(js,dict):return
    for r in js.get("data",[]):
        d=iso(r.get("date"))
        if d and start<=d<=end:save(prices,c,d,r.get("close"),"FinMind")

def market_rows(js):
    if not isinstance(js,dict):return
    tables=js.get("tables")
    if not isinstance(tables,list):tables=[js]
    for t in tables:
        if not isinstance(t,dict):continue
        fs=t.get("fields") or t.get("headers") or []
        rows=t.get("data") or t.get("aaData") or []
        if not fs or not isinstance(rows,list):continue
        fs=[str(f).replace(" ","") for f in fs]
        ci=next((i for i,f in enumerate(fs) if f in ("證券代號","股票代號","代號","代碼")),None)
        pi=next((i for i,f in enumerate(fs) if f in ("收盤價","收盤")),None)
        if ci is None or pi is None:continue
        for row in rows:
            if isinstance(row,(list,tuple)) and len(row)>max(ci,pi):yield code(row[ci]),row[pi]

def daily_market(b,prices,d,allowed):
    sources=[
        ("TWSE","https://www.twse.com.tw/rwd/zh/afterTrading/MI_INDEX",
          {"date":d.replace("-",""),"type":"ALLBUT0999","response":"json"}),
        ("TPEX","https://www.tpex.org.tw/www/zh-tw/afterTrading/dailyQuotes",
          {"date":d.replace("-","/"),"id":"","response":"json"})]
    for source,url,params in sources:
        js=b.get(url,params)
        if not isinstance(js,dict):continue
        # Do not use a different day's quotes if the source returned a date.
        stamp=js.get("date")
        if stamp and iso(stamp)!=d:continue
        for c,v in market_rows(js):
            if c in allowed:save(prices,c,d,v,source)

def yahoo(b,prices,c,start,end):
    a=datetime.fromisoformat(start).replace(tzinfo=timezone.utc)-timedelta(days=1)
    z=datetime.fromisoformat(end).replace(tzinfo=timezone.utc)+timedelta(days=2)
    for suff in (".TW",".TWO"):
        js=b.get("https://query1.finance.yahoo.com/v8/finance/chart/"+c+suff,
                 {"period1":int(a.timestamp()),"period2":int(z.timestamp()),"interval":"1d"})
        if not isinstance(js,dict):continue
        result=(js.get("chart") or {}).get("result") or []
        if not result:continue
        r=result[0]
        quotes=(r.get("indicators") or {}).get("quote") or [{}]
        n=0
        for ts,v in zip(r.get("timestamp",[]),quotes[0].get("close",[])):
            d=datetime.fromtimestamp(ts,timezone(timedelta(hours=8))).date().isoformat()
            if start<=d<=end and valid_close(v) is not None:
                save(prices,c,d,v,"Yahoo Finance"); n+=1
        if n:return

def main(max_requests,seconds):
    model=read_json(DATA/"portfolio_index.json",{"days":[]})
    days=model["days"]
    if not days:raise SystemExit("No portfolios")
    req=required_pairs(days); prices=read_json(P,{})
    budget=Budget(max_requests,seconds)
    # Recent dates first: only two market-wide requests per day, covering all codes.
    miss=missing(req,prices)
    recent=[d["date"] for d in days[-5:] if any(d["date"] in dates for dates in miss.values())]
    for d in reversed(recent):
        if not budget.available():break
        daily_market(budget,prices,d,set(req))
    miss=missing(req,prices)
    # A code with missing dates across a large interval is fetched once, not day-by-day.
    # Rotate unfinished codes across workflow runs to avoid starving later symbols.
    previous=read_json(S,{})
    order=sorted(miss,key=lambda c:(previous.get("last_attempt",{}).get(c,""),-len(miss[c]),c))
    attempted=dict(previous.get("last_attempt",{}))
    fin_budget=min(max_requests//2, len(order))
    for c in order[:fin_budget]:
        if not budget.available():break
        ds=miss[c]
        finmind(budget,prices,c,min(ds),max(ds))
        attempted[c]=now().isoformat()
    # Repair missing official dates by market-wide batch requests.
    miss=missing(req,prices)
    by_date=collections.Counter(d for ds in miss.values() for d in ds)
    for d,_ in by_date.most_common(min(15,max_requests//8)):
        if not budget.available():break
        if d not in recent:daily_market(budget,prices,d,set(req))
    # Last fallback: Yahoo unadjusted close. Still respects global request/time budget.
    miss=missing(req,prices)
    for c in sorted(miss,key=lambda c:(previous.get("last_attempt",{}).get(c,""),-len(miss[c]),c)):
        if not budget.available():break
        ds=miss[c]
        yahoo(budget,prices,c,min(ds),max(ds))
        attempted[c]=now().isoformat()
    # Keep the cache monotonic and only publish finite, positive values.
    write_json(P,prices,compact=True)
    miss=missing(req,prices)
    total=sum(map(len,req.values()))
    missing_count=sum(map(len,miss.values()))
    status={"checked_at":now().isoformat(timespec="seconds"),"required":total,"missing":missing_count,
            "requests":budget.used,"last_attempt":attempted}
    write_json(S,status)
    print(f"Price coverage {total-missing_count}/{total}; requests {budget.used}",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--max-requests",type=int,default=180)
    p.add_argument("--seconds",type=int,default=420)
    a=p.parse_args();main(a.max_requests,a.seconds)
