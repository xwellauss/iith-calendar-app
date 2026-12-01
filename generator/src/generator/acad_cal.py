"""
Manual Calender Extractor

Seems to work, but too much manual labour.

"""

import json
from datetime import date, timedelta
from pathlib import Path

GENERATOR_DIR = Path(__file__).resolve().parents[2]

OUT_DIRS = [
    GENERATOR_DIR / "data" / "semesters",
    GENERATOR_DIR.parent / "backend" / "data" / "semesters"
]

def get_calendar(semester_id):
    not_allowed_dates = []

    holidays = []
    x = int(input("Enter no. of individual holidays: "))

    for i in range(1, x+1):
        print(f'Holiday {i}')

        name = input("Enter Name of Holiday: ")
        d = input("Enter Date (YYYY-MM-DD): ")
        d = date.fromisoformat(d)

        not_allowed_dates.append(d)

        holiday = {"id": i, "name": name, "date": d.isoformat()}
        holidays.append(holiday)


    breaks = []
    y = int(input("Enter no. of academic breaks"))

    for i in range(1, y+1):
        print(f'Break {i}')

        start_date = input("Start Date (YYYY-MM-DD): ")
        start_date = date.fromisoformat(start_date)

        end_date = input("End Date (YYYY-MM-DD): ")
        end_date = date.fromisoformat(end_date)

        diff = (end_date - start_date).days

        for k in range(diff + 1):
            d = start_date + timedelta(days=k)
            not_allowed_dates.append(d)

        b = {"id": i, "start_date": start_date.isoformat(), "end_date": end_date.isoformat()}
        breaks.append(b)

    print(not_allowed_dates)
    print(holidays)
    print(breaks)

    segments = []

    for i in range(1, 7):
        print(f"Segment {i}")

        start_date = input("Start Date (YYYY-MM-DD): ")
        start_date = date.fromisoformat(start_date)

        end_date = input("End Date (YYYY-MM-DD): ")
        end_date = date.fromisoformat(end_date)

        segment = {"id": i, "start_date": start_date.isoformat(), "end_date": end_date.isoformat()}
        segments.append(segment)

    print(segments)

    calendar_data = {
        "semester_id": semester_id,
        "segments": segments,
        "holidays": holidays,
        "breaks": breaks
    }

    return calendar_data

def generate_json(semester_id):
    calendar = get_calendar(semester_id)

    for d in OUT_DIRS:
        output_dir = Path(d / semester_id)
        output_dir.mkdir(parents=True, exist_ok=True)

        with open(f"{output_dir}/calendar.json", "w", encoding="utf-8") as file:
            json.dump(calendar, file, indent=4)


def main():
    semester_id = input("Enter Semester ID (YYYY-SM-EM): ")
    generate_json(semester_id)

if __name__ == "__main__":
    main()
