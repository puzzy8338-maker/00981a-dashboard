"""Import the user's existing Colab CSV cache, without overwriting live quotes."""
import csv, re
from collections import Counter
from common import ROOT, DATA, read_json, write_json
from portfolio import code
from prices import valid_close,iso

def main():
    path=DATA/"prices.json"; prices=read_json(path,{})
    imported=0; conflicts=0; bad=0; files=0
    folder=ROOT/"archive"/"price_cache"
    # Prefer price_CODE_START_END files (they carry source attribution), and
    # use derived stocks_DATE tables only to fill gaps.
    for f in sorted(folder.glob("*.csv"),key=lambda x:(x.name.startswith("stocks_"),-x.stat().st_size,x.name)):
        match=re.fullmatch(r"stocks_(\d{8})\.csv",f.name)
        is_history=re.fullmatch(r"price_([A-Za-z0-9_.-]+)_(\d{8})_(\d{8})\.csv",f.name)
        if not match and not is_history:continue
        files+=1
        with f.open(encoding="utf-8-sig",newline="") as src:
            for r in csv.DictReader(src):
                c=code(r.get("Code") or (is_history[1] if is_history else ""))
                d=iso(match[1] if match else r.get("日期"))
                v=valid_close(r.get("當日收盤價") or r.get("close_price"))
                if not c or not d or v is None:bad+=1;continue
                old=prices.get(c,{}).get(d)
                if old is not None:
                    if abs(old[0]-v)>0.0001:conflicts+=1
                    continue
                orig=r.get("Symbol") or "原 Colab 快取"
                prices.setdefault(c,{})[d]=[v,"Colab / "+orig if orig!="原 Colab 快取" else orig]
                imported+=1
    write_json(path,prices,compact=True)
    print(f"Imported {imported} closing prices from {files} cache files; conflicts kept existing={conflicts}; invalid={bad}")
    write_json(DATA/"cache_import.json",{"files":files,"imported":imported,"conflicting_rows_kept_existing":conflicts,"invalid_rows":bad})
if __name__=="__main__":main()
