"""Incremental backup of all public Drive Excel files. Never deletes a valid backup."""
from __future__ import annotations
import argparse, os, re, time, urllib.request, urllib.parse, json
from pathlib import Path
from common import ARCHIVE, DATA, now, read_json, write_json
from portfolio import file_date, parse
FOLDER_ID="1mK6gf2kYPA2Mkh-JqG5J197nJQ8KONOd"
MANIFEST=DATA/"drive_manifest.json"
STATUS=DATA/"sync_status.json"

def http(url,params=None):
    if params:
        url+="?"+urllib.parse.urlencode(params)
    req=urllib.request.Request(url,headers={"User-Agent":"Mozilla/5.0","Accept":"*/*"})
    with urllib.request.urlopen(req,timeout=25) as resp:
        return resp.read()

def list_drive():
    key=os.getenv("GOOGLE_DRIVE_API_KEY","").strip()
    if key:
        # Optional API key enables authoritative pagination of the public folder.
        all_files=[]; token=None
        while True:
            p={"key":key,"q":f"'{FOLDER_ID}' in parents and trashed = false","fields":"nextPageToken,files(id,name,modifiedTime,size)",
               "pageSize":1000}
            if token:p["pageToken"]=token
            result=json.loads(http("https://www.googleapis.com/drive/v3/files",p))
            for item in result.get("files",[]):
                if file_date(item["name"]):
                    all_files.append({"id":item["id"],"name":item["name"],"modified":item.get("modifiedTime"),"size":int(item.get("size",0))})
            token=result.get("nextPageToken")
            if not token:return all_files,"drive_api"
    # This mirrors the original public embedded folder approach, with an additional
    # gdown listing pass when HTML has changed. Union with prior manifest avoids
    # losing historical entries when the public listing is truncated.
    from bs4 import BeautifulSoup
    files={}
    errors=[]
    for url in [f"https://drive.google.com/embeddedfolderview?id={FOLDER_ID}#list",
                f"https://drive.google.com/drive/folders/{FOLDER_ID}"]:
        try:
            html=http(url).decode("utf-8",errors="replace")
            soup=BeautifulSoup(html,"html.parser")
            for a in soup.select("a[href]"):
                name=a.get_text(strip=True) or a.get("title") or a.get("aria-label") or ""
                href=a["href"]
                m=re.search(r"(?:/file/d/|[?&]id=|/spreadsheets/d/)([\w-]+)",href)
                if m and file_date(name):
                    files[m[1]]={"id":m[1],"name":name}
            # Drive folder page commonly embeds [fileId,...,"filename",...] records.
            for m in re.finditer(r'"([A-Za-z0-9_-]{20,})"\s*,\s*(?:\[[^\n]{0,200}?\]|null)\s*,\s*"([^"\n]+\.xlsx)"',html):
                if file_date(m[2]):
                    files[m[1]]={"id":m[1],"name":m[2]}
        except Exception as e:
            errors.append(type(e).__name__)
    # gdown's public folder index can supply newly published entries without downloading.
    try:
        import gdown
        for item in gdown.download_folder(id=FOLDER_ID,skip_download=True,quiet=True) or []:
            fid=getattr(item,"id",None)
            name=Path(str(getattr(item,"path",""))).name
            if fid and file_date(name):
                files[fid]={"id":fid,"name":name}
    except Exception as e:
        errors.append(type(e).__name__)
    if not files:
        raise RuntimeError("No public Drive filenames found; configure GOOGLE_DRIVE_API_KEY or check sharing.")
    return list(files.values()),"public_folder"

def sync(refresh=False):
    manifest=read_json(MANIFEST,[])
    by_id={x["id"]:x for x in manifest}
    issues=[]; discovered=0; method="manifest_only"; listed=False
    try:
        live,method=list_drive()
        if not live:raise RuntimeError("empty list")
        listed=True
        for f in live:
            if f["id"] not in by_id:discovered+=1
            by_id[f["id"]]={**by_id.get(f["id"],{}),**f}
    except Exception as e:
        issues.append(f"Drive list failed: {type(e).__name__}")
    # Preserve a stable name for every original file. A new Drive file with an
    # identical filename receives an unused (n) suffix, not an overwrite.
    claimed={}
    for f in manifest:
        if file_date(f.get("archive_name",f["name"])):
            claimed[f.get("archive_name",f["name"])]=f["id"]
    for f in by_id.values():
        name=f.get("archive_name",f["name"])
        if not file_date(name):continue
        if name in claimed and claimed[name]!=f["id"]:
            stem=re.match(r"ETF_Investment_Portfolio_\d{8}",name,re.I)[0]
            n=1
            while f"{stem} ({n}).xlsx" in claimed:n+=1
            name=f"{stem} ({n}).xlsx"
        f["archive_name"]=name
        claimed[name]=f["id"]
    write_json(MANIFEST,sorted(by_id.values(),key=lambda f:(f["name"],f["id"])))
    ARCHIVE.mkdir(parents=True,exist_ok=True)
    downloaded=0; failed=[]
    for f in sorted(by_id.values(),key=lambda x:x["name"],reverse=True):
        name=f.get("archive_name",f["name"])
        if not file_date(name):continue
        path=ARCHIVE/name
        valid=False
        if path.exists():
            try:
                parse(path);valid=True
            except Exception:pass
        # Daily work only fills missing/broken files; manual refresh can
        # re-download the last 7 calendar days to pick up revisions.
        recent=(now().date()-__import__("datetime").date.fromisoformat(file_date(name))).days<=7
        if valid and not (refresh and recent):continue
        import tempfile
        # Keep a matching filename for the workbook/date validator.
        with tempfile.TemporaryDirectory(dir=ARCHIVE) as td:
            tmp=Path(td)/name
            for attempt in range(2):
                try:
                    import gdown
                    result=gdown.download(id=f["id"],output=str(tmp),quiet=True,use_cookies=False)
                    if not result:raise RuntimeError("empty download")
                    parse(tmp)
                    os.replace(tmp,path)
                    downloaded+=1
                    print("Backed up",name,flush=True)
                    break
                except Exception:
                    tmp.unlink(missing_ok=True)
                    time.sleep(1+attempt)
            else:
                failed.append(name)
    if failed:issues.append(f"{len(failed)} downloads failed; existing originals preserved")
    status={"checked_at":now().isoformat(timespec="seconds"),"listing_ok":listed,"listing_method":method,
           "manifest_count":len(by_id),"new_files":discovered,"downloaded":downloaded,"failed":failed,
           "issues":issues}
    write_json(STATUS,status)
    print(status)
    return not issues
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--refresh-recent",action="store_true")
    args=p.parse_args()
    raise SystemExit(0 if sync(args.refresh_recent) else 1)
