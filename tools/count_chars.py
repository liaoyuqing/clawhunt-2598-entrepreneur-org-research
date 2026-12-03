#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""count_chars.py - measure the deliverable sizes with plain len().

The ticket asks for a memo of 3000-5000 characters. This reports len() of each
Markdown deliverable so the number in the delivery note can be reproduced byte for
byte with the same call.

Run:  python tools/count_chars.py
Exit: 0 when the memo is inside the required range.
"""
import io
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["memo.md", "compare-table.md", "agenda-template.md", "sources.csv", "README.md"]
LOW, HIGH = 3000, 5000


def main():
    print("cwd=" + os.getcwd())
    memo = 0
    for name in FILES:
        path = os.path.join(ROOT, name)
        if not os.path.exists(path):
            print("%-20s MISSING" % name)
            continue
        with io.open(path, encoding="utf-8") as fh:
            text = fh.read()
        n = len(text)
        if name == "memo.md":
            memo = n
        print("%-20s len=%d lines=%d bytes=%d" % (name, n, text.count("\n") + 1,
                                                  os.path.getsize(path)))
    in_range = LOW <= memo <= HIGH
    print("memo_chars=%d range=%d-%d in_range=%s" % (memo, LOW, HIGH, str(in_range).lower()))
    if not in_range:
        print("RESULT: FAIL")
        return 1
    print("RESULT: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
