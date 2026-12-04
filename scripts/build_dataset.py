# -*- coding: utf-8 -*-
"""
把 PDF 解析产物（p<edition>_<part>.json，每部一个）打包成程序内嵌的数据集。

与 export_dataset.py 的区别：本脚本不连 PostgreSQL，直接从解析产物生成，适合没有数据库的环境。

用法:
    python scripts/build_dataset.py --src ./parsed --version 2025.01 --out data --csv ./csv
"""
import argparse
import csv
import gzip
import json
import os
import sys
from datetime import datetime, timezone

PARTS = "ABCDEFGH"


def build(src_dir, version, out_dir, csv_dir=None):
    tag = version.replace(".", "")  # 2025.01 -> 202501
    records = []
    counts = {}
    for part in PARTS:
        path = os.path.join(src_dir, f"p{tag[:4]}_{part}.json")
        if not os.path.exists(path):
            print(f"  skip {part}: {os.path.basename(path)} not found")
            continue
        recs = json.load(open(path, encoding="utf-8"))
        for r in recs:
            records.append({
                "part": part,
                "ipc": (r.get("ipc") or "").strip(),
                "point": (r.get("point") or "").strip(),
                "name": (r.get("name") or "").strip(),
            })
        counts[part] = len(recs)
        print(f"  {part}: {len(recs)} records")

        if csv_dir:
            os.makedirs(csv_dir, exist_ok=True)
            csv_path = os.path.join(csv_dir, f"{tag}_part{part}.csv")
            with open(csv_path, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f)
                w.writerow(["ipc", "point", "ipc_name"])
                for r in recs:
                    w.writerow([r.get("ipc") or "", r.get("point") or "", r.get("name") or ""])

    dataset = {
        "schema": 1,
        "version": version,
        "source": f"IPC {version} (WIPO)",
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "count": len(records),
        "parts": sorted(counts),
        "records": records,
    }

    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, f"ipc_{version}")
    payload = json.dumps(dataset, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    with open(base + ".json", "wb") as f:
        f.write(payload)
    with gzip.open(base + ".json.gz", "wb", compresslevel=9) as f:
        f.write(payload)

    print(f"  dataset: {len(records)} records")
    print(f"  json    {os.path.getsize(base + '.json') / 1048576:.2f} MiB")
    print(f"  json.gz {os.path.getsize(base + '.json.gz') / 1048576:.2f} MiB")
    return dataset


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default="parsed", help="p<year>_<part>.json 所在目录")
    ap.add_argument("--version", default="2025.01")
    ap.add_argument("--out", default="data")
    ap.add_argument("--csv", default=None, help="同时导出分部 CSV 的目录")
    args = ap.parse_args()
    build(args.src, args.version, args.out, args.csv)
    return 0


if __name__ == "__main__":
    sys.exit(main())
