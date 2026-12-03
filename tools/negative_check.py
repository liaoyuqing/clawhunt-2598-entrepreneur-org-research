#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""negative_check.py - prove check_docs.py is not a rubber stamp.

The check runs three deliberate breakages in a throw-away copy of the repository:

  M1  delete official source rows until only 2 official sources remain
                                                    -> AC4 (official >= 3) must fail
  M2  rebuild the agenda table with only 2 of the 4 columns
                                                    -> AC2 (agenda 4 columns) must fail
  M3  delete two "映射：" items from the borrowable section
                                                    -> AC3 (borrowable >= 5) must fail

Every mutation is verified to have really changed the file (applied>0); otherwise
the run fails, so a silently mis-typed mutation cannot masquerade as a caught one.
The pristine tree must exit 0 before and after.

Run:  python tools/negative_check.py
Exit: 0 when all three mutations are caught and the pristine tree still passes.
"""
import csv
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {"docs", ".git", "__pycache__"}
OFFICIAL_MIN = 3
BORROWABLE_MIN = 5


def read(path):
    with io.open(path, encoding="utf-8") as fh:
        return fh.read()


def write(path, text):
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def make_copy():
    dst = tempfile.mkdtemp(prefix="neg2598-")
    for name in os.listdir(ROOT):
        if name in SKIP:
            continue
        src, tgt = os.path.join(ROOT, name), os.path.join(dst, name)
        if os.path.isdir(src):
            shutil.copytree(src, tgt)
        else:
            shutil.copy2(src, tgt)
    return dst


def run_check(workdir):
    proc = subprocess.run([sys.executable, os.path.join("tools", "check_docs.py")],
                          cwd=workdir, capture_output=True, text=True, encoding="utf-8")
    out = (proc.stdout or "") + (proc.stderr or "")
    return proc.returncode, out.strip()


def last_line(out):
    lines = [l for l in out.splitlines() if l.strip()]
    return lines[-1] if lines else "<no output>"


def mutate_drop_official(workdir):
    """Keep at most OFFICIAL_MIN-1 official rows."""
    path = os.path.join(workdir, "sources.csv")
    with io.open(path, encoding="utf-8", newline="") as fh:
        rows = [r for r in csv.reader(fh) if any((c or "").strip() for c in r)]
    header, body = rows[0], rows[1:]
    keep, dropped = [], 0
    officials_left = OFFICIAL_MIN - 1
    for row in body:
        if len(row) > 3 and row[3].strip() == "官方":
            if officials_left > 0:
                officials_left -= 1
                keep.append(row)
            else:
                dropped += 1
            continue
        keep.append(row)
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(keep)
    write(path, buf.getvalue())
    return dropped, "dropped %d official rows, %d left" % (dropped, OFFICIAL_MIN - 1)


def mutate_drop_agenda_cols(workdir):
    """Rebuild the agenda table with the first two columns only."""
    path = os.path.join(workdir, "agenda-template.md")
    out, applied = [], 0
    for line in read(path).splitlines():
        stripped = line.strip()
        if stripped.startswith("|") and stripped.endswith("|") and len(stripped) > 2:
            cells = [c.strip() for c in stripped.strip("|").split("|")]
            if len(cells) == 4:
                out.append("| " + " | ".join(cells[:2]) + " |")
                applied += 1
                continue
        out.append(line)
    write(path, "\n".join(out) + "\n")
    return applied, "rewrote %d rows of the 4-column agenda table as 2 columns" % applied


def mutate_drop_borrowable(workdir):
    """Delete mapped items until fewer than BORROWABLE_MIN remain."""
    path = os.path.join(workdir, "memo.md")
    lines = read(path).splitlines()
    start = None
    for i, line in enumerate(lines):
        if line.startswith("## ") and "可借鉴点" in line:
            start = i
            break
    if start is None:
        return 0, "borrowable section not found"
    end = len(lines)
    for k in range(start + 1, len(lines)):
        if lines[k].startswith("## "):
            end = k
            break
    body = lines[start + 1:end]
    total = sum(1 for line in body if re.match(r"^\*\*\d+[.、]", line.strip()))
    target_removed = max(1, total - (BORROWABLE_MIN - 1))
    blocks, block = [], []
    for line in body:
        if re.match(r"^\*\*\d+[.、]", line.strip()):
            if block:
                blocks.append(block)
            block = [line]
        else:
            block.append(line)
    if block:
        blocks.append(block)
    kept, count = [], 0
    for blk in blocks:
        text = "\n".join(blk)
        if count < target_removed and "映射：" in text:
            count += 1
            continue
        kept.extend(blk)
    write(path, "\n".join(lines[:start + 1] + kept + lines[end:]) + "\n")
    return count, "removed %d of %d borrowable items, %d left" % (count, total, total - count)


MUTATIONS = [
    ("M1", "AC4 sources official>=3", mutate_drop_official),
    ("M2", "AC2 agenda 4 columns", mutate_drop_agenda_cols),
    ("M3", "AC3 borrowable>=5", mutate_drop_borrowable),
]


def main():
    print("root=" + ROOT)
    pristine_code, pristine_out = run_check(ROOT)
    print("PRISTINE exit_code=%d last=%s" % (pristine_code, last_line(pristine_out)))
    failures = []
    if pristine_code != 0:
        failures.append("pristine_not_pass")

    for tag, target, fn in MUTATIONS:
        work = make_copy()
        try:
            applied, how = fn(work)
            code, out = run_check(work)
            failing = [l for l in out.splitlines() if l.startswith("FAILED_CHECKS=")]
            caught = code != 0 and last_line(out) == "RESULT: FAIL"
            print("%s target=%s applied=%d mutation=%s exit_code=%d last=%s %s" % (
                tag, target, applied, how, code, last_line(out),
                failing[0] if failing else ""))
            if applied <= 0:
                failures.append("%s mutation_not_applied" % tag)
            elif not caught:
                failures.append("%s not_caught" % tag)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    final_code, final_out = run_check(ROOT)
    print("RESTORED exit_code=%d last=%s" % (final_code, last_line(final_out)))
    if final_code != 0:
        failures.append("restored_not_pass")

    if failures:
        print("UNCAUGHT=" + ",".join(failures))
        print("RESULT: FAIL")
        return 1
    print("mutations=3 caught=3 pristine_pass=true restored_pass=true")
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())