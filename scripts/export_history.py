# -*- coding: utf-8 -*-
"""把历史版本 IPC CSV（D:\\工作\\数据\\IPC\\<版本>\\csv\\<版本>-全部.csv）
导出为程序内嵌的数据集格式（与 ipc_2025.01.json.gz 同 schema），并复制到
src/IPCFind/Resources/data/ 参与单文件打包。

用法: python scripts/export_history.py [版本 ...]
"""
import csv
import gzip
import json
import os
import shutil
import sys
from datetime import datetime, timezone

ROOT = r"D:\工作\数据\IPC"
REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(REPO, "data")
RES = os.path.join(REPO, "src", "IPCFind", "Resources", "data")

VERSIONS = ["2008.01", "2008.04", "2009.01", "2010.01", "2011.01", "2012.01",
            "2018.01", "2019.01", "2020.01", "2021.01", "2022.01", "2023.01", "2024.01"]
PARTS = "ABCDEFGH"


def point_str(p):
    """CSV 里 point 是 0~7 的层级数，数据集里用 '' / '.' / '..' 表示层级。"""
    p = (p or "").strip()
    if p in ("", "0"):
        return ""
    n = int(p)
    return "." * n


def export(version):
    fp = os.path.join(ROOT, version, "csv", f"{version}-全部.csv")
    with open(fp, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))[1:]

    recs = []
    for r in rows:
        if len(r) < 4:
            continue
        part, ipc, point, name = r[0].strip(), r[1].strip(), r[2], r[3].strip()
        if part not in PARTS:
            raise ValueError(f"{version}: 非法部 {part!r}")
        recs.append((PARTS.index(part), {"part": part, "ipc": ipc,
                                         "point": point_str(point), "name": name}))
    recs.sort(key=lambda t: t[0])          # 稳定排序，按 A~H 排列
    records = [x for _, x in recs]
    parts = [p for p in PARTS if any(r["part"] == p for r in records)]

    ds = {
        "schema": 1,
        "version": version,
        "source": f"IPC {version} (WIPO)",
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "count": len(records),
        "parts": parts,
        "records": records,
    }
    payload = json.dumps(ds, ensure_ascii=False, separators=(",", ":")).encode("utf-8")

    os.makedirs(DATA, exist_ok=True)
    base = os.path.join(DATA, f"ipc_{version}")
    with open(base + ".json", "wb") as f:
        f.write(payload)
    with open(base + ".json.gz", "wb") as raw:
        with gzip.GzipFile(fileobj=raw, mode="wb", compresslevel=9, mtime=0) as gz:
            gz.write(payload)
    os.makedirs(RES, exist_ok=True)
    shutil.copyfile(base + ".json.gz", os.path.join(RES, f"ipc_{version}.json.gz"))

    print(f"{version}: {len(records)} 条  json {len(payload)/1048576:.1f} MiB  "
          f"gz {os.path.getsize(base + '.json.gz')/1048576:.2f} MiB  parts {''.join(parts)}")
    return len(records), os.path.getsize(base + ".json.gz")


if __name__ == "__main__":
    vs = sys.argv[1:] or VERSIONS
    tot = 0
    for v in vs:
        n, sz = export(v)
        tot += sz
    print(f"共 {len(vs)} 版，gz 合计 {tot/1048576:.2f} MiB")
