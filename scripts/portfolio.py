"""Parse the original ETF_Investment_Portfolio workbooks, without Colab."""
from __future__ import annotations
import re
import math
import warnings
from datetime import date, datetime
from pathlib import Path
from openpyxl import load_workbook

FILE_RE = re.compile(r"ETF_Investment_Portfolio_(\d{8})(?: \(\d+\))?\.xlsx", re.I)

def file_date(name):
    m = FILE_RE.fullmatch(name)
    if not m:
        return None
    try:
        return datetime.strptime(m[1], "%Y%m%d").date().isoformat()
    except ValueError:
        return None

def text(x):
    if x is None:
        return ""
    return re.sub(r"\s+", "", str(x)).replace("（", "(").replace("）", ")").replace("％", "%")

def number(x):
    if x is None or isinstance(x, bool):
        return None
    s = str(x).strip().replace(",", "").replace("−", "-").replace("％", "%")
    s = re.sub(r"^(?:NTD|TWD|NT\$|新台幣|新臺幣)\s*", "", s, flags=re.I)
    s = re.sub(r"\s*(?:%|元|股|口|份|單位)$", "", s).strip()
    if not re.fullmatch(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)", s):
        return None
    v = float(s)
    if not math.isfinite(v):
        return None
    return int(v) if v.is_integer() else v

def pct(cell):
    if cell is None:
        return None
    n = number(cell.value)
    if n is not None and isinstance(cell.value, (int,float)) and "%" in cell.number_format:
        return n * 100
    return n

def code(x):
    s = text(x).upper()
    if re.fullmatch(r"\d+\.0", s):
        s = s[:-2]
    if s.isdigit():
        s = s.zfill(4)
    return s

def month(x):
    if isinstance(x, (date, datetime)):
        return x.strftime("%Y/%m")
    return "" if x is None else str(x).strip()

