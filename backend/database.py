"""Database connection and table definitions."""
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

load_dotenv()

DATABASE_URL = os.environ["DATABASE_URL"]

engine = create_engine(DATABASE_URL, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# The database also enforces the important rules (CHECK / UNIQUE / FOREIGN KEY),
# so bad data cannot get in even if someone bypasses the API.
SCHEMA = """
CREATE TABLE IF NOT EXISTS departments (
    code VARCHAR(5)   PRIMARY KEY,           -- CSE, ECE, EEE, ME, CV
    name VARCHAR(100) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS courses (
    id              SERIAL PRIMARY KEY,
    code            VARCHAR(10)  NOT NULL UNIQUE,
    name            VARCHAR(150) NOT NULL,
    department_code VARCHAR(5)   NOT NULL REFERENCES departments(code),
    semester        INT NOT NULL CHECK (semester BETWEEN 1 AND 8),
    credits         INT NOT NULL CHECK (credits BETWEEN 1 AND 10)
);

CREATE TABLE IF NOT EXISTS students (
    id               SERIAL PRIMARY KEY,
    register_number  VARCHAR(12)  NOT NULL UNIQUE,
    name             VARCHAR(100) NOT NULL,
    gender           VARCHAR(10)  NOT NULL CHECK (gender IN ('Male', 'Female', 'Other')),
    date_of_birth    DATE NOT NULL,
    email            VARCHAR(255) NOT NULL UNIQUE,
    phone            VARCHAR(10)  NOT NULL,
    department_code  VARCHAR(5)   NOT NULL REFERENCES departments(code),
    section          VARCHAR(5)   NOT NULL,
    current_semester INT NOT NULL CHECK (current_semester BETWEEN 1 AND 8),
    enrollment_date  DATE NOT NULL,
    attendance       NUMERIC(5,2) NOT NULL CHECK (attendance BETWEEN 0 AND 100),
    status           VARCHAR(10)  NOT NULL CHECK (status IN ('active', 'graduated', 'left')),
    city             VARCHAR(100) NOT NULL,
    guardian_name    VARCHAR(100) NOT NULL,
    guardian_phone   VARCHAR(10)  NOT NULL,
    created_at       TIMESTAMP NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS marks (
    id         SERIAL PRIMARY KEY,
    student_id INT NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    course_id  INT NOT NULL REFERENCES courses(id)  ON DELETE CASCADE,
    internal   INT NOT NULL CHECK (internal BETWEEN 0 AND 40),
    external   INT NOT NULL CHECK (external BETWEEN 0 AND 60),
    UNIQUE (student_id, course_id)
);
"""


def create_tables():
    with SessionLocal() as session:
        session.execute(text(SCHEMA))
        session.commit()
