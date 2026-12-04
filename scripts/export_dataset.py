# -*- coding: utf-8 -*-
"""
从本地 PostgreSQL 导出 IPC 分类表为开源项目通用的数据集格式。

用法:
    python scripts/export_dataset.py --dsn "host=127.0.0.1 port=5432 user=postgres password=pg@123456 dbname=patent" \
                                     --out data

输出:
    data/ipc_2026.01.json      明文数据集
    data/ipc_2026.01.json.gz   压缩版（随程序内嵌用这个）
"""
import argparse
import gzip
import json
import os
import sys
from datetime import datetime, timezone

import psycopg2


def export(dsn, outdir, version_tag="2026.01", table="ipc_202601", parts=None):
    conn = psycopg2.connect(dsn)
    cur = conn.cursor()

    if parts is None:
        cur.execute(f"SELECT DISTINCT part FROM {table} ORDER BY part")
        parts = [r[0] for r in cur.fetchall()]

    records = []
    for p in parts:
        cur.execute(
            "SELECT ipc, point, ipc_name FROM %s WHERE part = %%s ORDER BY id" % table, (p,)
        )
        for ipc, point, name in cur.fetchall():
            records.append({
                "part": p,
                "ipc": (ipc or "").strip(),
                "point": (point or "").strip(),
                "name": (name or "").strip(),
            })
    conn.close()

    dataset = {
        "schema": 1,
        "version": version_tag,
        "source": "IPC 2026.01 (WIPO)",
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "count": len(records),
        "parts": parts,
        "records": records,
    }

    os.makedirs(outdir, exist_ok=True)
    base = os.path.join(outdir, f"ipc_{version_tag}")
    payload = json.dumps(dataset, ensure_ascii=False, separators=(",", ":"))

    with open(base + ".json", "w", encoding="utf-8") as f:
        f.write(payload)
    with gzip.open(base + ".json.gz", "wb", compresslevel=9) as f:
        f.write(payload.encode("utf-8"))

    print(f"records: {len(records)}")
    print(f"json     {os.path.getsize(base + '.json') / 1048576:.2f} MiB")
    print(f"json.gz  {os.path.getsize(base + '.json.gz') / 1048576:.2f} MiB")
    return dataset


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dsn", default="host=127.0.0.1 port=5432 user=postgres "
                                    "password=pg@123456 dbname=patent")
    ap.add_argument("--out", default="data")
    ap.add_argument("--version", default="2026.01")
    ap.add_argument("--table", default="ipc_202601")
    args = ap.parse_args()
    export(args.dsn, args.out, args.version, args.table)


if __name__ == "__main__":
    sys.exit(main())
