# iith-calendar-app

Converts IITH academic schedules (calendar PDF, timetable spreadsheets) into structured JSON, which can then be used to generate `.ics` files or feed a frontend.

- Course lists are extracted from the timetable spreadsheets.
- Timetable slots are hardcoded in a JSON file.
- The calendar part is a little messy. Right now you either enter the info manually into a script, or use a vibe-coded script that uses OpenCV to generate the JSON.

### Problems
- Courses whose timings aren't in `timetable_slots.json`.** Some slots are free text, such as `Wed (2.30 - 5.30)`, `X (Wed 4 - 7 pm)`, or per-segment splits like `Q(14) + D(56)`. These are kept as raw strings for now and not added to the ics output file.


*Not all the code is handwritten and I did use AI to help*
