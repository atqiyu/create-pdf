#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""QA gate for a create-pdf document.

Checks
  1. Scale            - body text measures the profile's size; a uniform ratio
                        != 1 means Chrome shrank the document (element too wide).
  2. TOC              - no page-number placeholders left on the contents pages.
  3. Split headings   - no heading is the last line of a page.
  4. Empty pages      - no body page is nearly blank.
  5. Geometry         - every page matches the profile's paper size.
  6. Fonts            - no Type3 glyphs (CFF/OTF CJK vectorised by Chrome).
  7. Renders          - one PNG per page for visual review.

The profile is read from the PDF keywords written by build.py ("profile=…"),
so a sheet is not judged by report rules. --profile overrides the detection;
documents built with --no-stamp fall back to "report".

Front matter (cover + contents) is excluded from checks 1, 3 and 4. Its extent
comes from the PDF outline, with the first chapter heading as a fallback.

Usage:
    python qa_check.py --pdf out/doc.pdf [--profile report|sheet] [--dpi 150]
"""
import os
import re
import json
import argparse
from collections import Counter

import pymupdf

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROFILES = os.path.join(SKILL, "profiles")
DEFAULT_PROFILE = "report"
HEADING_NAMES = {1: "h1", 2: "h2", 3: "h3"}
# build.py writes two middle dots when it cannot locate a heading; v0.1.0 wrote
# an em dash instead, accepted below only as a whole line so that prose and
# titles containing “—” (e.g. “2026—2028 年”) do not trip the check.
PLACEHOLDER = "\u00b7\u00b7"
LEGACY_PLACEHOLDER = "\u2014"


def load_profile(name):
    path = os.path.join(PROFILES, name, "profile.json")
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def profile_of(doc, override):
    """--profile wins, then the keyword stamped by build.py, then report."""
    if override:
        return override
    keywords = (doc.metadata or {}).get("keywords") or ""
    m = re.search(r"profile=([A-Za-z0-9_-]+)", keywords)
    return m.group(1) if m else DEFAULT_PROFILE


def lines_of(page):
    """(bottom_y, text, max_font_size) for every non-empty line on a page."""
    out = []
    for b in page.get_text("dict")["blocks"]:
        for l in b.get("lines", []):
            txt = "".join(s["text"] for s in l["spans"]).strip()
            if txt:
                out.append((l["bbox"][3], txt, max(s["size"] for s in l["spans"])))
    return out


def body_start(doc, chapter_pt):
    """0-based index of the first body page, i.e. past cover and contents.

    The outline is authoritative (stamp() writes level-1 bookmarks at chapter
    openers); without one, fall back to the first page carrying a chapter
    heading.
    """
    try:
        chapters = [page for lvl, _t, page in doc.get_toc(simple=True) if lvl == 1]
    except Exception:
        chapters = []
    if chapters:
        return max(0, min(chapters) - 1)
    for pno in range(doc.page_count):
        if any(abs(sz - chapter_pt) < 0.6 for _y, _t, sz in lines_of(doc[pno])):
            return pno
    return 0


def check_scale(doc, start, body_pt, h1_pt):
    """Look for the declared body size, then the heading size.

    A missing body size with a correct heading size is not scaling — it only
    means the document has no prose yet. Only when neither anchor is present is
    the most common size treated as a scaled one.
    """
    c = Counter()
    for pno in range(start, doc.page_count):
        for _y, txt, sz in lines_of(doc[pno]):
            c[round(sz, 1)] += len(txt)
    if not c:
        return "SKIP (no body text)"
    if any(abs(sz - body_pt) <= 0.25 for sz in c):
        return f"OK (body {body_pt}pt, pages {start + 1}-{doc.page_count})"
    if any(abs(sz - h1_pt) <= 0.25 for sz in c):
        return f"OK (headings at {h1_pt}pt; no body prose yet)"
    mode = c.most_common(1)[0][0]
    ratio = mode / body_pt
    if 0.5 < ratio < 1.5:
        return (f"SCALED {ratio:.2f}x — body text measures {mode}pt instead of "
                f"{body_pt}pt; an element is wider than the text block")
    return f"SKIP (unexpected sizes: {sorted(c)[:6]})"


def check_toc(doc, start, chapter_pt):
    """A placeholder can only survive on the contents pages, i.e. before the
    first chapter. Requiring the “目录” title keeps the cover out of the scan."""
    first = next((pno for pno in range(start) if "目录" in doc[pno].get_text()), None)
    if first is None:
        return "SKIP (no table of contents found)"
    pages = [first]
    for pno in range(first + 1, start):
        # a TOC spilling onto a second page has no chapter heading on it
        if any(abs(sz - chapter_pt) < 0.6 for _y, _t, sz in lines_of(doc[pno])):
            break
        pages.append(pno)
    bad = []
    for pno in pages:
        n = 0
        for _y, txt, _sz in lines_of(doc[pno]):
            t = txt.strip()
            if PLACEHOLDER in t or t == LEGACY_PLACEHOLDER:
                n += 1
        if n:
            bad.append(f"p{pno + 1} ({n} left)")
    return ("OK (all entries numbered)" if not bad
            else "missing page numbers -> " + ", ".join(bad))


def check_split_headings(doc, start, heading_pt):
    bad = []
    for pno in range(start, doc.page_count):
        page = doc[pno]
        # ignore the stamped header/footer, which sit outside the text block
        body = [x for x in lines_of(page) if 40 < x[0] < page.rect.height - 45]
        if not body:
            continue
        _y, txt, sz = max(body, key=lambda x: x[0])
        for lvl, pt in heading_pt.items():
            if abs(sz - pt) < 0.7:
                bad.append(f"p{pno + 1}: {HEADING_NAMES[lvl]} “{txt[:18]}”")
    return "OK" if not bad else "split headings -> " + "; ".join(bad[:4])


def check_empty_pages(doc, start, min_chars, geometry):
    """Count only text inside the text block: the stamped header/footer live in
    the margins and would otherwise let a long title mask a nearly blank page."""
    top = geometry["margin_top_mm"] / 25.4 * 72 - 4
    bottom = doc[0].rect.height - geometry["margin_bottom_mm"] / 25.4 * 72 + 4
    bad = []
    for pno in range(start, doc.page_count):
        chars = sum(len(txt) for y, txt, _sz in lines_of(doc[pno])
                    if top <= y <= bottom)
        if chars < min_chars:
            bad.append(f"p{pno + 1} ({chars} chars)")
    return "OK (no near-empty body pages)" if not bad else "near-empty: " + ", ".join(bad)


def check_geometry(doc, page):
    want_w = page["width_mm"] / 25.4 * 72
    want_h = page["height_mm"] / 25.4 * 72
    bad = [f"p{i + 1}:{p.rect.width:.0f}x{p.rect.height:.0f}pt"
           for i, p in enumerate(doc)
           if abs(p.rect.width - want_w) > 2 or abs(p.rect.height - want_h) > 2]
    size = f"{page['width_mm']}×{page['height_mm']} mm"
    return (f"{doc.page_count} pages, {size}" if not bad
            else f"wrong size {size} -> " + "; ".join(bad))


def check_fonts(doc):
    t3, names = set(), set()
    for page in doc:
        for f in page.get_fonts():
            n = f[3] or ""
            if "Type3" in n:
                t3.add(page.number + 1)
            elif n:
                names.add(n.split("+")[-1])
    if t3:
        return False, f"Type3 glyphs on pages {sorted(t3)} -> use a TrueType CJK font"
    keys = ("YaHei", "SimSun", "SimHei", "Noto", "Song", "Hei", "Droid")
    cjk = [n for n in names if any(k in n for k in keys)]
    return True, "OK (" + ", ".join(sorted(cjk)[:4]) + ")"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", required=True)
    ap.add_argument("--profile", default="",
                    help="layout profile to check against (default: read from the PDF)")
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--out", default="qa")
    a = ap.parse_args()

    doc = pymupdf.open(a.pdf)
    name = profile_of(doc, a.profile)
    prof = load_profile(name)
    if prof is None:
        print(f"[warn] unknown profile {name!r}, checking as {DEFAULT_PROFILE}")
        name, prof = DEFAULT_PROFILE, load_profile(DEFAULT_PROFILE)
    heading_pt = {1: prof["type"]["h1_pt"], 2: prof["type"]["h2_pt"],
                  3: prof["type"]["h3_pt"]}
    start = body_start(doc, heading_pt[1])
    print(f"profile: {name} · {prof.get('label', '')}")

    print("[1/7] scale ...");      print("      ", check_scale(doc, start, prof["type"]["body_pt"], heading_pt[1]))
    print("[2/7] toc ...");        print("      ", check_toc(doc, start, heading_pt[1]))
    print("[3/7] headings ...");   print("      ", check_split_headings(doc, start, heading_pt))
    print("[4/7] empty pages ..."); print("      ", check_empty_pages(doc, start, prof.get("empty_page_min_chars", 90), prof["page"]))
    print("[5/7] geometry ...");   print("      ", check_geometry(doc, prof["page"]))
    ok, msg = check_fonts(doc)
    print("[6/7] fonts ...");      print("      ", ("PASS " if ok else "WARN ") + msg)
    print("[7/7] renders ...")
    os.makedirs(a.out, exist_ok=True)
    for i, page in enumerate(doc, 1):
        page.get_pixmap(dpi=a.dpi).save(os.path.join(a.out, f"page{i:02d}.png"))
    print(f"       {doc.page_count} PNGs -> {a.out}")
    doc.close()


if __name__ == "__main__":
    main()