def parse(path: Path):
    expected = file_date(path.name)
    if expected is None:
        raise ValueError("Unexpected file name")
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message="Workbook contains no default style.*")
        book = load_workbook(path, read_only=True, data_only=True)
    try:
        ws = book["基金投資組合"] if "基金投資組合" in book.sheetnames else book.active
        rows = list(ws.iter_rows())
    finally:
        book.close()
    if not rows:
        raise ValueError("empty sheet")
    summary = dict(nav=None, units=None, net_assets=None, cash_amount=None, reported_cash_weight=None,
                   futures_amount=None, futures_weight=None, stock_amount=None, stock_weight=None,
                   cash_weight=None, cash_method=None,
                   futures_lots=None, tx_lots=None)
    holding_header = None
    futures_header = None
    date_confirmed = False
    summary_cols = None
    for i,row in enumerate(rows):
        vs = [text(c.value) for c in row]
        for s in vs:
            if "資料日期" in s:
                m=re.search(r"(\d{2,4})[/.-](\d{1,2})[/.-](\d{1,2})",s)
                if m:
                    y,mo,d=map(int,m.groups())
                    actual=date(y+1911 if y<1911 else y,mo,d).isoformat()
                    if actual!=expected:
                        raise ValueError(f"sheet date {actual} differs from filename {expected}")
                    date_confirmed=True
        def locate(keys):
            return next((j for j,v in enumerate(vs) if v in keys),None)
        stock_cols=[locate(k) for k in ({"股票代號"},{"股票名稱"},{"股數"},{"持股權重","權重","持有權重"})]
        if all(j is not None for j in stock_cols):
            holding_header=(i,stock_cols)
        fut_cols=[locate(k) for k in ({"期貨代號"},{"期貨名稱"},{"持股權重","權重","持有權重"},{"口數"},{"契約年月"})]
        if all(fut_cols[j] is not None for j in (0,1,3)):
            futures_header=(i,fut_cols)
        # The aggregate stock allocation is the original XLSX summary's
        # 股票 row under 項目 / 金額 / 權重, not the sum of individual weights.
        item_col=locate({"項目"})
        amount_col=locate({"金額"})
        weight_col=locate({"權重","比重"})
        if item_col is not None and amount_col is not None:
            summary_cols=(item_col,amount_col,weight_col)
        if summary_cols is not None and holding_header is None:
            item_col,amount_col,weight_col=summary_cols
            if max(item_col,amount_col)<len(row) and vs[item_col]=="股票" and number(row[amount_col].value) is not None:
                summary["stock_amount"]=number(row[amount_col].value)
                if weight_col is not None and weight_col<len(row):
                    summary["stock_weight"]=pct(row[weight_col])
        # Summary labels appear in the first column (or in a merged row); only
        # read amounts directly to the right, never another unrelated row.
        for j,s in enumerate(vs):
            labels={"淨資產":"net_assets","基金淨資產":"net_assets","基金淨資產價值":"net_assets",
                    "淨資產價值":"net_assets","流通在外單位數":"units","受益權單位數":"units",
                    "每單位淨值":"nav","單位淨值":"nav","NAV":"nav","現金":"cash_amount",
                    "期貨(名目本金)":"futures_amount"}
            key=labels.get(s)
            if key is None:
                continue
            vals=[(p,number(c.value)) for p,c in enumerate(row[j+1:],j+1)]
            found=next(((p,n) for p,n in vals if n is not None),None)
            if found is not None:
                p,n=found
                summary[key]=n
                target={"cash_amount":"reported_cash_weight","futures_amount":"futures_weight"}.get(key)
                if target and p+1<len(row):
                    v=pct(row[p+1])
                    if v is not None:
                        summary[target]=v
    if holding_header is None:
        raise ValueError("stock table header not found")
    def at(row, j):
        return row[j].value if j is not None and j<len(row) else None
    holdings={}
    h,cols=holding_header
    for row in rows[h+1:]:
        c=code(at(row,cols[0]))
        if not re.fullmatch(r"[0-9]{4,6}[A-Z]?",c):
            continue
        n=number(at(row,cols[2]))
        if n is None or n<0 or n!=int(n):
            raise ValueError(f"invalid share count: {c}")
        name=str(at(row,cols[1]) or "").strip()
        w=pct(row[cols[3]])
        if c in holdings:
            old=holdings[c]
            old["shares"]+=int(n)
            old["weight"]=None if old["weight"] is None or w is None else old["weight"]+w
        else:
            holdings[c]={"code":c,"name":name,"shares":int(n),"weight":w}
    if not holdings:
        raise ValueError("no valid holdings")
    futures=[]
    if futures_header is not None:
        h,cols=futures_header
        for row in rows[h+1:]:
            c=code(at(row,cols[0]))
            name=str(at(row,cols[1]) or "").strip()
            if not c:
                if futures: break
                continue
            if "股票" in c or "債券" in c:
                break
            if "合計" in c or "合計" in name:
                continue
            if not re.fullmatch("[A-Z][A-Z0-9_-]*",c):
                continue
            n=number(at(row,cols[3]))
            if n is None:
                raise ValueError(f"invalid futures lots: {c}")
            futures.append({"code":c,"name":name,"weight":pct(row[cols[2]]) if cols[2] is not None else None,
                            "lots":n,"month":month(at(row,cols[4]))})
    if futures_header is not None or summary["futures_amount"]==0:
        summary["futures_lots"]=sum(f["lots"] for f in futures)
        summary["tx_lots"]=sum(f["lots"] for f in futures if f["code"]=="TX" or
                               "台指期貨" in f["name"] or "臺指期貨" in f["name"])
    a=summary["net_assets"]
    if not a and summary["units"] and summary["nav"]:
        a=summary["units"]*summary["nav"]
        summary["net_assets"]=a
        denom="units_x_nav"
    else:
        denom="net_assets"
    if a and summary["cash_amount"] is not None and summary["futures_amount"] is not None:
        summary["cash_weight"]=round((summary["cash_amount"]-summary["futures_amount"])/a*100,8)
        summary["cash_method"]=denom
    elif summary["reported_cash_weight"] is not None:
        summary["cash_weight"]=summary["reported_cash_weight"]
        summary["cash_method"]="reported"
    # A null summary is retained, not confused with zero.
    return {"date":expected,"file":path.name,"date_confirmed":date_confirmed,"summary":summary,
            "holdings":sorted(holdings.values(),key=lambda x:-(x["weight"] if x["weight"] is not None else -1)),
            "futures":futures,"futures_known":summary["futures_lots"] is not None}
