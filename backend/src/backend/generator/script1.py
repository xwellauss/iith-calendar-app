"""
AI Generated
"""

import json
from datetime import date
from pathlib import Path
import urllib.request
import pymupdf

"""

semester_id = input("Enter Semester ID (YYYY-SM-EM): ")

output_dir = Path(f'semesters/{semester_id}')
output_dir.mkdir(parents=True, exist_ok=True)

segments = []

for i in range(1, 7):
    print(f"Segment {i}")

    start_date = input("Start Date (YYYY-MM-DD): ")
    start_date = date.fromisoformat(start_date)

    end_date = input("End Date (YYYY-MM-DD): ")
    end_date = date.fromisoformat(end_date)

    segment = {"id": i, "start_date": start_date.isoformat(), "end_date": end_date.isoformat()}
    segments.append(segment)

holidays = []
x = int(input("Enter no. of individual holidays: "))

for i in range(1, x+1):
    print(f'Holiday {i}')

    name = input("Enter Name of Holiday: ")
    d = input("Enter Date (YYYY-MM-DD): ")
    d = date.fromisoformat(d)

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

    b = {"id": i, "start_date": start_date.isoformat(), "end_date": end_date.isoformat()}
    breaks.append(b)

print(segments)
print(holidays)
print(breaks)

calender_data = {
    "semester_id": semester_id,
    "segments": segments,
    "holidays": holidays,
    "breaks": breaks
}

with open(f"{output_dir}/calender.json", "w", encoding="utf-8") as file:
    json.dump(calender_data, file, indent=4)
"""


pdf_path = "docs/2026-jul-nov/calendar.pdf"

doc = pymupdf.open(pdf_path)

pdf_text = ""

for i, page in enumerate(doc):
    pdf_text += f"\n--- PAGE {i + 1} ---\n"
    pdf_text += page.get_text("text", sort=True)

doc.close()

prompt = f"""
Extract the academic calendar information from the
following PDF text.

Return ONLY valid JSON in exactly this structure:

{{
    "semester_id": "2026-27-jul-nov",
    "segments": [
        {{
            "id": 1,
            "start_date": "YYYY-MM-DD",
            "end_date": "YYYY-MM-DD"
        }}
    ],
    "holidays": [
        {{
            "id": 1,
            "name": "Holiday name",
            "date": "YYYY-MM-DD"
        }}
    ],
    "breaks": [
        {{
            "id": 1,
            "start_date": "YYYY-MM-DD",
            "end_date": "YYYY-MM-DD"
        }}
    ]
}}

IMPORTANT INSTRUCTIONS FOR SEGMENT EXTRACTION:

The academic calendar contains six individual segments.

Page 1 describes them in combined pairs:
- 1-2
- 3-4
- 5-6

These are combined periods, NOT individual segments.

Use the Schedule table on page 2 to determine
the individual start and end dates.

The horizontal table divisions and segment labels
identify the boundaries of each individual segment.

For each segment:
- Start date = first date listed inside its section.
- End date = last date listed inside its section.
- Do not divide a combined period equally.
- Do not infer boundaries using arithmetic.
- Do not include dates belonging to another segment.
- Preserve breaks separately from segment ranges.

If the table structure cannot be determined from
the supplied content, report the ambiguity rather
than guessing.

Rules:
1. Extract all six individual segments.
2. Extract individual holidays and their dates.
3. Extract academic breaks and their complete date ranges.
4. Use ISO date format: YYYY-MM-DD.
5. The calendar is for July-November 2026.
   Dates without an explicit year belong to 2026.
6. Assign sequential integer IDs starting from 1
   within each array.
7. Do not invent dates or information.
8. Do not include any additional JSON fields.
9. If a date or range is ambiguous, do not guess.
   Explain the ambiguity separately instead of inventing
   a value.

PDF CONTENT:

{pdf_text}
"""

payload = {
    "model": "qwen3.5:4b",
    "messages": [
        {
            "role": "user",
            "content": prompt
        }
    ],
    "format": "json",
    "stream": True,
    "options": {
        "temperature": 0
    }
}


request = urllib.request.Request(
    "http://localhost:11434/api/chat",
    data=json.dumps(payload).encode("utf-8"),
    headers={"Content-Type": "application/json"}
)

print("\n--- Qwen output ---\n")

response_content = ""

with urllib.request.urlopen(request) as response:
    for line in response:
        if not line.strip():
            continue

        chunk = json.loads(line)

        message = chunk.get("message", {})

        # Display thinking, if provided separately
        thinking = message.get("thinking", "")
        if thinking:
            print(thinking, end="", flush=True)

        # Display generated response
        content = message.get("content", "")
        if content:
            print(content, end="", flush=True)
            response_content += content

print("\n\n--- Generation complete ---")
calendar_data = json.loads(response_content)
# calendar_data = json.loads(result["message"]["content"])

semester_id = calendar_data["semester_id"]

output_dir = Path("semesters") / semester_id
output_dir.mkdir(parents=True, exist_ok=True)

output_path = output_dir / "calendar.json"

def generate_json():
    with open(f"{output_dir}/calendar.json", "w", encoding="utf-8") as file:
        json.dump(calendar_data, file, indent=4)


if __name__ == "__main__":
    generate_json()
