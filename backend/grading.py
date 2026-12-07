"""Grading rules (10-point scale used by most Indian engineering universities).

Each course = Internal (CIE, out of 40) + External (SEE, out of 60) = 100.
A student passes a course only if:
  * external marks >= 21 (35% of 60), and
  * total >= 40
"""

MIN_EXTERNAL = 21
MIN_TOTAL = 40

GRADE_SCALE = [  # (minimum total, letter, grade point)
    (90, "O", 10),
    (80, "A+", 9),
    (70, "A", 8),
    (60, "B+", 7),
    (55, "B", 6),
    (50, "C", 5),
    (40, "P", 4),
]


def grade_for(internal: int, external: int) -> tuple[str, int]:
    total = internal + external
    if external < MIN_EXTERNAL or total < MIN_TOTAL:
        return "F", 0
    for cutoff, letter, point in GRADE_SCALE:
        if total >= cutoff:
            return letter, point
    return "F", 0


def gpa(courses: list[dict]) -> float | None:
    """Credit-weighted average of grade points (used for both SGPA and CGPA)."""
    credits = sum(c["credits"] for c in courses)
    if not credits:
        return None
    return round(sum(c["credits"] * c["grade_point"] for c in courses) / credits, 2)
