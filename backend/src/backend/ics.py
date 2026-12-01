import json
from icalendar import Calendar, Event
from datetime import datetime, date, time, timedelta, timezone
from zoneinfo import ZoneInfo
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

def generate_ics(semester_id, selected_courses):
    with open(DATA_DIR / "timetable_slots.json", "r", encoding="utf-8") as f:
        tt_template = json.load(f)

    with open(DATA_DIR / "semesters" / semester_id / "calendar.json", "r", encoding="utf-8") as f:
        acad_cal = json.load(f)

    cal = Calendar()
    cal.add("prodid", "-//IITH Calendar Generator//EN")
    cal.add("version", "2.0")

    tz = ZoneInfo(tt_template["timezone"])

    holidays = {date.fromisoformat(h["date"]) for h in acad_cal["holidays"]}

    breaks = [(date.fromisoformat(b["start_date"]), date.fromisoformat(b["end_date"])) for b in acad_cal["breaks"]]

    weekdays = {"Monday": 0, "Tuesday": 1, "Wednesday": 2, "Thursday": 3, "Friday": 4}


    for course in selected_courses:
        if course["slot"] not in tt_template["slots"]:
            print(f"Skipping unsupported slot: {course["slot"]} for {course["course_id"]} - {course["name"]}")
            continue

        start_seg = int(course["segment"][0])
        end_seg = int(course["segment"][2])

        for segment in acad_cal["segments"]:
            if not(start_seg <= segment["id"] <= end_seg):
                continue

            start_date = date.fromisoformat(segment["start_date"])
            end_date = date.fromisoformat(segment["end_date"])

            for slot in tt_template["slots"][course["slot"]]:
                weekday = weekdays[slot["day"]]

                current = start_date

                while current <= end_date:
                    if current.weekday() == weekday:
                        if current not in holidays and not any(start <= current <= end for start, end in breaks):
                            event = Event()
                            event.add("summary", f"{course["code"]} - {course["name"]}")
                            event.add("location", f"{course["classroom"]}")
                            event.add("dtstart", datetime.combine(current, time.fromisoformat(slot["start"]), tz))
                            event.add("dtend", datetime.combine(current, time.fromisoformat(slot["end"]), tz))
                            event.add("uid", f"{course["course_id"]}-{current}@iith")
                            event.add("dtstamp", datetime.now(timezone.utc))
                            cal.add_component(event)

                    current += timedelta(days=1)

        slot = course["slot"]

    return cal.to_ical().decode()
