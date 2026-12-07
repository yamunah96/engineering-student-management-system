"""Student Management System for an engineering college - REST API (FastAPI + PostgreSQL)."""
import os
from contextlib import asynccontextmanager
from decimal import Decimal

from fastapi import FastAPI, HTTPException
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from database import SessionLocal, create_tables
from grading import MIN_EXTERNAL, MIN_TOTAL, gpa, grade_for
from schemas import Course, MarkEntry, Student
from seed import seed

APP_NAME = os.environ.get("APP_NAME", "Engineering College Student Management System")
LOW_ATTENDANCE = 75  # below this a student is not eligible for exams (common rule)


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_tables()
    seed()
    yield


app = FastAPI(title=APP_NAME, lifespan=lifespan)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def field_error(field: str, msg: str, status: int = 422) -> HTTPException:
    """Same shape as Pydantic's errors, so the frontend shows it under the right input."""
    return HTTPException(status, detail=[{"loc": ["body", field], "msg": msg, "type": "value_error"}])


def to_dict(row) -> dict:
    return {k: float(v) if isinstance(v, Decimal) else v for k, v in row._mapping.items()}


def duplicate_error(e: IntegrityError) -> HTTPException:
    msg = str(e.orig)
    if "register_number" in msg:
        return field_error("register_number", "this register number already exists", 409)
    if "email" in msg:
        return field_error("email", "this email is already registered", 409)
    if "courses_code" in msg:
        return field_error("code", "this course code already exists", 409)
    return HTTPException(400, "Invalid data")


STUDENT_SELECT = """
    SELECT s.*, d.name AS department_name
    FROM students s JOIN departments d ON d.code = s.department_code
"""


def get_student(session, student_id: int) -> dict:
    row = session.execute(text(STUDENT_SELECT + " WHERE s.id = :id"), {"id": student_id}).fetchone()
    if row is None:
        raise HTTPException(404, "Student not found")
    return to_dict(row)


def results_for(session, student_ids: list[int]) -> dict[int, dict]:
    """Semester-wise marks, SGPA, CGPA and backlogs for the given students."""
    out = {sid: {"semesters": {}, "all": []} for sid in student_ids}
    if not student_ids:
        return out
    rows = session.execute(
        text("SELECT m.student_id, c.id AS course_id, c.code, c.name, c.semester, c.credits, "
             "m.internal, m.external FROM marks m JOIN courses c ON c.id = m.course_id "
             "WHERE m.student_id = ANY(:ids) ORDER BY c.semester, c.code"),
        {"ids": student_ids},
    ).fetchall()
    for r in rows:
        letter, point = grade_for(r.internal, r.external)
        course = {"course_id": r.course_id, "code": r.code, "name": r.name, "credits": r.credits,
                  "internal": r.internal, "external": r.external, "total": r.internal + r.external,
                  "grade": letter, "grade_point": point}
        out[r.student_id]["semesters"].setdefault(r.semester, []).append(course)
        out[r.student_id]["all"].append(course)

    summary = {}
    for sid, data in out.items():
        semesters = [{
            "semester": sem,
            "courses": courses,
            "credits": sum(c["credits"] for c in courses),
            "credits_earned": sum(c["credits"] for c in courses if c["grade"] != "F"),
            "sgpa": gpa(courses),
            "backlogs": sum(1 for c in courses if c["grade"] == "F"),
        } for sem, courses in sorted(data["semesters"].items())]
        summary[sid] = {
            "semesters": semesters,
            "cgpa": gpa(data["all"]),
            "credits_earned": sum(s["credits_earned"] for s in semesters),
            "backlogs": sum(s["backlogs"] for s in semesters),
        }
    return summary


