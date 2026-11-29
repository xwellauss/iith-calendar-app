"""
Course extractor from timetable spreadsheets

*Used Claude for the Regex stuff*

"""

import re
import json
import pandas as pd
from pathlib import Path

semester_id = input("Enter Semester ID (YYYY-SM-EM): ")

input_dir = f"docs/{semester_id}"

output_dir = Path(f'semesters/{semester_id}')
output_dir.mkdir(parents=True, exist_ok=True)

tt_list = [
    "common_courses_tt.xlsx",
]

SECTION_RE = re.compile(r"\(\s*(?:section|batch|sec)\s*(\d+)\s*\)", re.I)

def clean_segment(value):
    m = re.fullmatch(r"(\d)\s*-?\s*(\d)(?:\.0)?", str(value).strip())
    return f"{m.group(1)}-{m.group(2)}" if m else None

courses = []

"""
{
    "code": "CS1010",
    "name": "Discreet Math for CS",
    "slot": "A",
    "segment": "1-6",
    "room": "...",
    "instructors": [],
    "section": "A",
    "batches": [],
    "type": "theory/lab"
}
"""

for tt in tt_list:
    file_path = f"{input_dir}/{tt}"
    df = pd.read_excel(file_path)
    df.columns = [str(c).strip() for c in df.columns]

    for _, row in df.iterrows():
        raw_code = str(row["CourseCode"]).strip()

        if not re.match(r"^[A-Z]{2}\s?\d{3,4}", raw_code):
            continue

        raw_name = str(row["CourseName"]).strip()

        m = SECTION_RE.search(raw_code) or SECTION_RE.search(raw_name)
        section = m.group(1) if m else None

        is_lab = re.search(r"\blab(oratory)?\b", raw_code + " " + raw_name, re.I)

        code = re.sub(r"\(.*?\)|\s+Lab$", "", raw_code).replace(" ", "")
        name = " ".join(SECTION_RE.sub("", raw_name).split())

        segment = clean_segment(row["Segment"])

        slot = str(row["Slot"]).strip()

        instructors = str(row["Instructor"]).strip()

        classroom = str(row["Classroom"]).strip()

        core_for = str(row["CoreFor"]).strip()

        batches = [b.strip() for b in re.split(r"[,;]", core_for) if b.strip()]

        course = {
            "code": code,
            "name": name,
            "section": section,
            "slot": slot,
            "segment": segment,
            "classroom": classroom,
            "instructors": instructors,
            "type": "lab" if is_lab else "theory",
            "batches": batches,
        }

        courses.append(course)

with open(f"{output_dir}/courses.json", "w", encoding="utf-8") as file:
    json.dump(courses, file, indent=4)
