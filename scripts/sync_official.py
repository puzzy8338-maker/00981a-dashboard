"""Download the daily 00981A portfolio directly from the official fund page."""
from __future__ import annotations
import argparse
import os
import re
import shutil
import tempfile
from datetime import date
from pathlib import Path

from common import ARCHIVE, DATA, now, write_json
from portfolio import file_date, parse

URL = "https://www.ezmoney.com.tw/ETF/Fund/Info?fundCode=49YTW"
STATUS = DATA / "official_status.json"
DATE_RE = re.compile(r"資料日期\s*[:：]?\s*(\d{2,4})[/.-](\d{1,2})[/.-](\d{1,2})")

def announcement_date(label: str) -> str:
    m = DATE_RE.search(label)
    if not m:
        raise ValueError("Official announcement date not found")
    y, mth, d = map(int, m.groups())
    return date(y + 1911 if y < 1911 else y, mth, d).isoformat()

def verified(path: Path):
    result = parse(path)
    if not result["date_confirmed"]:
        raise ValueError("Workbook lacks an independently confirmed data date")
    for k in ("nav", "units", "net_assets", "stock_weight"):
        if result["summary"].get(k) is None:
            raise ValueError(f"Workbook missing required summary: {k}")
    return result

def archive_export(path: Path, target: Path) -> str:
    """Only replace a valid original if the official parsed content changed."""
    incoming = verified(path)
    if target.exists():
        try:
            old = verified(target)
        except Exception:
            old = None
        if old == incoming:
            return "unchanged"
        if old is not None:
            i = 1
            while (target.parent / f"{target.stem} ({i}).xlsx").exists():
                i += 1
            shutil.copy2(target, target.parent / f"{target.stem} ({i}).xlsx")
            os.replace(path, target)
            return "revised"
    os.replace(path, target)
    return "downloaded"

def sync(refresh=False):
    from playwright.sync_api import sync_playwright
    status = {"checked_at": now().isoformat(timespec="seconds"), "source_url": URL,
              "official_date": None, "result": "error", "downloaded": 0, "issues": []}
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    try:
        with sync_playwright() as pw:
            chrome = shutil.which("google-chrome") or shutil.which("google-chrome-stable")
            opts = {"headless": True}
            if chrome:
                opts["executable_path"] = chrome
            browser = pw.chromium.launch(**opts)
            try:
                page = browser.new_page(accept_downloads=True, locale="zh-TW", timezone_id="Asia/Taipei")
                page.goto(URL, wait_until="domcontentloaded", timeout=45000)
                page.get_by_role("link", name="基金投資組合", exact=True).click(timeout=30000)
                heading = page.get_by_role("heading", name=DATE_RE).first
                heading.wait_for(state="visible", timeout=45000)
                # Confirm the displayed fund rather than trusting the URL alone.
                if not re.search(r"股票代號\s*[:：]\s*00981A\b", page.locator("#fundApp").inner_text(timeout=10000)):
                    raise ValueError("Official page is not fund 00981A")
                d = announcement_date(heading.inner_text())
                if d > now().date().isoformat():
                    raise ValueError("Official date is in the future")
                status["official_date"] = d
                name = f"ETF_Investment_Portfolio_{d.replace('-', '')}.xlsx"
                target = ARCHIVE / name
                status["file"] = name
                if target.exists() and not refresh:
                    try:
                        verified(target)
                        status["result"] = "already_archived"
                        return True
                    except Exception:
                        pass
                with tempfile.TemporaryDirectory(dir=ARCHIVE) as tmp:
                    export = Path(tmp) / name
                    with page.expect_download(timeout=45000) as pending:
                        page.get_by_role("button", name="匯出XLSX檔", exact=True).click(timeout=20000)
                    pending.value.save_as(export)
                    status["result"] = archive_export(export, target)
                    status["downloaded"] = int(status["result"] in ("downloaded", "revised"))
                    print(f"Official XLSX {d}: {status['result']}", flush=True)
                return True
            finally:
                browser.close()
    except Exception as exc:
        status["issues"].append(f"Official download failed: {type(exc).__name__}: {str(exc)[:500]}")
        return False
    finally:
        status["latest_archive_date"] = max((file_date(p.name) or "" for p in ARCHIVE.glob("*.xlsx")), default=None)
        status["checked_at"] = now().isoformat(timespec="seconds")
        write_json(STATUS, status)
        print(status, flush=True)
        if status["official_date"] and status["official_date"] < now().date().isoformat() and now().weekday() < 5:
            print("::warning::Official portfolio date is earlier than today's Taiwan date; no synthetic date added.", flush=True)

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--refresh", action="store_true", help="Re-export even if the official date is already archived")
    raise SystemExit(0 if sync(p.parse_args().refresh) else 1)
