"""Generate the static dashboard from verified raw workbooks and cached closes."""
from __future__ import annotations
import argparse
from collections import defaultdict
from common import ARCHIVE, DATA, SITE, now, read_json, write_json
from portfolio import parse
from prices import required_pairs,missing
from index_prices import missing_dates
def build(index_only=False):
    grouped=defaultdict(list); rejected=[]
    for f in sorted(ARCHIVE.glob("*.xlsx")):
        try:
            p=parse(f)
            grouped[p["date"]].append(p)
        except Exception as e:
            rejected.append({"file":f.name,"reason":str(e)})
    days=[]; duplicates=[]
    for d,items in sorted(grouped.items()):
        # Original canonical name wins. Duplicate downloads remain in archive.
        items.sort(key=lambda x:(" (" in x["file"],x["file"]))
        days.append(items[0])
        if len(items)>1:
            duplicates.append({"date":d,"selected":items[0]["file"],"others":[i["file"] for i in items[1:]]})
    if not days:
        raise SystemExit("No valid workbooks; refusing to replace last good dashboard")
    index={"days":days,"rejected":rejected,"duplicates":duplicates}
    write_json(DATA/"portfolio_index.json",index,compact=True)
    if index_only:return
    prices=read_json(DATA/"prices.json",{})
    req=required_pairs(days); missing_map=missing(req,prices)
    total=sum(map(len,req.values()))
    miss=sum(map(len,missing_map.values()))
    price_status=read_json(DATA/"price_status.json",{})
    index_prices=read_json(DATA/"index_prices.json",{})
    index_status=read_json(DATA/"index_status.json",{})
    announcement_dates={d["date"] for d in days}
    index_missing=missing_dates(announcement_dates,index_prices)
    status=read_json(DATA/"sync_status.json",{})
    expected={f.get("archive_name",f["name"]) for f in read_json(DATA/"drive_manifest.json",[])}
    archived={f.name for f in ARCHIVE.glob("*.xlsx")}
    official=read_json(DATA/"official_status.json",{})
    expected.update(f for f in archived if f not in expected)  # includes official originals
    # Status is transparent about unverified exchange days: only archived and manifest dates are asserted.
    metadata={"generated_at":now().isoformat(timespec="seconds"),"archive_count":len(archived),
              "expected_count":len(expected),"missing_files":sorted(expected-archived),
              "latest_date":days[-1]["date"],"earliest_date":days[0]["date"],"trading_dates":len(days),
              "rejected":rejected,"duplicates":duplicates,"sync":status,"official":official,
              "price_coverage":{"required":total,"missing":miss,"checked_at":price_status.get("checked_at"),
                                "latest_quote_date":max((d for cp in prices.values() for d in cp),default=None)},
              "index_coverage":{"required":len(announcement_dates),"missing":len(index_missing),
                                "checked_at":index_status.get("checked_at"),
                                "latest_quote_date":max(set(index_prices)&announcement_dates,default=None)},
              "stock_weight_coverage":{"required":len(days),"missing":sum(d["summary"]["stock_weight"] is None for d in days)},
              "cache_import":read_json(DATA/"cache_import.json",{})}
    write_json(SITE/"dashboard.json",{"schema":1,"meta":metadata,"days":days,"prices":prices,"index_prices":index_prices},compact=True)
    print(f"Built {len(days)} dates from {len(archived)} originals, {len(rejected)} rejected, {total-miss}/{total} close quotes; TAIEX {len(announcement_dates)-len(index_missing)}/{len(announcement_dates)}; stock weight {len(days)-metadata['stock_weight_coverage']['missing']}/{len(days)}.")
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--index-only",action="store_true")
    build(p.parse_args().index_only)
