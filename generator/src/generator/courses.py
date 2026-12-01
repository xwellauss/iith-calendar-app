"""
Course extractor from timetable spreadsheets

*Used Claude for the Regex stuff*

{
    "course_id": CS1010
    "code": "CS1010",
    "name": "Discreet Math for CS",
    "slot": "A",
    "segment": "1-6",
    "classroom": "...",
    "instructors": [],
    "section": "A",
    "batches": [],
    "type": "theory/lab"
}
"""

import re
import json
import pandas as pd
from pathlib import Path

GENERATOR_DIR = Path(__file__).resolve().parents[2]

OUT_DIRS = [
    GENERATOR_DIR / "data" / "semesters",
    GENERATOR_DIR.parent / "backend" / "data" / "semesters"
]

TT_LIST = [
    "common_courses_tt.xlsx",
]

SECTION_RE = re.compile(r"\(\s*(?:section|batch|sec)\s*(\d+)\s*\)", re.I)

def clean_segment(value):
    m = re.fullmatch(r"(\d)\s*-?\s*(\d)(?:\.0)?", str(value).strip())
    return f"{m.group(1)}-{m.group(2)}" if m else None


def get_courses(semester_id):
    input_dir_path = f"docs/{semester_id}"
    input_dir = Path(input_dir_path)

    if not input_dir.is_dir():
        print(f"Error: {input_dir_path} does not exist")
        exit()

    courses = []
    seen_ids = set()

    for tt in TT_LIST:
        file_path = f"{input_dir_path}/{tt}"
        df = pd.read_excel(file_path, dtype=str).fillna("")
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

            course_id = code.replace("/", "-")
            if is_lab:
                course_id += "-lab"
            if section:
                course_id += f"-s{section}"

            if course_id in seen_ids:
                print(f"Warning: duplicate id {course_id}")

            seen_ids.add(course_id)

            course = {
                "course_id": course_id,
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

    return courses


def generate_json(semester_id):
    courses = get_courses(semester_id)

    for d in OUT_DIRS:
        output_dir = Path(d / semester_id)
        output_dir.mkdir(parents=True, exist_ok=True)

        with open(f"{output_dir}/courses.json", "w", encoding="utf-8") as file:
            json.dump(courses, file, indent=4)
        
        print(f"Wrote {len(courses)} courses to {output_dir}/courses.json")


def main():
    semester_id = input("Enter Semester ID (YYYY-SM-EM): ") 
    generate_json(semester_id)


if __name__ == "__main__":
    main()
