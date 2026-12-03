#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""check_docs.py - machine-checkable assertions for every acceptance criterion of S1-RES-005.

Run:  python tools/check_docs.py
Exit: 0 when every check passes (last line "RESULT: PASS"), 1 otherwise.

Every assertion below maps one-to-one onto an AC of the ticket:
  AC1  compare table covers 3 objects x 5 dimensions, no empty cell     -> compare_cells / empty
  AC2  agenda template is one page with 4 columns and >= 6 steps        -> agenda_cols / agenda_rows
  AC3  borrowable >= 5 each with a module mapping, inapplicable >= 3    -> borrowable / mapped / inapplicable
  AC4  sources >= 8 rows, official >= 3, every row has a valid date     -> sources / official / dates_ok
  plus memo length 3000-5000 chars, source URL domain whitelist
"""
import csv
import io
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

MEMO = os.path.join(ROOT, "memo.md")
COMPARE = os.path.join(ROOT, "compare-table.md")
AGENDA = os.path.join(ROOT, "agenda-template.md")
SOURCES = os.path.join(ROOT, "sources.csv")

DIMENSIONS = ["资格门槛", "小组制", "年审退出", "分会治理", "数字化工具"]
OBJECTS = ["YPO", "EO", "Vistage"]
AGENDA_COLS = ["环节", "时长", "主持要点", "保密提示"]
OFFICIAL_DOMAINS = ("ypo.org", "eonetwork.org", "vistage.com")
MEDIA_DOMAINS = (
    "reuters.com", "bloomberg.com", "ft.com", "wsj.com", "forbes.com",
    "hbr.org", "cnbc.com", "economist.com", "fortune.com", "nytimes.com",
)
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MIN_MEMO, MAX_MEMO = 3000, 5000


def read(path):
    with io.open(path, encoding="utf-8") as fh:
        return fh.read()


def md_tables(text):
    """Return list of tables; each table is a list of rows; each row a list of cells."""
    tables, cur = [], []
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("|") and line.endswith("|") and len(line) > 2:
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                continue
            cur.append(cells)
        else:
            if cur:
                tables.append(cur)
                cur = []
    if cur:
        tables.append(cur)
    return tables


def section(text, heading_prefix):
    """Slice the body of a '## heading' section up to the next '## ' heading."""
    lines, out, inside = text.splitlines(), [], False
    for line in lines:
        if line.startswith("## "):
            inside = line.strip().startswith(heading_prefix)
            continue
        if inside:
            out.append(line)
    return "\n".join(out)


def numbered_items(body):
    """Split a section into items that start with '**N. ' (or 'N. ' as a fallback)."""
    items, cur = [], []
    for line in body.splitlines():
        stripped = line.strip()
        if re.match(r"^\*\*\d+[.、]", stripped) or re.match(r"^\d+[.、]\s", stripped):
            if cur:
                items.append("\n".join(cur).strip())
            cur = [stripped]
        elif stripped:
            cur.append(stripped)
    if cur:
        items.append("\n".join(cur).strip())
    return [i for i in items if i]


def check_compare():
    text = read(COMPARE)
    rows = None
    for table in md_tables(text):
        header = table[0]
        if all(d in header for d in DIMENSIONS):
            rows = table
            break
    if rows is None:
        return {"compare_cells": 0, "empty": -1,
                "detail": "compare table with the 5 dimension columns not found"}
    header, body = rows[0], rows[1:]
    idx = {d: header.index(d) for d in DIMENSIONS}
    name_col = header.index("对象") if "对象" in header else 0
    seen, cells, empty = {}, 0, 0
    for row in body:
        obj = row[name_col].strip()
        if obj not in OBJECTS:
            continue
        seen[obj] = True
        for dim in DIMENSIONS:
            value = row[idx[dim]].strip() if idx[dim] < len(row) else ""
            cells += 1
            if len(value) < 6 or value in {"见正文", "-", "无"}:
                empty += 1
    missing = [o for o in OBJECTS if o not in seen]
    return {"compare_cells": cells, "empty": empty,
            "detail": "objects=" + ",".join(seen.keys()) + " missing=" + ",".join(missing)}


def check_agenda():
    text = read(AGENDA)
    rows = None
    for table in md_tables(text):
        header = table[0]
        if all(c in header for c in AGENDA_COLS):
            rows = table
            break
    if rows is None:
        return {"agenda_cols": 0, "agenda_rows": 0, "detail": "agenda table not found"}
    header, body = rows[0], rows[1:]
    idx = {c: header.index(c) for c in AGENDA_COLS}
    good = 0
    for row in body:
        if all(idx[c] < len(row) and row[idx[c]].strip() for c in AGENDA_COLS):
            good += 1
    return {"agenda_cols": sum(1 for c in AGENDA_COLS if c in header), "agenda_rows": good,
            "detail": "total_rows=" + str(len(body))}


def check_borrowable():
    text = read(MEMO)
    borrow = numbered_items(section(text, "## 三、可借鉴点"))
    mapped = [i for i in borrow if "映射：" in i]
    inapp = numbered_items(section(text, "## 四、不适用点"))
    return {"borrowable": len(borrow), "mapped": len(mapped), "inapplicable": len(inapp)}


def check_sources():
    with io.open(SOURCES, encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.reader(fh) if any((c or "").strip() for c in r)]
    if not rows:
        return {"sources": 0, "official": 0, "dates_ok": False, "detail": "empty csv"}
    header, body = [c.strip() for c in rows[0]], rows[1:]
    need = ["序号", "来源名称", "URL", "类型", "访问日期"]
    missing = [c for c in need if c not in header]
    ci = {c: header.index(c) for c in need if c in header}
    official, dates_ok, bad_date, domains = 0, True, [], []
    for row in body:
        if all(ci[c] < len(row) for c in ci):
            if row[ci["类型"]].strip() == "官方":
                official += 1
            d = row[ci["访问日期"]].strip()
            if not DATE_RE.match(d):
                dates_ok = False
                bad_date.append(d or "<empty>")
            if "URL" in ci and ci["URL"] < len(row):
                domains.append(row[ci["URL"]].strip())
    allowed = OFFICIAL_DOMAINS + MEDIA_DOMAINS
    off_domain = [u for u in domains if not any(u.split("//")[-1].split("/")[0].endswith(d) for d in allowed)]
    return {"sources": len(body), "official": official, "dates_ok": dates_ok,
            "cols_ok": not missing, "domains_ok": not off_domain,
            "detail": "missing_cols=" + (",".join(missing) or "none") +
                      " bad_dates=" + (",".join(bad_date) or "none") +
                      " off_whitelist=" + (",".join(off_domain) or "none")}


def check_memo_len():
    n = len(read(MEMO))
    return {"memo_chars": n, "in_range": MIN_MEMO <= n <= MAX_MEMO}


def main():
    failures = []
    print("cwd=" + os.getcwd())
    print("root=" + ROOT)

    cmp_res = check_compare()
    ok = cmp_res["compare_cells"] == 15 and cmp_res["empty"] == 0
    print("AC1 compare_cells=%d empty=%d ok=%s %s" % (
        cmp_res["compare_cells"], cmp_res["empty"], ok, cmp_res["detail"]))
    if not ok:
        failures.append("AC1")

    ag_res = check_agenda()
    ok = ag_res["agenda_cols"] == 4 and ag_res["agenda_rows"] >= 6
    print("AC2 agenda_cols=%d agenda_rows=%d ok=%s %s" % (
        ag_res["agenda_cols"], ag_res["agenda_rows"], ok, ag_res["detail"]))
    if not ok:
        failures.append("AC2")

    br_res = check_borrowable()
    ok = br_res["borrowable"] >= 5 and br_res["mapped"] == br_res["borrowable"] and br_res["inapplicable"] >= 3
    print("AC3 borrowable=%d mapped=%d inapplicable=%d ok=%s" % (
        br_res["borrowable"], br_res["mapped"], br_res["inapplicable"], ok))
    if not ok:
        failures.append("AC3")

    src_res = check_sources()
    ok = (src_res["sources"] >= 8 and src_res["official"] >= 3 and src_res["dates_ok"]
          and src_res["cols_ok"] and src_res["domains_ok"])
    print("AC4 sources=%d official=%d dates_ok=%s url_whitelist_ok=%s %s" % (
        src_res["sources"], src_res["official"], str(src_res["dates_ok"]).lower(),
        str(src_res["domains_ok"]).lower(), src_res["detail"]))
    if not ok:
        failures.append("AC4")

    memo_res = check_memo_len()
    print("MEMO memo_chars=%d in_range=%s" % (memo_res["memo_chars"], str(memo_res["in_range"]).lower()))
    if not memo_res["in_range"]:
        failures.append("MEMO")

    if failures:
        print("FAILED_CHECKS=" + ",".join(failures))
        print("RESULT: FAIL")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
