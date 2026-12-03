#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""build_pdf.py - export the three deliverables from Markdown to PDF.

The PDF is generated from the same .md files that check_docs.py asserts on, so the
PDF and the Markdown can never drift apart. CJK text is set with the built-in
STSong-Light CID font that ships with ReportLab (no external font file needed).

Run:  python tools/build_pdf.py
Exit: 0 on success; the PDFs land in docs/pdf/.
Deps: reportlab >= 4 (pip install reportlab)
"""
import io
import os
import sys

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib import colors

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "docs", "pdf")
FONT = "STSong-Light"

JOBS = [
    ("memo.md", "S1-RES-005-研究备忘录.pdf", "研究备忘录：企业家组织的小组制与会员资格年审"),
    ("compare-table.md", "S1-RES-005-五维对比表.pdf", "5 维对比表：YPO / EO / Vistage"),
    ("agenda-template.md", "S1-RES-005-小组会议议程模板.pdf", "小组会议议程模板（1 页）"),
]


def styles():
    return {
        "title": ParagraphStyle("title", fontName=FONT, fontSize=17, leading=24, spaceAfter=6),
        "h1": ParagraphStyle("h1", fontName=FONT, fontSize=14, leading=20, spaceBefore=10, spaceAfter=4),
        "h2": ParagraphStyle("h2", fontName=FONT, fontSize=12, leading=17, spaceBefore=8, spaceAfter=3),
        "body": ParagraphStyle("body", fontName=FONT, fontSize=9.5, leading=15, spaceAfter=3),
        "quote": ParagraphStyle("quote", fontName=FONT, fontSize=8.5, leading=13,
                                textColor=colors.HexColor("#444444"), spaceAfter=2, leftIndent=8),
        "cell": ParagraphStyle("cell", fontName=FONT, fontSize=7.6, leading=10.4),
    }


def esc(text):
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def inline(text):
    """Keep the emphasis markers readable in print without a full md parser."""
    return esc(text.replace("**", "").replace("`", ""))


def md_to_flowables(path, subtitle, st):
    flow = [Paragraph(esc(subtitle), st["title"]), Spacer(1, 4)]
    lines = io.open(path, encoding="utf-8").read().splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()
        if not stripped:
            i += 1
            continue
        if stripped.startswith("|") and stripped.endswith("|") and len(stripped) > 2:
            block = []
            while i < len(lines):
                cur = lines[i].strip()
                if cur.startswith("|") and cur.endswith("|") and len(cur) > 2:
                    block.append(cur)
                    i += 1
                else:
                    break
            rows = []
            for row in block:
                cells = [c.strip() for c in row.strip("|").split("|")]
                if all(set(c) <= set("-: ") and c for c in cells):
                    continue
                width = (a4_usable() / max(1, len(cells)))
                rows.append([Paragraph(inline(c), st["cell"]) for c in cells])
            if rows:
                table = Table(rows, colWidths=[(a4_usable() / len(rows[0]))] * len(rows[0]))
                table.setStyle(TableStyle([
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#999999")),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EFEFEF")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 3),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                    ("TOPPADDING", (0, 0), (-1, -1), 2),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]))
                flow.append(table)
                flow.append(Spacer(1, 6))
            continue
        if stripped.startswith("# "):
            # the document title is already printed as the PDF title, so skip the duplicate H1
            i += 1
            continue
        elif stripped.startswith("## "):
            flow.append(Paragraph(inline(stripped[3:]), st["h2"]))
        elif stripped.startswith("### "):
            flow.append(Paragraph(inline(stripped[4:]), st["h2"]))
        elif stripped.startswith(">"):
            flow.append(Paragraph(inline(stripped.lstrip("> ")), st["quote"]))
        elif stripped.startswith("- ") or stripped.startswith("* "):
            flow.append(Paragraph("· " + inline(stripped[2:]), st["body"]))
        else:
            flow.append(Paragraph(inline(stripped), st["body"]))
        i += 1
    return flow


def a4_usable():
    return A4[0] - 2 * 18 * mm


def main():
    pdfmetrics.registerFont(UnicodeCIDFont(FONT))
    os.makedirs(OUT_DIR, exist_ok=True)
    st = styles()
    for src, out_name, subtitle in JOBS:
        src_path = os.path.join(ROOT, src)
        out_path = os.path.join(OUT_DIR, out_name)
        doc = SimpleDocTemplate(out_path, pagesize=A4,
                                leftMargin=18 * mm, rightMargin=18 * mm,
                                topMargin=16 * mm, bottomMargin=16 * mm,
                                title=subtitle, author="ClawForge delivery")
        flow = md_to_flowables(src_path, subtitle, st)
        doc.build(flow)
        size = os.path.getsize(out_path)
        print("EXPORTED source=%s pdf=%s bytes=%d" % (src, os.path.relpath(out_path, ROOT), size))
        if size < 3000:
            print("ERROR pdf too small, generation likely failed: " + out_path)
            return 1
    print("RESULT: PASS exported=3")
    return 0


if __name__ == "__main__":
    sys.exit(main())
