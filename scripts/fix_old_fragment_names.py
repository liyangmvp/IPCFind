# -*- coding: utf-8 -*-
"""清理 2008-2019 八个旧版里解析错位造成的残句名称。

异常形态：空名称、仅标点（如 “)”“）”）、以标点或 “/”“00” 开头。
修复口径：同一号码在其他年份版本里的完整标题作为基准（优先取更晚的相邻版本，
其次取更早版本）；B31B 系列中印刷为“x/04 至 x/12（包含在…中）”的码位，
空名称补为括号里的归属说明，前一行去掉开头的“至”。
"""
import csv, os, re, shutil, sys

ROOT = r"D:\工作\数据\IPC"
OLD = ["2008.01", "2008.04", "2009.01", "2010.01", "2011.01", "2012.01", "2018.01", "2019.01"]
ALL = OLD + ["2020.01", "2021.01", "2022.01", "2023.01", "2024.01"]
BACKUP = os.path.join(ROOT, "_backup_before_name_fix")


def bad(s: str) -> bool:
    s = (s or "").strip()
    if s == "":
        return True
    if re.match(r"^[／/]", s):
        return True
    if re.match(r"^00(?:\s|[^\d])", s):
        return True
    if not re.search(r"[\u4e00-\u9fffA-Za-z0-9]", s):
        return True
    if re.match(r"^[，,、。；;：:）)\]]", s):
        return True
    return False


def load(v):
    p = os.path.join(ROOT, v, "csv", f"{v}-全部.csv")
    with open(p, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    return rows[0], rows[1:]


def norm_title(s: str) -> str:
    s = s.replace("\ue010", " ")
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"(?<=[\u4e00-\u9fff])\s+(?=[\u4e00-\u9fff])", "", s)
    return s


def main():
    clean = {}
    for v in ALL:
        _, data = load(v)
        d = {}
        for r in data:
            if not bad(r[3]):
                d.setdefault(r[1], norm_title(r[3]))
        clean[v] = d

    for v in OLD:
        header, data = load(v)
        bak = os.path.join(BACKUP, v, "csv")
        os.makedirs(bak, exist_ok=True)
        src_dir = os.path.join(ROOT, v, "csv")
        for fn in os.listdir(src_dir):
            if fn.lower().endswith(".csv"):
                shutil.copy2(os.path.join(src_dir, fn), os.path.join(bak, fn))

        # 按时间距离排列的参考版本
        others = sorted([x for x in ALL if x != v], key=lambda x: abs(ALL.index(x) - ALL.index(v)))
        out, pending, log = [], [], []
        for r in data:
            part, ipc, point, name = r[0], r[1], r[2], r[3]
            if not bad(name):
                # B31B 范围行：去掉开头的“至”
                if ipc.startswith("B31B") and name.strip().startswith("至"):
                    name = re.sub(r"^至\s*", "", name.strip())
                    log.append(f"TRIM {ipc}")
                out.append([part, ipc, point, name])
                continue
            found = None
            for o in others:
                if ipc in clean[o]:
                    found = clean[o][ipc]
                    break
            if found:
                out.append([part, ipc, point, found])
                log.append(f"FIX {ipc} {name[:12]!r} -> {found[:24]!r}")
            else:
                pending.append(len(out))
                out.append([part, ipc, point, name])
        # 剩余空名称：B31B 范围归属，从同组上一行取“（包含在…中）”
        for idx in pending:
            r = out[idx]
            if r[1].startswith("B31B") and r[3].strip() == "" and idx > 0:
                prev = out[idx - 1]
                m = re.search(r"（包含在[^）]+中）", prev[3])
                if m:
                    r[3] = m.group(0)
                    log.append(f"RANGE {r[1]} -> {r[3]}")
                    continue
            log.append(f"KEEP {r[1]} {r[3][:20]!r}")
        with open(os.path.join(src_dir, f"{v}-全部.csv"), "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f); w.writerow(header); w.writerows(out)
        for p in "ABCDEFGH":
            fp = os.path.join(src_dir, f"{v}-{p}.csv")
            if os.path.exists(fp):
                with open(fp, "w", encoding="utf-8-sig", newline="") as f:
                    w = csv.writer(f); w.writerow(header)
                    w.writerows([r for r in out if r[0] == p])
        left = [r[1] for r in out if bad(r[3])]
        print(f"== {v}: fixed={len(log)} left_bad={len(left)} {left[:10]}")
        for l in log[:6]:
            print("   ", l)


if __name__ == "__main__":
    main()
