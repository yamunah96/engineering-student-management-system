"""Sample data loaded on the very first start (when the departments table is empty).

Departments -> 8-semester curriculum (5 courses each) -> sample students -> marks.
Sample students go through the same `Student` validation as the API.
"""
import random
from datetime import date

from sqlalchemy import text

from database import SessionLocal
from schemas import DEPARTMENTS, Student, max_semester_for

# First year (semesters 1-2) is common for all branches.
COMMON = {
    1: [("Engineering Mathematics I", 4), ("Engineering Physics", 4), ("Basic Electrical Engineering", 3),
        ("Programming in C", 3), ("Engineering Graphics", 3)],
    2: [("Engineering Mathematics II", 4), ("Engineering Chemistry", 4), ("Basic Electronics", 3),
        ("Engineering Mechanics", 3), ("Environmental Studies", 2)],
}

FINAL_YEAR_COMMON = [("Professional Ethics", 2), ("Internship", 3), ("Technical Seminar", 2),
                     ("Project Work Phase II", 8)]

CURRICULUM = {
    "CSE": {
        3: [("Data Structures", 4), ("Discrete Mathematics", 4), ("Digital Logic Design", 3),
            ("Object Oriented Programming with Java", 3), ("Computer Organization", 3)],
        4: [("Design and Analysis of Algorithms", 4), ("Operating Systems", 4), ("Database Management Systems", 4),
            ("Microcontrollers", 3), ("Probability and Statistics", 3)],
        5: [("Computer Networks", 4), ("Theory of Computation", 4), ("Software Engineering", 3),
            ("Web Technologies", 3), ("Artificial Intelligence", 3)],
        6: [("Compiler Design", 4), ("Machine Learning", 4), ("Cloud Computing", 3),
            ("Cryptography and Network Security", 3), ("Mini Project", 2)],
        7: [("Big Data Analytics", 4), ("Internet of Things", 3), ("Deep Learning", 3),
            ("DevOps", 3), ("Project Work Phase I", 2)],
        8: [("Blockchain Technology", 3)] + FINAL_YEAR_COMMON,
    },
    "ECE": {
        3: [("Network Analysis", 4), ("Electronic Devices and Circuits", 4), ("Digital Electronics", 3),
            ("Signals and Systems", 3), ("Engineering Mathematics III", 3)],
        4: [("Analog Circuits", 4), ("Microcontrollers", 4), ("Control Systems", 3),
            ("Electromagnetic Theory", 3), ("Linear Integrated Circuits", 3)],
        5: [("Digital Signal Processing", 4), ("Analog Communication", 4), ("VLSI Design", 3),
            ("Computer Networks", 3), ("Embedded Systems", 3)],
        6: [("Digital Communication", 4), ("Microwave Engineering", 4), ("Antennas and Wave Propagation", 3),
            ("Image Processing", 3), ("Mini Project", 2)],
        7: [("Wireless Communication", 4), ("Optical Fiber Communication", 3), ("Internet of Things", 3),
            ("Satellite Communication", 3), ("Project Work Phase I", 2)],
        8: [("Radar Engineering", 3)] + FINAL_YEAR_COMMON,
    },
    "EEE": {
        3: [("Electric Circuit Analysis", 4), ("Analog Electronic Circuits", 4), ("Electrical Machines I", 3),
            ("Digital Electronics", 3), ("Engineering Mathematics III", 3)],
        4: [("Electrical Machines II", 4), ("Power Generation and Economics", 4), ("Control Systems", 3),
            ("Electromagnetic Field Theory", 3), ("Measurements and Instrumentation", 3)],
        5: [("Power Electronics", 4), ("Transmission and Distribution", 4), ("Microcontrollers", 3),
            ("Signals and Systems", 3), ("Renewable Energy Sources", 3)],
        6: [("Power System Analysis", 4), ("Electric Drives", 4), ("Switchgear and Protection", 3),
            ("High Voltage Engineering", 3), ("Mini Project", 2)],
        7: [("Power System Operation and Control", 4), ("Electric Vehicles", 3), ("Smart Grid", 3),
            ("Utilization of Electrical Energy", 3), ("Project Work Phase I", 2)],
        8: [("Energy Auditing and Management", 3)] + FINAL_YEAR_COMMON,
    },
    "ME": {
        3: [("Engineering Thermodynamics", 4), ("Mechanics of Materials", 4), ("Manufacturing Processes", 3),
            ("Material Science", 3), ("Engineering Mathematics III", 3)],
        4: [("Fluid Mechanics", 4), ("Kinematics of Machines", 4), ("Applied Thermodynamics", 3),
            ("Machine Drawing", 3), ("Metrology and Measurements", 3)],
        5: [("Dynamics of Machines", 4), ("Design of Machine Elements I", 4), ("Heat Transfer", 3),
            ("Turbomachines", 3), ("CNC and Automation", 3)],
        6: [("Design of Machine Elements II", 4), ("Finite Element Analysis", 4),
            ("Refrigeration and Air Conditioning", 3), ("Operations Research", 3), ("Mini Project", 2)],
        7: [("Automobile Engineering", 4), ("CAD and CAM", 3), ("Robotics", 3),
            ("Industrial Engineering", 3), ("Project Work Phase I", 2)],
        8: [("Power Plant Engineering", 3)] + FINAL_YEAR_COMMON,
    },
    "CV": {
        3: [("Strength of Materials", 4), ("Fluid Mechanics", 4), ("Surveying", 3),
            ("Building Materials and Construction", 3), ("Engineering Geology", 3)],
        4: [("Analysis of Determinate Structures", 4), ("Hydraulics and Hydraulic Machines", 4),
            ("Concrete Technology", 3), ("Advanced Surveying", 3), ("Transportation Engineering", 3)],
        5: [("Design of RC Structures", 4), ("Geotechnical Engineering I", 4), ("Water Supply Engineering", 3),
            ("Highway Engineering", 3), ("Structural Analysis II", 3)],
        6: [("Design of Steel Structures", 4), ("Geotechnical Engineering II", 4), ("Wastewater Engineering", 3),
            ("Hydrology and Irrigation Engineering", 3), ("Estimation and Costing", 3)],
        7: [("Prestressed Concrete", 4), ("Construction Management", 3),
            ("Railway, Airport and Harbour Engineering", 3), ("Earthquake Engineering", 3),
            ("Project Work Phase I", 2)],
        8: [("Bridge Engineering", 3)] + FINAL_YEAR_COMMON,
    },
}

