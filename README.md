# 🎓 Engineering Student Management System

A full-stack, containerised web application for managing students, curriculum and
semester-wise results in an engineering college. It covers five departments
(CSE, ECE, EEE, Mechanical, Civil) with an 8-semester curriculum, computes
**SGPA / CGPA on a 10-point scale**, and highlights students who need attention.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy-2.x-D71F00)
![Nginx](https://img.shields.io/badge/Nginx-009639?logo=nginx&logoColor=white)
![Docker](https://img.shields.io/badge/Docker_Compose-2496ED?logo=docker&logoColor=white)

![Dashboard](docs/screenshots/dashboard.png)

---

## ✨ Features

| Module | What it does |
|---|---|
| **Dashboard** | Totals, average attendance & CGPA, department overview, top performers, students with low attendance or backlogs, active students per semester |
| **Students** | Register, edit, delete; search and filter by department, semester and status; profile view with full semester-wise result |
| **Marks entry** | Choose student + semester, enter internal (/40) and external (/60) marks, live total & grade preview, SGPA/CGPA recalculated on save |
| **Courses** | Curriculum per department and semester; add or remove courses |
| **Validation** | Every rule checked in the browser for instant feedback *and* in the API so bad data can never be saved |

The database is seeded on first start with **5 departments, 200 courses and 18 sample students** with marks, so the app is ready to demo immediately.

## 🖼️ Screenshots

| Students | Marks entry |
|---|---|
| ![Students](docs/screenshots/students.png) | ![Marks entry](docs/screenshots/marks.png) |

| Courses |
|---|
| ![Courses](docs/screenshots/courses.png) |

## 🏗️ Architecture

```mermaid
flowchart LR
    B[Browser] -->|:8090| F[frontend<br/>Nginx]
    F -->|/ → index.html| B
    F -->|/api/* proxy| A[api<br/>FastAPI :8000]
    A --> D[(db<br/>PostgreSQL 16)]
    AD[adminer :8091] --> D
```

- **4 containers** on a private Docker network, orchestrated with Docker Compose.
- **Health-checked startup order:** `db` healthy → `api` healthy → `frontend` starts.
- **Nginx reverse proxy** serves the UI and forwards `/api/*` to the backend, so the browser talks to a single origin (no CORS setup needed).
- **Named volume** keeps database data across restarts.
- **Secrets** come from a `.env` file that is git-ignored; `.env_example` documents the variables.

## 🚀 Getting started

**Prerequisite:** [Docker Desktop](https://www.docker.com/products/docker-desktop/)

```bash
git clone https://github.com/yamunah96/engineering-student-management-system.git
cd engineering-student-management-system
cp .env_example .env          # set your own database password inside .env
docker compose up -d --build
```

| URL | Service |
|---|---|
| http://localhost:8090 | Web app |
| http://localhost:5001/docs | Interactive API docs (Swagger UI) |
| http://localhost:8091 | Adminer – database browser (server: `db`) |

Reset to fresh sample data: `docker compose down -v && docker compose up -d --build`

## ✅ Validation rules

| Field | Rule |
|---|---|
| Register number | Format `YY + DEPT + 3 digits` (e.g. `23CSE014`); year must match enrollment year, department must match; unique |
| Date of birth | In the past; student must be **16–30 years old** on the enrollment date |
| Enrollment date | Not in the future; not before 2010 |
| Current semester | 1–8 and not beyond the semesters elapsed since enrollment (one every 6 months) |
| Status | `active` / `graduated` / `left`; only a semester-8 student can graduate |
| Name, city, guardian | Letters, spaces, dots and apostrophes only |
| Email | Valid format, unique, stored in lowercase |
| Mobile numbers | 10-digit Indian mobile starting 6–9 (`+91`/spaces accepted and normalised); guardian's must differ from student's |
| Attendance | 0–100 % |
| Marks | Internal 0–40, external 0–60; course must belong to the student's department and a semester already reached; no marks for students who have left |
| Courses | Code like `CSE306` starting with the department code; unique; a course with recorded marks cannot be deleted |
| Updates | Department cannot change, and semester cannot move back, once marks exist |

Key rules are enforced a third time in PostgreSQL with `CHECK`, `UNIQUE` and `FOREIGN KEY` constraints.

## 📊 Grading scheme

A course is passed only when **external ≥ 21 (35 %)** and **total ≥ 40**.

| Total marks | ≥ 90 | ≥ 80 | ≥ 70 | ≥ 60 | ≥ 55 | ≥ 50 | ≥ 40 | otherwise |
|---|---|---|---|---|---|---|---|---|
| Grade | O | A+ | A | B+ | B | C | P | F |
| Grade point | 10 | 9 | 8 | 7 | 6 | 5 | 4 | 0 |

```
SGPA = Σ (course credits × grade point) / Σ course credits      — one semester
CGPA = same formula across all semesters
```

## 🔌 REST API

Full interactive documentation is generated automatically at `/docs`.

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/dashboard` | All dashboard figures |
| `GET` | `/departments` · `/grading` | Reference data |
| `GET` `POST` | `/students` | List (filters: `search`, `department`, `semester`, `status`) · register |
| `GET` `PUT` `DELETE` | `/students/{id}` | Read · update · delete |
| `GET` | `/students/{id}/results` | Semester-wise marks, SGPA, CGPA, credits, backlogs |
| `PUT` | `/students/{id}/marks` | Add or update marks for several courses at once |
| `DELETE` | `/students/{id}/marks/{course_id}` | Clear one course's marks |
| `GET` `POST` | `/courses` | List (filters: `department`, `semester`) · add |
| `DELETE` | `/courses/{id}` | Remove a course that has no marks |
| `GET` | `/health` | Liveness + database connectivity (used by Docker health check) |

## 🗄️ Database design

```mermaid
erDiagram
    DEPARTMENTS ||--o{ COURSES : offers
    DEPARTMENTS ||--o{ STUDENTS : enrolls
    STUDENTS ||--o{ MARKS : scores
    COURSES ||--o{ MARKS : graded_in
    DEPARTMENTS {
        varchar code PK
        varchar name
    }
    COURSES {
        int id PK
        varchar code UK
        varchar department_code FK
        int semester
        int credits
    }
    STUDENTS {
        int id PK
        varchar register_number UK
        varchar email UK
        varchar department_code FK
        int current_semester
        numeric attendance
        varchar status
    }
    MARKS {
        int id PK
        int student_id FK
        int course_id FK
        int internal
        int external
    }
```

## 📁 Project structure

```
├── backend/
│   ├── main.py          # API routes, dashboard and result calculations
│   ├── schemas.py       # Pydantic models with all validation rules
│   ├── database.py      # DB connection and table definitions
│   ├── grading.py       # Grade scale, pass rule, SGPA/CGPA
│   ├── seed.py          # Departments, curriculum and sample students
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── index.html       # Single-page UI (HTML, CSS, vanilla JavaScript)
│   ├── nginx.conf       # Static hosting + /api reverse proxy
│   └── Dockerfile
├── docs/screenshots/
├── compose.yaml
└── .env_example
```

## 🧠 Concepts demonstrated

- **REST API design** with FastAPI: resource-based routes, correct status codes (`201`, `404`, `409`, `422`), query-parameter filtering
- **Data validation** with Pydantic v2: field and cross-field validators, normalisation of input (phone, email, register number)
- **Relational modelling** in PostgreSQL: primary/foreign keys, unique and check constraints, cascading deletes, upserts (`ON CONFLICT`)
- **Parameterised SQL** with SQLAlchemy `text()` to prevent SQL injection
- **Containerisation**: Dockerfiles, multi-service Compose, health checks, dependency ordering, named volumes, private networks
- **Reverse proxy** with Nginx for a single-origin frontend + API
- **Frontend without frameworks**: `fetch` API, dynamic rendering, client-side validation, XSS-safe output escaping
- **Configuration & secrets** via environment variables and a git-ignored `.env`

## 🔭 Possible improvements

- Login with roles (admin, faculty, student) using JWT
- Automated tests with `pytest` and a CI pipeline on GitHub Actions
- Database migrations with Alembic
- Export results as PDF / CSV, and pagination for large student lists

## 📄 License

Released under the [MIT License](LICENSE).
