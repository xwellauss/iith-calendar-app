from pathlib import Path
import json
from fastapi import FastAPI, HTTPException, Request, Form
from fastapi.staticfiles import StaticFiles
from fastapi.responses import Response, HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from .ics import generate_ics

app = FastAPI()

BASE_DIR = Path(__file__).resolve().parents[2]


app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")

SEMESTERS_DIR = BASE_DIR / "data/semesters"
templates = Jinja2Templates(directory=BASE_DIR / "templates")

def list_semester_ids() -> list[str]:
    return sorted(p.name for p in SEMESTERS_DIR.iterdir())

def load_json(semester_id: str, filename: str):
    file_path = SEMESTERS_DIR / semester_id / filename

    if not file_path.is_file():
        raise HTTPException(status_code=404, detail=f"{filename} not found for semester '{semester_id}'")

    with open(file_path, encoding="utf-8") as file:
        return json.load(file)


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    links = [
        {"label": "Semesters", "href": "/semesters"},
        {"label": "Timetable Template", "href": "/tt_template"},
    ]

    return templates.TemplateResponse(request=request, name="index.html", context={"links": links})

@app.get("/tt_template", response_class=HTMLResponse)
async def tt_template(request: Request):
    return templates.TemplateResponse(request=request, name="tt_template.html", context={})

@app.get("/semesters", response_class=HTMLResponse)
async def list_semesters(request: Request):
    semester_ids = list_semester_ids()

    return templates.TemplateResponse(request=request, name="semesters.html", context={"semester_ids": semester_ids})

@app.get("/semesters/{semester_id}", response_class=HTMLResponse)
async def semester(request: Request, semester_id: str):
    semester_dir = SEMESTERS_DIR / semester_id
    if not semester_dir.is_dir():
        raise HTTPException(status_code=404, detail=f"Semester '{semester_id}' not found")

    sub_links = [
        {
            "label": "Courses",
            "href": f"/semesters/{semester_id}/courses",
            "available": (semester_dir / "courses.json").is_file(),
        },
        {
            "label": "Calendar",
            "href": f"/semesters/{semester_id}/calendar",
            "available": (semester_dir / "calendar.json").is_file(),
        },
    ]
    return templates.TemplateResponse(request=request, name="semester.html", context={"semester_id": semester_id, "sub_links": sub_links})

@app.get("/semesters/{semester_id}/courses", response_class=HTMLResponse)
async def courses(request: Request, semester_id: str):
    courses_data = load_json(semester_id, "courses.json") 

    return templates.TemplateResponse(request=request, name="courses.html", context={"courses": courses_data})

@app.post("/semesters/{semester_id}/courses")
async def select_courses(semester_id: str, selected: list[str] = Form(default=[], alias="courses")):
    all_courses = load_json(semester_id, "courses.json")

    selected_courses = [course for course in all_courses if course["course_id"] in selected]

    ics_data = generate_ics(semester_id, selected_courses)

    return Response(content=ics_data, media_type="text/calendar", headers={"Content-Disposition": 'attachment; filename="timetable.ics"'})

@app.get("/semesters/{semester_id}/calendar", response_class=HTMLResponse)
async def calendar(request: Request, semester_id: str):
    calendar_data = load_json(semester_id, "calendar.json")

    return templates.TemplateResponse(request=request, name="calendar.html", context={"calendar": calendar_data})

@app.exception_handler(404)
async def not_found(request: Request, exc):
    return templates.TemplateResponse(request=request, name="404.html", status_code=404)