# (register no, name, gender, city, guardian, status, attendance, ability 0-1)
# Enrollment year comes from the register number; batches start on 1 August.
SAMPLE_STUDENTS = [
    ("22CSE001", "Ananya Iyer", "Female", "Chennai", "S. Iyer", "graduated", 94.0, 0.92),
    ("22ME004", "Rohit Sharma", "Male", "Pune", "V. Sharma", "graduated", 81.5, 0.70),
    ("23CV014", "Asha Raghavendra", "Female", "Bengaluru", "R. Kumar", "active", 92.5, 0.85),
    ("23CSE007", "Karthik Reddy", "Male", "Hyderabad", "N. Reddy", "active", 88.0, 0.78),
    ("23ECE011", "Meera Nair", "Female", "Kochi", "P. Nair", "active", 96.0, 0.95),
    ("23EEE003", "Vikram Singh", "Male", "Jaipur", "H. Singh", "active", 68.5, 0.52),
    ("23ME009", "Farhan Ahmed", "Male", "Mysuru", "I. Ahmed", "active", 79.0, 0.64),
    ("24CSE021", "Priya Menon", "Female", "Thiruvananthapuram", "K. Menon", "active", 90.0, 0.88),
    ("24CV005", "Arjun Patil", "Male", "Belagavi", "S. Patil", "active", 72.0, 0.55),
    ("24EEE012", "Sneha Kulkarni", "Female", "Hubballi", "M. Kulkarni", "active", 85.5, 0.74),
    ("24ECE002", "Rahul Verma", "Male", "Lucknow", "A. Verma", "left", 58.0, 0.48),
    ("25CSE015", "Divya Shetty", "Female", "Mangaluru", "G. Shetty", "active", 93.0, 0.90),
    ("25ME006", "Aditya Joshi", "Male", "Nagpur", "D. Joshi", "active", 76.5, 0.60),
    ("25CV010", "Kavya Gowda", "Female", "Mandya", "B. Gowda", "active", 87.0, 0.80),
    ("25ECE008", "Nikhil Das", "Male", "Kolkata", "T. Das", "active", 70.0, 0.58),
    ("26EEE001", "Ishita Bose", "Female", "Kolkata", "S. Bose", "active", 95.0, 0.86),
    ("26CSE003", "Sanjay Kumar", "Male", "Bengaluru", "M. Kumar", "active", 89.0, 0.75),
    ("26CV002", "Pooja Hegde", "Female", "Udupi", "V. Hegde", "active", 91.0, 0.82),
]


