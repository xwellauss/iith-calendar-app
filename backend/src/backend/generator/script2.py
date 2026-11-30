"""
Claude Generated

Seems to work nicely

"""

#!/usr/bin/env python3
"""
IITH academic calendar PDF -> semesters/<semester_id>/calender.json  (no LLM)

    python extract_calendar.py docs/2026-jul-nov/academic_calendar.pdf [--out semesters]

How it works
  * Page 1 title gives the semester id and the year(s) for the day/month cells.
  * The schedule page is read as word *coordinates* (not text order, which pymupdf
    shuffles for this table).  Every "DD Mon" pair is a working day.
  * Holidays are the weekdays that have no date in the grid.  Their names come from the
    yellow cells; a name is matched to the missing weekday in the same column
    (Mon..Fri, found from the header) and, if a column has several, by top-to-bottom order.
  * A "Break" label marks its row; that row's Mon-Fri week is the break.
  * Every segment has exactly 12 working days (holidays and break days don't count), so
    segment k is simply working days [12(k-1) : 12k].  This sidesteps the table's merged
    segment cells, whose labels don't line up with the rows.
  * Page 1 (pair ranges) and page 3 (add/drop start dates) are used only as cross-checks.
"""
import argparse
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import pymupdf

N_SEGMENTS = 6
DAYS_PER_SEGMENT = 12          # the "No. of Week Days" column
MONTHS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
MONTH_RE = re.compile(r"^(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?$", re.I)
DAY_RE = re.compile(r"^\d{1,2}$")
COLUMNS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
DASH = "-\u2010\u2011\u2012\u2013\u2014"


class ParseError(Exception):
    pass


def mon_num(word):
    return MONTHS[word[:3].lower()]


def daterange(a, b):
    return [a + timedelta(i) for i in range((b - a).days + 1)]


# ---------------------------------------------------------------- page 1 / title
def read_title(text):
    m = re.search(
        rf"(\d{{4}}-\d{{2}})\s*\(\s*([A-Za-z]{{3}})[A-Za-z]*\s*[{DASH}]\s*([A-Za-z]{{3}})[A-Za-z]*\s+(\d{{4}})\s*\)",
        text)
    if not m:
        raise ParseError("couldn't find the 'Academic Calendar YYYY-YY (Mon-Mon YYYY)' title on page 1")
    ay, s, e, y = m.groups()
    start_m, end_m, end_y = mon_num(s), mon_num(e), int(y)

    def year_of(month):  # handles a semester that crosses new year (e.g. Aug-Jan)
        return end_y - 1 if start_m > end_m and month >= start_m else end_y

    return f"{ay}-{s.lower()}-{e.lower()}", year_of


def read_pairs(text, year_of):
    pairs = []
    for m in re.finditer(
            rf"(\d)-(\d)\s+Segment\s+(\d{{1,2}})\s+([A-Za-z]{{3,9}})\s*[{DASH}]\s*(\d{{1,2}})\s+([A-Za-z]{{3,9}})",
            text):
        d1, m1, d2, m2 = int(m[3]), mon_num(m[4]), int(m[5]), mon_num(m[6])
        pairs.append((date(year_of(m1), m1, d1), date(year_of(m2), m2, d2)))
    return pairs


# ---------------------------------------------------------------- schedule page
def date_tokens(words, year_of):
    """[(date, (cx, cy))] for every 'DD Mon' pair of consecutive words on one line."""
    idx = {(w[5], w[6], w[7]): w for w in words}
    out = []
    for w in words:
        nxt = idx.get((w[5], w[6], w[7] + 1))
        if nxt and DAY_RE.match(w[4]) and MONTH_RE.match(nxt[4]):
            mo = mon_num(nxt[4])
            try:
                d = date(year_of(mo), mo, int(w[4]))
            except ValueError:
                continue
            out.append((d, ((w[0] + nxt[2]) / 2, (w[1] + nxt[3]) / 2)))
    return out


def table_body(page):
    """Words below the header row (and above 'Contact Hours'), plus x-centres of the day columns."""
    words = page.get_text("words")
    hdr = {}
    for w in words:
        if w[4] in COLUMNS and (w[4] not in hdr or w[1] < hdr[w[4]][1]):
            hdr[w[4]] = w                       # topmost hit = header, not e.g. "Good Friday"
    absent = [c for c in COLUMNS if c not in hdr]
    if absent:
        raise ParseError(f"schedule header columns not found: {absent}")
    top = max(w[3] for w in hdr.values())
    bottom = min((w[1] for w in words if w[4].startswith("Contact") and w[1] > top), default=1e9)
    body = [w for w in words if w[1] >= top and w[3] <= bottom + 1]
    centers = [(hdr[c][0] + hdr[c][2]) / 2 for c in COLUMNS]
    return body, centers


def yellow_cells(page):
    """Outermost yellow-filled rectangles (holiday / break cells)."""
    rects = {}
    for d in page.get_drawings():
        c = d.get("fill")
        if c and len(c) == 3 and c[0] > 0.9 and c[1] > 0.9 and c[2] < 0.35:
            r = pymupdf.Rect(d["rect"])
            if r.width > 5 and r.height > 5:
                rects[tuple(round(v) for v in r)] = r

    def inside(a, b):
        return a.x0 >= b.x0 - 1 and a.y0 >= b.y0 - 1 and a.x1 <= b.x1 + 1 and a.y1 <= b.y1 + 1

    allr = list(rects.values())
    return [r for r in allr if not any(o != r and inside(r, o) for o in allr)]


