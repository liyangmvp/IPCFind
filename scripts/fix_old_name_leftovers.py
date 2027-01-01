# -*- coding: utf-8 -*-
"""收尾：清理旧版残句名称的漏网项与替换标题里带入的目录点线。"""
import csv, os, re, shutil

ROOT = r"D:\工作\数据\IPC"
OLD = ["2008.01", "2008.04", "2009.01", "2010.01", "2011.01", "2012.01", "2018.01", "2019.01"]
BACKUP = os.path.join(ROOT, "_backup_before_name_fix2")


def load(v):
    p = os.path.join(ROOT, v, "csv", f"{v}-全部.csv")
    with open(p, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    return rows[0], rows[1:]


def clean_tail(s):
    s = re.sub(r"[\s·•]{3,}$", "", s).strip()
    return s


for v in OLD:
    header, data = load(v)
    src = os.path.join(ROOT, v, "csv")
    bak = os.path.join(BACKUP, v, "csv")
    os.makedirs(bak, exist_ok=True)
    for fn in os.listdir(src):
        if fn.lower().endswith(".csv"):
            shutil.copy2(os.path.join(src, fn), os.path.join(bak, fn))

    out, log = [], []
    i = 0
    while i < len(data):
        r = data[i]
        part, ipc, point, name = r[0], r[1], r[2], r[3].strip()
        # B10/xx 实为 H04B10/25 被截掉前缀
        if ipc == "B10" and name.startswith("/25"):
            newname = re.sub(r"^/25[·•]?", "", name).strip()
            if any(x[1] == "H04B10/25" for x in out):
                log.append("DEL B10 (H04B10/25 已存在)")
                i += 1
                continue
            log.append(f"REN B10 -> H04B10/25 | {newname}")
            out.append([part, "H04B10/25", point, newname])
            i += 1
            continue
        # 前一行以“至（…）”结尾且本行为空：本行继承括号说明，前一行去掉“至”
        if name == "" and out and "（" in out[-1][3] and "）" in out[-1][3]:
            m = re.search(r"（[^（）]*）\s*$", out[-1][3])
            if m:
                out[-1][3] = re.sub(r"^至\s*", "", out[-1][3]).strip()
                name = m.group(0)
                log.append(f"RANGE {ipc} -> {name}")
                out.append([part, ipc, point, name])
                i += 1
                continue
        # 分号开头的残句：前一行未闭合括号则并回前一行并删除本行
        if name.startswith("；") and out and out[-1][3].count("（") > out[-1][3].count("）"):
            out[-1][3] = out[-1][3] + name
            log.append(f"MERGE {ipc} -> {out[-1][1]}")
            i += 1
            continue
        if name.startswith("；"):
            name = name.lstrip("；").strip()
            log.append(f"STRIP {ipc} -> {name[:20]}")
        out.append([part, ipc, point, name])
        i += 1

    for r in out:
        r[3] = clean_tail(r[3])

    with open(os.path.join(src, f"{v}-全部.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(out)
    for p in "ABCDEFGH":
        fp = os.path.join(src, f"{v}-{p}.csv")
        if os.path.exists(fp):
            with open(fp, "w", encoding="utf-8-sig", newline="") as f:
                w = csv.writer(f); w.writerow(header)
                w.writerows([r for r in out if r[0] == p])
    # 复核
    def bad(s):
        s = s.strip()
        return (s == "" or bool(re.match(r"^[／/]", s)) or bool(re.match(r"^00(?:\s|[^\d])", s))
                or not re.search(r"[\u4e00-\u9fffA-Za-z0-9]", s) or bool(re.match(r"^[，,、。；;：:）)\]]", s)))
    left = [r[1] for r in out if bad(r[3])]
    print(f"== {v}: {len(data)} -> {len(out)}  left_bad={left}")
    for l in log:
        print("   ", l)
