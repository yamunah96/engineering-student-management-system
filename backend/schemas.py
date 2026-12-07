"""Request models + all validation rules.

Pydantic validates fields in the order they are declared, so a validator can
look at fields declared *above* it through `info.data`. That is how the
cross-field rules work (e.g. register number must match department + year).
"""
import re
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationInfo, field_validator

DEPARTMENTS = {
    "CSE": "Computer Science and Engineering",
    "ECE": "Electronics and Communication Engineering",
    "EEE": "Electrical and Electronics Engineering",
    "ME": "Mechanical Engineering",
    "CV": "Civil Engineering",
}

EARLIEST_ENROLLMENT = date(2010, 1, 1)
MIN_AGE_AT_ENROLLMENT = 16
MAX_AGE_AT_ENROLLMENT = 30

REGISTER_RE = re.compile(r"^(\d{2})(CSE|ECE|EEE|ME|CV)(\d{3})$")
NAME_RE = re.compile(r"^[A-Za-z][A-Za-z .']*$")
EMAIL_RE = re.compile(r"^[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}$")
PHONE_RE = re.compile(r"^[6-9]\d{9}$")
COURSE_CODE_RE = re.compile(r"^[A-Z]{2,4}\d{3}$")


def age_on(born: date, on: date) -> int:
    return on.year - born.year - ((on.month, on.day) < (born.month, born.day))