# ---------------------------------------------------------------------------
# Health + reference data
# ---------------------------------------------------------------------------
@app.get("/health")
def health_check():
    try:
        with SessionLocal() as session:
            session.execute(text("SELECT 1"))
        return {"status": "ok"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/departments")
def list_departments():
    with SessionLocal() as session:
        rows = session.execute(text(
            "SELECT d.code, d.name, "
            "(SELECT COUNT(*) FROM students s WHERE s.department_code = d.code) AS students, "
            "(SELECT COUNT(*) FROM courses c WHERE c.department_code = d.code) AS courses "
            "FROM departments d ORDER BY d.code")).fetchall()
        return [to_dict(r) for r in rows]


@app.get("/grading")
def grading_rules():
    return {
        "internal_max": 40, "external_max": 60,
        "min_external": MIN_EXTERNAL, "min_total": MIN_TOTAL,
        "scale": [{"min": 90, "grade": "O", "point": 10}, {"min": 80, "grade": "A+", "point": 9},
                  {"min": 70, "grade": "A", "point": 8}, {"min": 60, "grade": "B+", "point": 7},
                  {"min": 55, "grade": "B", "point": 6}, {"min": 50, "grade": "C", "point": 5},
                  {"min": 40, "grade": "P", "point": 4}],
    }


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
@app.get("/dashboard")
def dashboard():
    with SessionLocal() as session:
        students = [to_dict(r) for r in session.execute(text(STUDENT_SELECT + " ORDER BY s.register_number"))]
        departments = [to_dict(r) for r in session.execute(text("SELECT code, name FROM departments ORDER BY code"))]
        course_count = session.execute(text("SELECT COUNT(*) FROM courses")).scalar_one()
        results = results_for(session, [s["id"] for s in students])

    for s in students:
        s["cgpa"] = results[s["id"]]["cgpa"]
        s["backlogs"] = results[s["id"]]["backlogs"]

    def avg(values):
        values = [v for v in values if v is not None]
        return round(sum(values) / len(values), 2) if values else None

    active = [s for s in students if s["status"] == "active"]
    at_risk = [s for s in active if s["attendance"] < LOW_ATTENDANCE or s["backlogs"] > 0]
    ranked = sorted((s for s in students if s["cgpa"] is not None), key=lambda s: s["cgpa"], reverse=True)
    brief = lambda s: {k: s[k] for k in ("id", "register_number", "name", "department_code",
                                          "current_semester", "attendance", "cgpa", "backlogs", "status")}

    return {
        "totals": {
            "students": len(students),
            "active": len(active),
            "graduated": sum(s["status"] == "graduated" for s in students),
            "left": sum(s["status"] == "left" for s in students),
            "departments": len(departments),
            "courses": course_count,
            "avg_attendance": avg([s["attendance"] for s in active]),
            "avg_cgpa": avg([s["cgpa"] for s in students]),
            "low_attendance": sum(s["attendance"] < LOW_ATTENDANCE for s in active),
            "with_backlogs": sum(s["backlogs"] > 0 for s in active),
        },
        "departments": [{
            **d,
            "students": len(ds := [s for s in students if s["department_code"] == d["code"]]),
            "active": sum(s["status"] == "active" for s in ds),
            "avg_attendance": avg([s["attendance"] for s in ds if s["status"] == "active"]),
            "avg_cgpa": avg([s["cgpa"] for s in ds]),
            "backlogs": sum(s["backlogs"] for s in ds),
        } for d in departments],
        "semesters": [{"semester": n, "students": sum(s["current_semester"] == n for s in active)}
                      for n in range(1, 9)],
        "top_performers": [brief(s) for s in ranked[:5]],
        "at_risk": [brief(s) for s in sorted(at_risk, key=lambda s: s["attendance"])],
        "low_attendance_limit": LOW_ATTENDANCE,
    }


# ---------------------------------------------------------------------------
# Students
# ---------------------------------------------------------------------------
STUDENT_FIELDS = list(Student.model_fields)
INSERT_STUDENT = (f"INSERT INTO students ({', '.join(STUDENT_FIELDS)}) "
                  f"VALUES ({', '.join(':' + f for f in STUDENT_FIELDS)}) RETURNING id")
UPDATE_STUDENT = f"UPDATE students SET {', '.join(f'{f} = :{f}' for f in STUDENT_FIELDS)} WHERE id = :id"


@app.get("/students")
def list_students(search: str | None = None, department: str | None = None,
                  status: str | None = None, semester: int | None = None):
    sql, params = STUDENT_SELECT + " WHERE 1=1", {}
    if search:
        sql += (" AND (s.name ILIKE :q OR s.register_number ILIKE :q OR s.email ILIKE :q "
                "OR s.city ILIKE :q OR s.phone ILIKE :q)")
        params["q"] = f"%{search.strip()}%"
    if department:
        sql += " AND s.department_code = :dept"
        params["dept"] = department
    if status:
        sql += " AND s.status = :status"
        params["status"] = status
    if semester:
        sql += " AND s.current_semester = :sem"
        params["sem"] = semester
    with SessionLocal() as session:
        students = [to_dict(r) for r in session.execute(text(sql + " ORDER BY s.register_number"), params)]
        results = results_for(session, [s["id"] for s in students])
    for s in students:
        s["cgpa"] = results[s["id"]]["cgpa"]
        s["backlogs"] = results[s["id"]]["backlogs"]
    return students


@app.get("/students/{student_id}")
def read_student(student_id: int):
    with SessionLocal() as session:
        return get_student(session, student_id)


@app.post("/students", status_code=201)
def create_student(student: Student):
    try:
        with SessionLocal() as session:
            sid = session.execute(text(INSERT_STUDENT), student.model_dump()).scalar_one()
            session.commit()
            return get_student(session, sid)
    except IntegrityError as e:
        raise duplicate_error(e)


@app.put("/students/{student_id}")
def update_student(student_id: int, student: Student):
    try:
        with SessionLocal() as session:
            current = get_student(session, student_id)
            marked = session.execute(
                text("SELECT MAX(c.semester) FROM marks m JOIN courses c ON c.id = m.course_id "
                     "WHERE m.student_id = :id"), {"id": student_id}).scalar()
            if marked and student.department_code != current["department_code"]:
                raise field_error("department_code", "cannot change department: marks already recorded")
            if marked and student.current_semester < marked:
                raise field_error("current_semester", f"marks exist up to semester {marked}; cannot move below it")
            session.execute(text(UPDATE_STUDENT), {**student.model_dump(), "id": student_id})
            session.commit()
            return get_student(session, student_id)
    except IntegrityError as e:
        raise duplicate_error(e)


@app.delete("/students/{student_id}")
def delete_student(student_id: int):
    with SessionLocal() as session:
        result = session.execute(text("DELETE FROM students WHERE id = :id"), {"id": student_id})
        session.commit()
    if result.rowcount == 0:
        raise HTTPException(404, "Student not found")
    return {"message": f"Student {student_id} deleted"}


# ---------------------------------------------------------------------------
# Marks + results
# ---------------------------------------------------------------------------
@app.get("/students/{student_id}/results")
def get_results(student_id: int):
    with SessionLocal() as session:
        student = get_student(session, student_id)
        result = results_for(session, [student_id])[student_id]
    return {"student": student, **result}


@app.put("/students/{student_id}/marks")
def save_marks(student_id: int, entries: list[MarkEntry]):
    """Add or update marks for one or more courses."""
    if not entries:
        raise HTTPException(422, "No marks to save")
    if len({e.course_id for e in entries}) != len(entries):
        raise HTTPException(422, "The same course appears more than once")
    with SessionLocal() as session:
        student = get_student(session, student_id)
        if student["status"] == "left":
            raise HTTPException(422, "Cannot enter marks for a student who has left the college")
        for e in entries:
            course = session.execute(text("SELECT * FROM courses WHERE id = :id"), {"id": e.course_id}).fetchone()
            if course is None:
                raise HTTPException(404, f"Course {e.course_id} not found")
            if course.department_code != student["department_code"]:
                raise HTTPException(422, f"{course.code} is not a {student['department_code']} course")
            if course.semester > student["current_semester"]:
                raise HTTPException(422, f"{course.code} is a semester {course.semester} course; "
                                         f"student is only in semester {student['current_semester']}")
            session.execute(
                text("INSERT INTO marks (student_id, course_id, internal, external) "
                     "VALUES (:sid, :cid, :internal, :external) "
                     "ON CONFLICT (student_id, course_id) "
                     "DO UPDATE SET internal = EXCLUDED.internal, external = EXCLUDED.external"),
                {"sid": student_id, "cid": e.course_id, "internal": e.internal, "external": e.external},
            )
        session.commit()
    return get_results(student_id)


@app.delete("/students/{student_id}/marks/{course_id}")
def delete_mark(student_id: int, course_id: int):
    with SessionLocal() as session:
        result = session.execute(
            text("DELETE FROM marks WHERE student_id = :sid AND course_id = :cid"),
            {"sid": student_id, "cid": course_id})
        session.commit()
    if result.rowcount == 0:
        raise HTTPException(404, "Mark not found")
    return {"message": "Mark deleted"}


# ---------------------------------------------------------------------------
# Courses
# ---------------------------------------------------------------------------
@app.get("/courses")
def list_courses(department: str | None = None, semester: int | None = None):
    sql, params = "SELECT * FROM courses WHERE 1=1", {}
    if department:
        sql += " AND department_code = :dept"
        params["dept"] = department
    if semester:
        sql += " AND semester = :sem"
        params["sem"] = semester
    with SessionLocal() as session:
        return [to_dict(r) for r in session.execute(text(sql + " ORDER BY semester, code"), params)]


@app.post("/courses", status_code=201)
def create_course(course: Course):
    try:
        with SessionLocal() as session:
            row = session.execute(
                text("INSERT INTO courses (code, name, department_code, semester, credits) "
                     "VALUES (:code, :name, :department_code, :semester, :credits) RETURNING *"),
                course.model_dump()).fetchone()
            session.commit()
            return to_dict(row)
    except IntegrityError as e:
        raise duplicate_error(e)


@app.delete("/courses/{course_id}")
def delete_course(course_id: int):
    with SessionLocal() as session:
        used = session.execute(text("SELECT COUNT(*) FROM marks WHERE course_id = :id"), {"id": course_id}).scalar_one()
        if used:
            raise HTTPException(409, f"Cannot delete: marks are recorded for {used} student(s) in this course")
        result = session.execute(text("DELETE FROM courses WHERE id = :id"), {"id": course_id})
        session.commit()
    if result.rowcount == 0:
        raise HTTPException(404, "Course not found")
    return {"message": f"Course {course_id} deleted"}