def holiday_names(body, cells, centers, year_of):
    """[(column, y, name)] for yellow cells that hold a name instead of a date."""
    out = []
    for c in cells:
        inside = [w for w in body
                  if c.x0 <= (w[0] + w[2]) / 2 <= c.x1 and c.y0 <= (w[1] + w[3]) / 2 <= c.y1]
        if not inside or date_tokens(inside, year_of):
            continue                            # empty, or a dated cell of the break week
        txt = ""
        for w in sorted(inside, key=lambda w: (w[5], w[6], w[7])):
            txt = txt + w[4] if txt.endswith("-") else f"{txt} {w[4]}".strip()
        if txt.strip(":").lower() == "break":
            continue
        cx = (c.x0 + c.x1) / 2
        col = min(range(len(centers)), key=lambda i: abs(centers[i] - cx))
        out.append((col, c.y0, txt))
    return out


def break_weeks(body, tokens):
    """Mon-Fri of the row(s) labelled 'Break'."""
    days = set()
    for w in body:
        if w[4].strip(":").lower() == "break":
            yc = (w[1] + w[3]) / 2
            row = [d for d, (_, cy) in tokens if abs(cy - yc) <= 9]
            if not row:
                raise ParseError("found a 'Break' label but no dates on its row")
            monday = row[0] - timedelta(days=row[0].weekday())
            days |= {monday + timedelta(i) for i in range(5)}
    return sorted(days)


# ---------------------------------------------------------------- main extraction
def extract(pdf_path):
    warnings = []
    doc = pymupdf.open(pdf_path)
    texts = [p.get_text("text", sort=True) for p in doc]
    sched_i = next((i for i, t in enumerate(texts) if all(c in t for c in COLUMNS)), None)
    if sched_i is None:
        raise ParseError("no page with the Monday..Saturday schedule table")
    semester_id, year_of = read_title(texts[0])

    page = doc[sched_i]
    body, centers = table_body(page)
    tokens = date_tokens(body, year_of)
    listed = {d for d, _ in tokens}
    if not listed:
        raise ParseError("no 'DD Mon' dates found in the schedule table")

    # holidays = weekdays with no date in the grid
    span = daterange(min(listed), max(listed))
    missing = [d for d in span if d.weekday() < 5 and d not in listed]
    names = holiday_names(body, yellow_cells(page), centers, year_of)
    holidays = []
    for col in range(6):
        cands = [d for d in missing if d.weekday() == col]
        named = sorted((y, n) for c, y, n in names if c == col)
        if len(cands) != len(named):
            warnings.append(f"{COLUMNS[col]}: {len(cands)} date-less cell(s) but {len(named)} name(s) "
                            f"({[n for _, n in named]}) - check holidays")
        for i, d in enumerate(cands):
            holidays.append((d, named[i][1] if i < len(named) else "Unnamed holiday"))
    holidays.sort()

    brk = break_weeks(body, tokens)

    # segments: 12 working days each
    working = sorted(d for d in listed if d.weekday() < 5 and d not in set(brk))
    need = N_SEGMENTS * DAYS_PER_SEGMENT
    if len(working) < need:
        raise ParseError(f"only {len(working)} working days found, expected at least {need}")
    working = working[:need]               # anything after is the exam slot
    chunks = [working[i * DAYS_PER_SEGMENT:(i + 1) * DAYS_PER_SEGMENT] for i in range(N_SEGMENTS)]
    segments = [{"id": i, "start_date": c[0].isoformat(), "end_date": c[-1].isoformat()}
                for i, c in enumerate(chunks, 1)]

    # cross-checks (warnings only)
    pairs = read_pairs(texts[0], year_of)
    if len(pairs) != 3:
        warnings.append(f"expected 3 segment pairs on page 1, found {len(pairs)}")
    for i, (s, e) in enumerate(pairs):
        if i * 2 + 1 < N_SEGMENTS:
            if chunks[2 * i][0] != s:
                warnings.append(f"pair {2*i+1}-{2*i+2} starts {s} on page 1 but segment {2*i+1} starts {chunks[2*i][0]}")
            if chunks[2 * i + 1][-1] != e:
                warnings.append(f"pair {2*i+1}-{2*i+2} ends {e} on page 1 but segment {2*i+2} ends {chunks[2*i+1][-1]}")
    drop_i = next((i for i, t in enumerate(texts) if "Add/Drop" in t), None)
    if drop_i is not None:
        starts = {date(int(y), int(m), int(d))
                  for d, m, y in re.findall(r"(\d{2})/(\d{2})/(\d{4})", texts[drop_i])}
        for sid in (1, 3, 4, 5):
            if chunks[sid - 1][0] not in starts:
                warnings.append(f"segment {sid} start {chunks[sid-1][0]} not in the add/drop table")

    breaks = [{"id": 1, "start_date": brk[0].isoformat(), "end_date": brk[-1].isoformat()}] if brk else []
    data = {
        "semester_id": semester_id,
        "segments": segments,
        "holidays": [{"id": i, "name": n, "date": d.isoformat()} for i, (d, n) in enumerate(holidays, 1)],
        "breaks": breaks,
    }
    return data, warnings


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("--out", default="semesters", help="output root (default: semesters)")
    ap.add_argument("--dry-run", action="store_true", help="print only, don't write the file")
    args = ap.parse_args()

    try:
        data, warnings = extract(args.pdf)
    except ParseError as e:
        sys.exit(f"parse failed: {e}\n-> enter this one by hand with the manual script")

    print(json.dumps(data, indent=4))
    for w in warnings:
        print(f"WARNING: {w}", file=sys.stderr)
    if args.dry_run:
        return
    out_dir = Path(args.out) / data["semester_id"]
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "calender.json"
    out_path.write_text(json.dumps(data, indent=4), encoding="utf-8")
    print(f"saved {out_path}" + (f"  ({len(warnings)} warning(s), review before using)" if warnings else ""))


if __name__ == "__main__":
    main()
