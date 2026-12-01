"""
OpenCV Calender Extractor (prototype)

Renders the schedule page to an image, finds the text and the yellow cells with
OpenCV, reads them with Tesseract. Doesn't use the PDF text layer, so it should
also work on scanned calendars.

Needs: pip install opencv-python-headless pytesseract pymupdf  (+ the tesseract binary)
"""

import json
import re
from datetime import date, timedelta
from pathlib import Path

import cv2
import numpy as np
import pymupdf
import pytesseract

MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
DATE_RE = re.compile(r"(\d{1,2})\s*(" + "|".join(MONTHS) + ")", re.I)

semester_id = input("Enter Semester ID (YYYY-SM-EM): ")
year = int(semester_id[:4])
pdf_path = f"./docs/{semester_id}/calendar.pdf"
page_no = 2

output_dir = Path(f'data/semesters/{semester_id}')
output_dir.mkdir(parents=True, exist_ok=True)


# ---------- 1. page -> image, then keep only the text (remove table lines) ----------

pix = pymupdf.open(pdf_path)[page_no - 1].get_pixmap(dpi=200)
img = cv2.imdecode(np.frombuffer(pix.tobytes("png"), np.uint8), cv2.IMREAD_COLOR)

gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
_, ink = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)

h_lines = cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (60, 1)))
v_lines = cv2.morphologyEx(ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, 40)))
text = cv2.subtract(ink, cv2.dilate(h_lines | v_lines, np.ones((5, 5), np.uint8)))


def read_blobs(mask, grow):
    """Smear the mask so letters merge into blobs, OCR each blob -> [(cx, cy, w, h, text)]"""
    smeared = cv2.dilate(mask, cv2.getStructuringElement(cv2.MORPH_RECT, grow))
    contours, _ = cv2.findContours(smeared, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    blobs = []
    for c in contours:
        x, y, w, h = cv2.boundingRect(c)
        if not (40 < w < 400 and 15 < h < 150):     # skip specks and big non-cell stuff
            continue
        crop = cv2.copyMakeBorder(255 - mask[y:y + h, x:x + w], 10, 10, 10, 10, cv2.BORDER_CONSTANT, value=255)
        t = pytesseract.image_to_string(crop, config="--psm 6").strip()
        blobs.append((x + w / 2, y + h / 2, w, h, t))
    return blobs


# ---------- 2. every "DD Mon" blob is a working day; "Break" label gives the break row ----------

dates = []          # (date, cx, cy)
break_cy = None

for cx, cy, w, h, t in read_blobs(text, (22, 6)):
    m = DATE_RE.search(t)
    if m:
        try:
            d = date(year, MONTHS.index(m.group(2).lower()) + 1, int(m.group(1)))
        except ValueError:
            continue
        dates.append((d, cx, cy))
        cv2.rectangle(img, (int(cx - w / 2), int(cy - h / 2)), (int(cx + w / 2), int(cy + h / 2)), (0, 180, 0), 2)
    elif t.lower().startswith("break"):
        break_cy = cy

listed = {d for d, cx, cy in dates}
first, last = min(listed), max(listed)


# ---------- 3. holidays: yellow cells with a name; their date = the weekday missing from the grid ----------

yellow = cv2.inRange(cv2.cvtColor(img, cv2.COLOR_BGR2HSV), (20, 100, 100), (35, 255, 255))
yellow = cv2.morphologyEx(yellow, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))   # fill the letter holes
text_in_yellow = cv2.bitwise_and(text, yellow)

names = []          # (name, cx, cy)
for cx, cy, w, h, t in read_blobs(text_in_yellow, (35, 35)):
    if DATE_RE.search(t) or t.lower().startswith("break"):
        continue                                     # dated cell of the break week / the label
    name = " ".join(re.sub(r"[^A-Za-z\- ]", " ", t).split()).replace("- ", "-")
    if name:
        names.append((name, cx, cy))
        cv2.rectangle(img, (int(cx - w / 2), int(cy - h / 2)), (int(cx + w / 2), int(cy + h / 2)), (0, 0, 220), 2)

all_days = [first + timedelta(days=i) for i in range((last - first).days + 1)]
missing = [d for d in all_days if d.weekday() < 5 and d not in listed]

# x position of each weekday column, learned from the dates themselves
col_x = {w: np.median([cx for d, cx, cy in dates if d.weekday() == w]) for w in range(5)}

holiday_list = []
for name, cx, cy in sorted(names, key=lambda n: n[2]):                  # top to bottom
    w = min(col_x, key=lambda k: abs(col_x[k] - cx))                    # which weekday column
    d = next((m for m in missing if m.weekday() == w), None)            # earliest unused missing day in it
    if d is None:
        print(f"Could not place '{name}'")
        continue
    missing.remove(d)
    holiday_list.append((d, name))

holidays = []
not_allowed_dates = []
for i, (d, name) in enumerate(sorted(holiday_list), 1):
    holidays.append({"id": i, "name": name, "date": d.isoformat()})
    not_allowed_dates.append(d)


# ---------- 4. break: the Mon-Fri week of the row that has the "Break" label ----------

breaks = []
if break_cy is not None:
    row = [d for d, cx, cy in dates if abs(cy - break_cy) < 25]
    if row:
        start_date = row[0] - timedelta(days=row[0].weekday())
        end_date = start_date + timedelta(days=4)
        for k in range(5):
            not_allowed_dates.append(start_date + timedelta(days=k))
        breaks.append({"id": 1, "start_date": start_date.isoformat(), "end_date": end_date.isoformat()})

print(not_allowed_dates)
print(holidays)
print(breaks)


# ---------- 5. segments: 12 working days each, walking from the first day ----------

segments = []
day = first

for i in range(1, 7):
    working = []
    while len(working) < 12:
        if day.weekday() < 5 and day not in not_allowed_dates:
            working.append(day)
        day += timedelta(days=1)

    segment = {"id": i, "start_date": working[0].isoformat(), "end_date": working[-1].isoformat()}
    segments.append(segment)

print(segments)

calendar_data = {
    "semester_id": semester_id,
    "segments": segments,
    "holidays": holidays,
    "breaks": breaks
}

#cv2.imwrite(f"{output_dir}/debug.png", img)     # green = dates read, red = holiday names read

def generate_json():
    with open(f"{output_dir}/calendar.json", "w", encoding="utf-8") as file:
        json.dump(calendar_data, file, indent=4)


if __name__ == "__main__":
    generate_json()