def course_rows():
    for dept in DEPARTMENTS:
        plan = {**COMMON, **CURRICULUM[dept]}
        for sem in range(1, 9):
            for i, (name, credits) in enumerate(plan[sem], start=1):
                yield {"code": f"{dept}{sem}{i:02d}", "name": name, "dept": dept, "sem": sem, "credits": credits}


def build_student(row, rng: random.Random) -> Student:
    reg, name, gender, city, guardian, status, attendance, _ = row
    year = 2000 + int(reg[:2])
    dept = reg[2:-3]
    enrolled = date(year, 8, 1)
    semester = 8 if status == "graduated" else max_semester_for(enrolled)
    if status == "left":
        semester = 3
    first = name.split()[0].lower()
    return Student(
        department_code=dept,
        enrollment_date=enrolled,
        date_of_birth=date(year - 18, rng.randint(1, 12), rng.randint(1, 28)),
        register_number=reg,
        name=name,
        gender=gender,
        email=f"{first}.{reg.lower()}@college.edu.in",
        phone=f"9{rng.randint(100000000, 999999999)}",
        section=rng.choice("ABC"),
        current_semester=semester,
        status=status,
        attendance=attendance,
        city=city,
        guardian_name=guardian,
        guardian_phone=f"8{rng.randint(100000000, 999999999)}",
    )


def seed():
    with SessionLocal() as session:
        if session.execute(text("SELECT 1 FROM departments LIMIT 1")).first():
            return  # already seeded

        for code, name in DEPARTMENTS.items():
            session.execute(text("INSERT INTO departments (code, name) VALUES (:c, :n)"), {"c": code, "n": name})

        for c in course_rows():
            session.execute(
                text("INSERT INTO courses (code, name, department_code, semester, credits) "
                     "VALUES (:code, :name, :dept, :sem, :credits)"), c)

        rng = random.Random(42)  # fixed seed -> same sample data every time
        for row in SAMPLE_STUDENTS:
            student = build_student(row, rng)
            ability = row[-1]
            sid = session.execute(
                text("INSERT INTO students (register_number, name, gender, date_of_birth, email, phone, "
                     "department_code, section, current_semester, enrollment_date, attendance, status, city, "
                     "guardian_name, guardian_phone) VALUES (:register_number, :name, :gender, :date_of_birth, "
                     ":email, :phone, :department_code, :section, :current_semester, :enrollment_date, "
                     ":attendance, :status, :city, :guardian_name, :guardian_phone) RETURNING id"),
                student.model_dump(),
            ).scalar_one()

            # marks for every completed semester (graduates have finished all 8)
            done = 8 if student.status == "graduated" else student.current_semester - 1
            courses = session.execute(
                text("SELECT id FROM courses WHERE department_code = :d AND semester <= :s"),
                {"d": student.department_code, "s": done},
            ).scalars().all()
            for cid in courses:
                internal = max(0, min(40, round(40 * ability + rng.uniform(-6, 5))))
                external = max(0, min(60, round(60 * ability + rng.uniform(-14, 8))))
                session.execute(
                    text("INSERT INTO marks (student_id, course_id, internal, external) VALUES (:s, :c, :i, :e)"),
                    {"s": sid, "c": cid, "i": internal, "e": external},
                )
        session.commit()
