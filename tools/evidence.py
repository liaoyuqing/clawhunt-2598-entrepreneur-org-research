#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""evidence.py - run every check for real and write the logs into docs/checks/.

Each log starts with the machine facts a reviewer needs to replay the run
(command, cwd, python version, timestamp) and ends with the real exit code and the
real last output line, copied verbatim from the child process. Nothing here is
hand-written: the body of every log is child stdout/stderr as produced.

Run:  python tools/evidence.py
Exit: 0 when every command it runs exits 0.
"""
import datetime
import io
import os
import platform
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "checks")

STEPS = [
    ("check_docs.log", [sys.executable, "tools/check_docs.py"], "AC1-AC4 + memo length machine checks"),
    ("negative-control.log", [sys.executable, "tools/negative_check.py"], "deliberate breakages must turn the checks red"),
    ("pdf-build.log", [sys.executable, "tools/build_pdf.py"], "Markdown to PDF export"),
    ("memo-chars.log", [sys.executable, "tools/count_chars.py"], "character counts measured with len()"),
]


def run(name, argv, note):
    started = datetime.datetime.now().astimezone()
    proc = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    out = (proc.stdout or "").rstrip()
    err = (proc.stderr or "").rstrip()
    lines = [l for l in out.splitlines() if l.strip()]
    last = lines[-1] if lines else "<no output>"
    body = [
        "# " + name,
        "note=" + note,
        "command=" + " ".join(argv),
        "cwd=" + ROOT,
        "python=" + platform.python_version() + " platform=" + platform.platform(),
        "started=" + started.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "-" * 72,
        out,
    ]
    if err:
        body += ["-" * 72, "STDERR:", err]
    body += ["-" * 72,
             "exit_code=" + str(proc.returncode),
             "last_line=" + last,
             "result=" + ("PASS" if proc.returncode == 0 else "FAIL"),
             ""]
    path = os.path.join(OUT, name)
    with io.open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(body))
    print("WROTE %-24s exit_code=%d last_line=%s" % (name, proc.returncode, last))
    return proc.returncode


def main():
    os.makedirs(OUT, exist_ok=True)
    codes = [run(name, argv, note) for name, argv, note in STEPS]
    bad = [s[0] for s, c in zip(STEPS, codes) if c != 0]
    if bad:
        print("FAILED_LOGS=" + ",".join(bad))
        print("RESULT: FAIL")
        return 1
    print("logs=%d all_exit_zero=true" % len(STEPS))
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
