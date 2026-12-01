# generator

Generator for the JSON files.

There are mainly two scripts: `courses.py` and `acad_cal.py`.

`courses.py` extracts courses from xlsx course spreadsheets. Extracting the calendar is a little messy, either use `acad_cal.py` and manually enter the data or use `script3.py` which is a vibecoded script that uses OpenCV and extracts the calendar.

## Usage
```
uv sync

uv run python -m generator.courses
uv run python -m generator.acad_cal
uv run python -m generator.script3
```