def max_semester_for(enrolled: date, today: date | None = None) -> int:
    """A new semester starts every 6 months after enrollment."""
    today = today or date.today()
    months = (today.year - enrolled.year) * 12 + (today.month - enrolled.month)
    return max(1, min(8, months // 6 + 1))


def clean_phone(value: str) -> str:
    digits = re.sub(r"[\s-]", "", value)
    if digits.startswith("+91"):
        digits = digits[3:]
    elif digits.startswith("0") and len(digits) == 11:
        digits = digits[1:]
    if not PHONE_RE.match(digits):
        raise ValueError("must be a valid 10-digit Indian mobile number starting with 6-9")
    return digits


def clean_name(value: str, label: str = "name") -> str:
    value = re.sub(r"\s+", " ", value)
    if not NAME_RE.match(value):
        raise ValueError(f"{label} can contain only letters, spaces, dots and apostrophes")
    return value


class Student(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    # --- order matters: later validators read the fields above them ---
    department_code: str
    enrollment_date: date
    date_of_birth: date
    register_number: str = Field(examples=["23CSE014"])
    name: str = Field(min_length=2, max_length=100)
    gender: Literal["Male", "Female", "Other"]
    email: str = Field(max_length=255)
    phone: str
    section: str = Field(examples=["A"])
    current_semester: int = Field(ge=1, le=8)
    status: Literal["active", "graduated", "left"] = "active"
    attendance: float = Field(ge=0, le=100)
    city: str = Field(min_length=2, max_length=100)
    guardian_name: str = Field(min_length=2, max_length=100)
    guardian_phone: str

    @field_validator("department_code")
    @classmethod
    def check_department(cls, v: str) -> str:
        v = v.upper()
        if v not in DEPARTMENTS:
            raise ValueError(f"must be one of {', '.join(DEPARTMENTS)}")
        return v

    @field_validator("enrollment_date")
    @classmethod
    def check_enrollment(cls, v: date) -> date:
        if v > date.today():
            raise ValueError("enrollment date cannot be in the future")
        if v < EARLIEST_ENROLLMENT:
            raise ValueError(f"enrollment date cannot be before {EARLIEST_ENROLLMENT.year}")
        return v

    @field_validator("date_of_birth")
    @classmethod
    def check_dob(cls, v: date, info: ValidationInfo) -> date:
        if v >= date.today():
            raise ValueError("date of birth must be in the past")
        enrolled = info.data.get("enrollment_date")
        if enrolled:
            age = age_on(v, enrolled)
            if age < MIN_AGE_AT_ENROLLMENT:
                raise ValueError(f"student must be at least {MIN_AGE_AT_ENROLLMENT} years old at enrollment (was {age})")
            if age > MAX_AGE_AT_ENROLLMENT:
                raise ValueError(f"student must be at most {MAX_AGE_AT_ENROLLMENT} years old at enrollment (was {age})")
        return v

    @field_validator("register_number")
    @classmethod
    def check_register_number(cls, v: str, info: ValidationInfo) -> str:
        v = v.upper().replace(" ", "")
        m = REGISTER_RE.match(v)
        if not m:
            raise ValueError("format is YY + DEPT + 3 digits, e.g. 23CSE014")
        year, dept, serial = m.groups()
        if serial == "000":
            raise ValueError("serial number cannot be 000")
        if info.data.get("department_code") and dept != info.data["department_code"]:
            raise ValueError(f"department in register number ({dept}) does not match department ({info.data['department_code']})")
        enrolled = info.data.get("enrollment_date")
        if enrolled and int(year) != enrolled.year % 100:
            raise ValueError(f"year in register number ({year}) does not match enrollment year ({enrolled.year})")
        return v

    @field_validator("name")
    @classmethod
    def check_name(cls, v: str) -> str:
        return clean_name(v)

    @field_validator("email")
    @classmethod
    def check_email(cls, v: str) -> str:
        v = v.lower()
        if not EMAIL_RE.match(v):
            raise ValueError("must be a valid email address")
        return v

    @field_validator("phone")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return clean_phone(v)

    @field_validator("section")
    @classmethod
    def check_section(cls, v: str) -> str:
        v = v.upper()
        if v not in {"A", "B", "C", "D"}:
            raise ValueError("section must be A, B, C or D")
        return v

    @field_validator("current_semester")
    @classmethod
    def check_semester(cls, v: int, info: ValidationInfo) -> int:
        enrolled = info.data.get("enrollment_date")
        if enrolled:
            allowed = max_semester_for(enrolled)
            if v > allowed:
                raise ValueError(f"a student enrolled on {enrolled} can be at most in semester {allowed}")
        return v

    @field_validator("status")
    @classmethod
    def check_status(cls, v: str, info: ValidationInfo) -> str:
        if v == "graduated" and info.data.get("current_semester") != 8:
            raise ValueError("only a student in semester 8 can be marked graduated")
        return v

    @field_validator("attendance")
    @classmethod
    def round_attendance(cls, v: float) -> float:
        return round(v, 2)

    @field_validator("city")
    @classmethod
    def check_city(cls, v: str) -> str:
        return clean_name(v, "city")

    @field_validator("guardian_name")
    @classmethod
    def check_guardian(cls, v: str) -> str:
        return clean_name(v, "guardian name")

    @field_validator("guardian_phone")
    @classmethod
    def check_guardian_phone(cls, v: str, info: ValidationInfo) -> str:
        v = clean_phone(v)
        if v == info.data.get("phone"):
            raise ValueError("guardian phone must be different from the student's phone")
        return v


class Course(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    department_code: str
    code: str = Field(examples=["CSE305"])
    name: str = Field(min_length=3, max_length=150)
    semester: int = Field(ge=1, le=8)
    credits: int = Field(ge=1, le=10)

    @field_validator("department_code")
    @classmethod
    def check_department(cls, v: str) -> str:
        return Student.check_department(v)

    @field_validator("code")
    @classmethod
    def check_code(cls, v: str, info: ValidationInfo) -> str:
        v = v.upper().replace(" ", "")
        if not COURSE_CODE_RE.match(v):
            raise ValueError("format is 2-4 letters + 3 digits, e.g. CSE305")
        dept = info.data.get("department_code")
        if dept and not v.startswith(dept):
            raise ValueError(f"course code must start with the department code {dept}")
        return v


class MarkEntry(BaseModel):
    course_id: int = Field(gt=0)
    internal: int = Field(ge=0, le=40, description="CIE marks out of 40")
    external: int = Field(ge=0, le=60, description="SEE marks out of 60")
