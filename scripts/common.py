import json
import os
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
ARCHIVE=ROOT/"archive"/"portfolio"
DATA=ROOT/"data"
SITE=ROOT/"site"/"data"
TAIPEI=ZoneInfo("Asia/Taipei")
def now():
    return datetime.now(TAIPEI)
def read_json(path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))
def write_json(path, value, compact=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+".tmp")
    tmp.write_text(json.dumps(value,ensure_ascii=False,allow_nan=False,**({"separators":(",",":")} if compact else {"indent":2}))+"\n",encoding="utf-8")
    os.replace(tmp,path)
