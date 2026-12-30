"""Deterministic builder for data/uitu_seed_data.json with real UIT University faculty
and complete Semesters I-VIII curricula across all 5 UIT undergraduate programs.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.engine.scheduler import Scheduler
from src.engine.validator import ConflictValidator
from src.models.enums import TimetableStatus
from src.models.timetable import SchoolDataset, Timetable

ROMAN = {1: "I", 2: "II", 3: "III", 4: "IV", 5: "V", 6: "VI", 7: "VII", 8: "VIII"}
BATCH_BY_SEM = {
    1: "26FA",
    2: "26SP",
    3: "25FA",
    4: "25SP",
    5: "24FA",
    6: "24SP",
    7: "23FA",
    8: "23SP",
}


def _full_week(days: tuple[str, ...]) -> list[dict[str, object]]:
    return [{"day": d, "start_minutes": 510, "end_minutes": 1045} for d in days]


def build_seed() -> dict[str, object]:
    departments = [
        {"dept_code": "CS", "name": "Department of Computer Science"},
        {"dept_code": "EE", "name": "Department of Electrical Engineering"},
        {"dept_code": "ET", "name": "Department of Engineering Technology"},
        {"dept_code": "MSS", "name": "Department of Management & Social Sciences"},
    ]

    mon_sat = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday")
    mon_fri = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")

    # 58 verified real UIT University faculty from uitu.edu.pk (ZERO placeholders)
    # First 7 match the official Fall 2026 BSSE-VI-A sheet IDs & windows verbatim.
    instructors: list[dict[str, object]] = [
        # --- Computer Science (CS) ---
        {
            "instructor_id": "FAC-CS-01",
            "full_name": "Mujeeb Ur Rehman",
            "short_code": "MUR",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": [
                {"day": "Monday", "start_minutes": 510, "end_minutes": 1045},
                {"day": "Tuesday", "start_minutes": 510, "end_minutes": 745},
                {"day": "Wednesday", "start_minutes": 510, "end_minutes": 1045},
            ],
        },
        {
            "instructor_id": "FAC-CS-02",
            "full_name": "Imran Jami",
            "short_code": "818",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": [
                {"day": "Monday", "start_minutes": 510, "end_minutes": 1045},
                {"day": "Thursday", "start_minutes": 510, "end_minutes": 1045},
                {"day": "Friday", "start_minutes": 510, "end_minutes": 745},
            ],
        },
        {
            "instructor_id": "FAC-CS-03",
            "full_name": "Fauzan Saeed",
            "short_code": "FS.",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": [
                {"day": "Tuesday", "start_minutes": 510, "end_minutes": 1045},
                {"day": "Wednesday", "start_minutes": 510, "end_minutes": 745},
                {"day": "Thursday", "start_minutes": 510, "end_minutes": 1045},
            ],
        },
        {
            "instructor_id": "FAC-CS-04",
            "full_name": "Shaukat Wasi",
            "short_code": "817",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": [
                {"day": "Wednesday", "start_minutes": 510, "end_minutes": 1045},
                {"day": "Saturday", "start_minutes": 510, "end_minutes": 1045},
            ],
        },
        {
            "instructor_id": "FAC-CS-05",
            "full_name": "Usman Waheed",
            "short_code": "UW.",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": [
                {"day": "Tuesday", "start_minutes": 510, "end_minutes": 745},
                {"day": "Thursday", "start_minutes": 510, "end_minutes": 1045},
                {"day": "Saturday", "start_minutes": 510, "end_minutes": 1045},
            ],
        },
        {
            "instructor_id": "FAC-CS-06",
            "full_name": "Dr. Kashif Mehmood",
            "short_code": "KM.",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-07",
            "full_name": "Dr. Muhammad Wasim",
            "short_code": "MW.",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-08",
            "full_name": "Dr. Syed Anwer Ali Zaidi",
            "short_code": "SAZ",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-09",
            "full_name": "Talha Ahmed",
            "short_code": "TAH",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": [
                {"day": "Monday", "start_minutes": 870, "end_minutes": 1045},
                {"day": "Wednesday", "start_minutes": 870, "end_minutes": 1045},
                {"day": "Friday", "start_minutes": 510, "end_minutes": 1045},
            ],
        },
        {
            "instructor_id": "FAC-CS-10",
            "full_name": "Dr. Adnan Ahmed Siddiqui",
            "short_code": "AAS",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-11",
            "full_name": "Dr. Lubaid Ahmed",
            "short_code": "LA.",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-12",
            "full_name": "Dr. Farhan Ahmed Karim",
            "short_code": "FAK",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-13",
            "full_name": "Zeeshan Saleem Khan",
            "short_code": "ZSK",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-14",
            "full_name": "Dr. Mirza M. Farrukh Waheed Baig",
            "short_code": "FWB",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-15",
            "full_name": "Syed Shomaail Mansoor Jafri",
            "short_code": "SMJ",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-16",
            "full_name": "Anees Ahmed",
            "short_code": "AA.",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-17",
            "full_name": "Syed Adeel Ali",
            "short_code": "SAA",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-18",
            "full_name": "Jawwad Ahmed Bhutta",
            "short_code": "JAB",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-19",
            "full_name": "Muhammad Waqas Pasha",
            "short_code": "MWP",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-20",
            "full_name": "Muhammad Asif Jamal",
            "short_code": "MAJ",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-21",
            "full_name": "Muhammad Timur",
            "short_code": "MT.",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-22",
            "full_name": "Amna Umer",
            "short_code": "AU.",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-23",
            "full_name": "Laiba Mughal",
            "short_code": "LM.",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-24",
            "full_name": "Arifa Asim",
            "short_code": "ARA",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-25",
            "full_name": "Samra Hassan",
            "short_code": "SH.",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-26",
            "full_name": "Hafsa Sohaib",
            "short_code": "HS.",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-27",
            "full_name": "Shayyan Hassan Baig",
            "short_code": "SHB",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-28",
            "full_name": "Nazish Ajaz",
            "short_code": "NA.",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-29",
            "full_name": "Abdul Rehman",
            "short_code": "AR.",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-CS-30",
            "full_name": "Hadiqa Mehdi",
            "short_code": "HM.",
            "dept_code": "CS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        # --- Electrical Engineering (EE) ---
        {
            "instructor_id": "FAC-EE-01",
            "full_name": "Dr. Muhammad Faisal Khan",
            "short_code": "MFK",
            "dept_code": "EE",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-EE-02",
            "full_name": "Engr. Dr. Syed Talha Ahsan",
            "short_code": "STA",
            "dept_code": "EE",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-EE-03",
            "full_name": "Engr. Dr. Muhammad Ghazanfarullah Khan",
            "short_code": "MGK",
            "dept_code": "EE",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-EE-04",
            "full_name": "Engr. Salman Jafri",
            "short_code": "SJ.",
            "dept_code": "EE",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-EE-05",
            "full_name": "Engr. Muhammad Waseem Zeeshan Ansari",
            "short_code": "WZA",
            "dept_code": "EE",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-EE-06",
            "full_name": "Engr. Dr. Adiba Jaffar",
            "short_code": "AJ.",
            "dept_code": "EE",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-EE-07",
            "full_name": "Engr. Dr. Babar Khan",
            "short_code": "BK.",
            "dept_code": "EE",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-EE-08",
            "full_name": "Engr. Syeda Aimen Naseem",
            "short_code": "SAN",
            "dept_code": "EE",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        # --- Engineering Technology (ET — FET applied computing/engineering faculty) ---
        {
            "instructor_id": "FAC-ET-01",
            "full_name": "Engr. Shaheer Ahmed",
            "short_code": "SHA",
            "dept_code": "ET",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-ET-02",
            "full_name": "Engr. Syed Muhammad Naveed Ul Haq",
            "short_code": "MNH",
            "dept_code": "ET",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-ET-03",
            "full_name": "Engr. Farhat Hasnain Naqvi",
            "short_code": "FHN",
            "dept_code": "ET",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        # --- Management & Social Sciences (MSS) ---
        {
            "instructor_id": "FAC-MSS-01",
            "full_name": "Syed Hafeez-Ur-Rahman",
            "short_code": "SHR",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": [
                {"day": "Tuesday", "start_minutes": 510, "end_minutes": 1045},
                {"day": "Saturday", "start_minutes": 510, "end_minutes": 1045},
            ],
        },
        {
            "instructor_id": "FAC-MSS-02",
            "full_name": "Prof. Dr. Waqar Ahmed",
            "short_code": "WA.",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-MSS-03",
            "full_name": "Dr. Muhammad Farhan Bukhari",
            "short_code": "MFB",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-MSS-04",
            "full_name": "Dr. Nida Masoor",
            "short_code": "NM.",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-MSS-05",
            "full_name": "Dr. Muhammad Usman Khalid",
            "short_code": "MUK",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-MSS-06",
            "full_name": "Urooj Mohsin",
            "short_code": "UM.",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-MSS-07",
            "full_name": "Syed Muhammad Anzar Alam",
            "short_code": "SMA",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-MSS-08",
            "full_name": "Amir Khan",
            "short_code": "AK.",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-MSS-09",
            "full_name": "Ismail Abbasi",
            "short_code": "IA.",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-MSS-10",
            "full_name": "Nasir Khan",
            "short_code": "NK.",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-MSS-11",
            "full_name": "Maria Syed",
            "short_code": "MS.",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-MSS-12",
            "full_name": "Erum Jafri",
            "short_code": "EJ.",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_fri),
        },
        {
            "instructor_id": "FAC-MSS-13",
            "full_name": "Areeba Khan",
            "short_code": "ARK",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-MSS-14",
            "full_name": "Sameen Fatima Ansari",
            "short_code": "SFA",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-MSS-15",
            "full_name": "Hafiza Marium Asif",
            "short_code": "HMA",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-MSS-16",
            "full_name": "Aisha Naim",
            "short_code": "AN.",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
        {
            "instructor_id": "FAC-MSS-17",
            "full_name": "Adra Subhan",
            "short_code": "AS.",
            "dept_code": "MSS",
            "qualified_courses": [],
            "availability": _full_week(mon_sat),
        },
    ]
    inst_by_id = {i["instructor_id"]: i for i in instructors}

    # 26 UIT Classrooms & Labs (preserving all 11 original IDs)
    classrooms = [
        {"room_id": "RM-R101", "room_number": "R-101", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R102", "room_number": "R-102", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R103", "room_number": "R-103", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R104", "room_number": "R-104", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R105", "room_number": "R-105", "capacity": 30, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R201", "room_number": "R-201", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R202", "room_number": "R-202", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R203", "room_number": "R-203", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R204", "room_number": "R-204", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R301", "room_number": "R-301", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R302", "room_number": "R-302", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R303", "room_number": "R-303", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R304", "room_number": "R-304", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R401", "room_number": "R-401", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R402", "room_number": "R-402", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-R403", "room_number": "R-403", "capacity": 60, "room_type": "Lecture", "has_projector": True},
        {"room_id": "RM-CLI", "room_number": "CL-I", "capacity": 50, "room_type": "Lab", "workstation_count": 50, "lab_category": "CS", "allow_theory": True},
        {"room_id": "RM-CLII", "room_number": "CL-II", "capacity": 50, "room_type": "Lab", "workstation_count": 50, "lab_category": "CS", "allow_theory": True},
        {"room_id": "RM-CLIII", "room_number": "CL-III", "capacity": 50, "room_type": "Lab", "workstation_count": 50, "lab_category": "CS", "allow_theory": True},
        {"room_id": "RM-CLIV", "room_number": "CL-IV", "capacity": 50, "room_type": "Lab", "workstation_count": 50, "lab_category": "CS", "allow_theory": True},
        {"room_id": "RM-CLLIB", "room_number": "CL-LIB", "capacity": 50, "room_type": "Lab", "workstation_count": 50, "lab_category": "CS", "allow_theory": True},
        {"room_id": "RM-CSLAB", "room_number": "CS LAB", "capacity": 50, "room_type": "Lab", "workstation_count": 50, "lab_category": "CS", "allow_theory": False},
        {"room_id": "RM-EELAB1", "room_number": "EE-LAB-1", "capacity": 45, "room_type": "Lab", "workstation_count": 45, "lab_category": "EE", "allow_theory": False},
        {"room_id": "RM-EELAB2", "room_number": "EE-LAB-2", "capacity": 45, "room_type": "Lab", "workstation_count": 45, "lab_category": "EE", "allow_theory": False},
        {"room_id": "RM-ETLAB1", "room_number": "ET-LAB-1", "capacity": 45, "room_type": "Lab", "workstation_count": 45, "lab_category": "ET", "allow_theory": False},
        {"room_id": "RM-ETLAB2", "room_number": "ET-LAB-2", "capacity": 45, "room_type": "Lab", "workstation_count": 45, "lab_category": "ET", "allow_theory": False},
    ]

    # 60 Monday-Saturday timeslots (9 lecture periods + 1 practical lab block per day)
    timeslots: list[dict[str, object]] = []
    day_prefixes = (
        ("MON", "Monday"),
        ("TUE", "Tuesday"),
        ("WED", "Wednesday"),
        ("THU", "Thursday"),
        ("FRI", "Friday"),
        ("SAT", "Saturday"),
    )
    starts = (510, 570, 630, 690, 750, 810, 870, 930, 990)
    for prefix, day_name in day_prefixes:
        for p_idx, st in enumerate(starts, start=1):
            timeslots.append(
                {
                    "slot_id": f"{prefix}-P{p_idx}",
                    "day": day_name,
                    "start_minutes": st,
                    "end_minutes": st + 55,
                    "is_lab_block": False,
                }
            )
        timeslots.append(
            {
                "slot_id": f"{prefix}-LAB-01",
                "day": day_name,
                "start_minutes": 870,
                "end_minutes": 1045,
                "is_lab_block": True,
            }
        )

    # 5 official UIT undergraduate programs x Semesters I to VIII = 40 sections
    program_defs = (
        ("BSSE", "Bachelor Of Science Software Engineering (4YR)", "BS SE", 45),
        ("BSCS", "Bachelor Of Science Computer Science (4YR)", "BS CS", 42),
        ("BEE", "Bachelor Of Engineering Electrical (4YR)", "BEE", 38),
        ("BCET", "Bachelor Of Science Computer Engineering Technology (4YR)", "BS CET", 36),
        ("BBA", "Bachelor Of Business Administration (4YR)", "BBA", 40),
    )
    sections: list[dict[str, object]] = []
    for key, prog_name, _tag, count in program_defs:
        for sem in range(1, 9):
            sections.append(
                {
                    "section_id": f"SEC-{key}-{sem}A",
                    "program": prog_name,
                    "semester": f"Semester {ROMAN[sem]}",
                    "section_name": "A",
                    "batch_code": BATCH_BY_SEM[sem],
                    "student_count": count,
                }
            )

    # Pool of general instructors per department (keeping ref-sheet 7 light/exact!)
    cs_pool = [f"FAC-CS-{n:02d}" for n in range(6, 31) if n != 9]
    ee_pool = [f"FAC-EE-{n:02d}" for n in range(1, 9)]
    et_pool = [f"FAC-ET-{n:02d}" for n in range(1, 4)] + ["FAC-EE-04", "FAC-EE-05", "FAC-CS-18", "FAC-CS-19"]
    mss_pool = [f"FAC-MSS-{n:02d}" for n in range(2, 18)]

    pool_cursor = {"CS": 0, "EE": 0, "ET": 0, "MSS": 0}
    pools = {"CS": cs_pool, "EE": ee_pool, "ET": et_pool, "MSS": mss_pool}

    def pick_inst(dept: str) -> str:
        p = pools[dept]
        inst_id = p[pool_cursor[dept] % len(p)]
        pool_cursor[dept] += 1
        return inst_id

    courses: list[dict[str, object]] = []
    offer_seq = 9001

    def add_course(
        code: str,
        title: str,
        dept: str,
        t_cr: int,
        l_cr: int,
        sessions: int,
        dur: int,
        req_lab: bool,
        inst_id: str,
        sec_id: str,
        prog_tag: str,
        sem: int,
        offering_override: str | None = None,
    ) -> None:
        nonlocal offer_seq
        if offering_override:
            offering = offering_override
        else:
            offering = f"Fall 2026-{BATCH_BY_SEM[sem]}-{prog_tag}-{code}-A-{offer_seq}"
            offer_seq += 1
        courses.append(
            {
                "course_code": code,
                "title": title,
                "dept_code": dept,
                "theory_credits": t_cr,
                "lab_credits": l_cr,
                "weekly_sessions": sessions,
                "session_duration_slots": dur,
                "requires_lab": req_lab,
                "assigned_instructor_id": inst_id,
                "section_id": sec_id,
                "offering_code": offering,
            }
        )
        q_list = inst_by_id[inst_id]["qualified_courses"]
        if code not in q_list:
            q_list.append(code)

    # ------------------------------------------------------------------
    # 1. BS Software Engineering (BSSE) — Semesters I to VIII
    #    (Semester VI matches official Fall 2026 reference sheet verbatim!)
    # ------------------------------------------------------------------
    bsse_curricula: dict[int, list[tuple[str, str, str, int, bool]]] = {
        1: [
            ("SE-101", "Programming Fundamentals", "CS", 3, True),
            ("SE-102", "Introduction To Computing", "CS", 2, False),
            ("SE-103", "Calculus And Analytical Geometry", "CS", 3, False),
            ("SE-104", "Functional English", "MSS", 3, False),
        ],
        2: [
            ("SE-111", "Object Oriented Programming", "CS", 3, True),
            ("SE-112", "Discrete Structures", "CS", 3, False),
            ("SE-113", "Software Engineering Fundamentals", "CS", 3, False),
        ],
        3: [
            ("SE-201", "Data Structures And Algorithms", "CS", 3, True),
            ("SE-202", "Software Requirements Engineering", "CS", 3, False),
            ("SE-203", "Linear Algebra", "CS", 3, False),
        ],
        4: [
            ("SE-211", "Operating Systems", "CS", 3, True),
            ("SE-212", "Database Management Systems", "CS", 3, False),
            ("SE-213", "Software Design And Architecture", "CS", 3, False),
        ],
        5: [
            ("SE-305", "Web Engineering", "CS", 3, True),
            ("SE-306", "Human Computer Interaction", "CS", 3, False),
            ("SE-307", "Software Quality Engineering", "CS", 3, False),
        ],
        7: [
            ("SE-401", "Formal Methods In Software Engineering", "CS", 3, False),
            ("SE-402", "Software Re-Engineering", "CS", 3, False),
            ("SE-403", "Final Year Project - I", "CS", 2, False),
        ],
        8: [
            ("SE-411", "DevOps And Cloud Engineering", "CS", 3, True),
            ("SE-412", "Professional Practices", "MSS", 3, False),
            ("SE-413", "Final Year Project - II", "CS", 2, False),
        ],
    }

    for sem, items in bsse_curricula.items():
        sec_id = f"SEC-BSSE-{sem}A"
        for code, title, dept, cr, has_lab in items:
            add_course(code, title, dept, cr, 0, cr, 1, False, pick_inst(dept), sec_id, "BS SE", sem)
            if has_lab:
                add_course(f"{code} (P)", title, dept, 0, 1, 1, 3, True, pick_inst(dept), sec_id, "BS SE", sem)

    # BSSE Semester VI-A — exact 7 official Fall 2026 reference sheet courses
    bsse_6a_ref = [
        ("CNS-302", "Information Security", "CS", 3, 0, 3, 1, False, "FAC-CS-03", "Fall 2026-24SP-BS SE-CNS-302-A-8755"),
        ("CSC-302", "Parallel And Distributed Computing", "CS", 3, 0, 3, 1, False, "FAC-CS-04", "Fall 2026-24SP-BS SE-CSC-302-A-8760"),
        ("CSC-315", "Data Warehousing And Data Mining", "CS", 3, 0, 3, 1, False, "FAC-CS-02", "Fall 2026-24SP-BS SE-CSC-315-A-8750"),
        ("CSE-301", "Software Construction And Development", "CS", 2, 0, 2, 1, False, "FAC-CS-05", "Fall 2026-24SP-BS SE-CSE-301-A-8759"),
        ("CSE-301 (P)", "Software Construction And Development", "CS", 0, 1, 1, 3, True, "FAC-CS-09", "Fall 2026-24SP-BS SE-CSE-301 (P)-A-8752"),
        ("CSE-304", "Software Project Management", "CS", 3, 0, 3, 1, False, "FAC-CS-01", "Fall 2026-24SP-BS SE-CSE-304-A-8747"),
        ("MSC-203", "Principles Of Management", "MSS", 3, 0, 3, 1, False, "FAC-MSS-01", "Fall 2026-24SP-BS SE-MSC-203-A-8763"),
    ]
    for code, title, dept, t_cr, l_cr, sess, dur, lab, inst_id, offering in bsse_6a_ref:
        add_course(code, title, dept, t_cr, l_cr, sess, dur, lab, inst_id, "SEC-BSSE-6A", "BS SE", 6, offering)

    # ------------------------------------------------------------------
    # 2. BS Computer Science (BSCS) — Semesters I to VIII
    # ------------------------------------------------------------------
    bscs_curricula: dict[int, list[tuple[str, str, str, int, bool]]] = {
        1: [
            ("CS-101", "Programming Fundamentals", "CS", 3, True),
            ("CS-102", "Applied Physics", "EE", 3, False),
            ("CS-103", "English Composition And Comprehension", "MSS", 3, False),
        ],
        2: [
            ("CS-111", "Object Oriented Programming", "CS", 3, True),
            ("CS-112", "Digital Logic Design", "ET", 3, False),
            ("CS-113", "Multivariable Calculus", "CS", 3, False),
        ],
        3: [
            ("CS-201", "Data Structures", "CS", 3, True),
            ("CS-202", "Computer Organization And Assembly Language", "CS", 3, False),
            ("CS-203", "Probability And Statistics", "CS", 3, False),
        ],
        4: [
            ("CS-211", "Design And Analysis Of Algorithms", "CS", 3, False),
            ("CS-212", "Database Systems", "CS", 3, True),
            ("CS-213", "Theory Of Automata", "CS", 3, False),
        ],
        5: [
            ("CS-301", "Operating Systems", "CS", 3, True),
            ("CS-303", "Computer Networks", "CS", 3, False),
            ("CS-305", "Numerical Computing", "CS", 3, False),
        ],
        7: [
            ("CS-401", "Machine Learning", "CS", 3, True),
            ("CS-403", "Information Retrieval", "CS", 3, False),
            ("CS-405", "Final Year Project - I", "CS", 2, False),
        ],
        8: [
            ("CS-411", "Deep Learning And Computer Vision", "CS", 3, True),
            ("CS-412", "Cyber Security Operations", "CS", 3, False),
            ("CS-413", "Final Year Project - II", "CS", 2, False),
        ],
    }
    for sem, items in bscs_curricula.items():
        sec_id = f"SEC-BSCS-{sem}A"
        for code, title, dept, cr, has_lab in items:
            add_course(code, title, dept, cr, 0, cr, 1, False, pick_inst(dept), sec_id, "BS CS", sem)
            if has_lab:
                add_course(f"{code} (P)", title, dept, 0, 1, 1, 3, True, pick_inst(dept), sec_id, "BS CS", sem)

    # BSCS Semester VI-A (keeps CNS-402 on FAC-CS-03 for TT-DEMO-CONFLICT compatibility!)
    add_course("CNS-402", "Network Security", "CS", 3, 0, 3, 1, False, "FAC-CS-03", "SEC-BSCS-6A", "BS CS", 6, "Fall 2026-24SP-BS CS-CNS-402-A-8801")
    add_course("CSC-310", "Compiler Construction", "CS", 3, 0, 3, 1, False, "FAC-CS-06", "SEC-BSCS-6A", "BS CS", 6, "Fall 2026-24SP-BS CS-CSC-310-A-8802")
    add_course("CSC-320", "Artificial Intelligence", "CS", 3, 0, 3, 1, False, "FAC-CS-07", "SEC-BSCS-6A", "BS CS", 6, "Fall 2026-24SP-BS CS-CSC-320-A-8803")
    add_course("CSC-320 (P)", "Artificial Intelligence", "CS", 0, 1, 1, 3, True, "FAC-CS-08", "SEC-BSCS-6A", "BS CS", 6, "Fall 2026-24SP-BS CS-CSC-320 (P)-A-8804")
    add_course("MSC-205", "Technical And Business Writing", "MSS", 3, 0, 3, 1, False, "FAC-MSS-02", "SEC-BSCS-6A", "BS CS", 6, "Fall 2026-24SP-BS CS-MSC-205-A-8805")

    # ------------------------------------------------------------------
    # 3. BE Electrical Engineering (BEE) — Semesters I to VIII
    # ------------------------------------------------------------------
    bee_curricula: dict[int, list[tuple[str, str, str, int, bool]]] = {
        1: [
            ("EE-101", "Linear Circuit Analysis", "EE", 3, True),
            ("EE-102", "Engineering Calculus", "EE", 3, False),
            ("EE-103", "Communication Skills", "MSS", 2, False),
        ],
        2: [
            ("EE-111", "Electronic Devices And Circuits", "EE", 3, True),
            ("EE-112", "Differential Equations", "EE", 3, False),
            ("EE-113", "Computer Programming For Engineers", "CS", 3, False),
        ],
        3: [
            ("EE-201", "Electrical Network Analysis", "EE", 3, True),
            ("EE-202", "Electromagnetic Field Theory", "EE", 3, False),
            ("EE-203", "Complex Variables And Transforms", "EE", 3, False),
        ],
        4: [
            ("EEE-221", "Signals And Systems", "EE", 3, True),
            ("EE-212", "Electrical Machines", "EE", 3, False),
            ("MSC-207", "Engineering Economics", "MSS", 3, False),
        ],
        5: [
            ("EE-301", "Microprocessor And Microcontroller Systems", "EE", 3, True),
            ("EE-302", "Communication Systems", "EE", 3, False),
            ("EE-303", "Power Distribution And Utilization", "EE", 3, False),
        ],
        6: [
            ("EE-311", "Linear Control Systems", "EE", 3, True),
            ("EE-312", "Power Electronics", "EE", 3, False),
            ("EE-313", "Digital Signal Processing", "EE", 3, False),
        ],
        7: [
            ("EE-401", "Power System Analysis", "EE", 3, True),
            ("EE-402", "Embedded System Design", "EE", 3, False),
            ("EE-403", "Final Year Design Project - I", "EE", 2, False),
        ],
        8: [
            ("EE-411", "Smart Grid And Renewable Energy", "EE", 3, False),
            ("EE-412", "Engineering Management", "MSS", 3, False),
            ("EE-413", "Final Year Design Project - II", "EE", 2, False),
        ],
    }
    for sem, items in bee_curricula.items():
        sec_id = f"SEC-BEE-{sem}A"
        for code, title, dept, cr, has_lab in items:
            add_course(code, title, dept, cr, 0, cr, 1, False, pick_inst(dept), sec_id, "BEE", sem)
            if has_lab:
                add_course(f"{code} (P)", title, dept, 0, 1, 1, 3, True, pick_inst(dept), sec_id, "BEE", sem)

    # ------------------------------------------------------------------
    # 4. BS Computer Engineering Technology (BCET) — Semesters I to VIII
    # ------------------------------------------------------------------
    bcet_curricula: dict[int, list[tuple[str, str, str, int, bool]]] = {
        1: [
            ("ET-101", "Applied Electricity And Magnetism", "ET", 3, True),
            ("ET-102", "Structured Programming Technology", "CS", 3, False),
            ("ET-103", "Technical English", "MSS", 2, False),
        ],
        2: [
            ("ET-111", "Applied Electronics Technology", "ET", 3, True),
            ("ET-112", "Applied Mathematics", "CS", 3, False),
            ("ET-113", "Workshop Practice And CAD", "ET", 2, False),
        ],
        3: [
            ("ETE-211", "Digital Logic Design Technology", "ET", 3, True),
            ("ET-202", "Object Oriented Technology", "CS", 3, False),
            ("ET-203", "Data Communication Fundamentals", "ET", 3, False),
        ],
        4: [
            ("ET-212", "Computer Architecture Technology", "ET", 3, False),
            ("ET-213", "Microcontroller Interfacing", "ET", 3, True),
            ("ET-214", "Database Applications", "CS", 3, False),
        ],
        5: [
            ("ET-301", "Network Administration And Routing", "ET", 3, True),
            ("ET-302", "Industrial Automation And PLC", "ET", 3, False),
            ("ET-303", "Operating Systems Administration", "CS", 3, False),
        ],
        6: [
            ("ET-311", "IoT And Sensor Networks", "ET", 3, True),
            ("ET-312", "Cloud Infrastructure Technology", "CS", 3, False),
            ("ET-313", "Project Management For Technologists", "MSS", 3, False),
        ],
        7: [
            ("ET-401", "Cyber Physical Systems", "ET", 3, False),
            ("ET-402", "Enterprise Systems Security", "CS", 3, False),
            ("ET-403", "Technology Capstone Project - I", "ET", 2, False),
        ],
        8: [
            ("ET-411", "Supervised Industrial Training Seminar", "ET", 2, False),
            ("ET-412", "Technology Entrepreneurship", "MSS", 3, False),
            ("ET-413", "Technology Capstone Project - II", "ET", 2, False),
        ],
    }
    for sem, items in bcet_curricula.items():
        sec_id = f"SEC-BCET-{sem}A"
        for code, title, dept, cr, has_lab in items:
            add_course(code, title, dept, cr, 0, cr, 1, False, pick_inst(dept), sec_id, "BS CET", sem)
            if has_lab:
                add_course(f"{code} (P)", title, dept, 0, 1, 1, 3, True, pick_inst(dept), sec_id, "BS CET", sem)

    # ------------------------------------------------------------------
    # 5. Bachelor of Business Administration (BBA) — Semesters I to VIII
    # ------------------------------------------------------------------
    bba_curricula: dict[int, list[tuple[str, str, str, int, bool]]] = {
        1: [
            ("BA-101", "Principles Of Accounting", "MSS", 3, False),
            ("BA-102", "Microeconomics", "MSS", 3, False),
            ("BA-103", "Business Communication", "MSS", 3, False),
        ],
        2: [
            ("BA-111", "Financial Accounting", "MSS", 3, False),
            ("BA-112", "Macroeconomics", "MSS", 3, False),
            ("BA-113", "Business Mathematics And Statistics", "MSS", 3, False),
        ],
        3: [
            ("BA-201", "Principles Of Marketing", "MSS", 3, False),
            ("BA-202", "Cost And Management Accounting", "MSS", 3, False),
            ("BA-203", "Organizational Behavior", "MSS", 3, False),
        ],
        4: [
            ("BA-211", "Financial Management", "MSS", 3, False),
            ("BA-212", "Human Resource Management", "MSS", 3, False),
            ("BA-213", "Management Information Systems", "CS", 3, False),
        ],
        5: [
            ("BA-301", "Marketing Management", "MSS", 3, False),
            ("BA-302", "Business Research Methods", "MSS", 3, False),
            ("BA-303", "Operations And Supply Chain Management", "MSS", 3, False),
        ],
        6: [
            ("BA-311", "Corporate Finance", "MSS", 3, False),
            ("BA-312", "Digital Marketing And Analytics", "MSS", 3, False),
            ("BA-313", "Business Law And Ethics", "MSS", 3, False),
        ],
        7: [
            ("BA-401", "Strategic Management", "MSS", 3, False),
            ("BA-402", "Entrepreneurship And Venture Creation", "MSS", 3, False),
            ("BA-403", "International Business", "MSS", 3, False),
        ],
        8: [
            ("BA-411", "Investment And Portfolio Management", "MSS", 3, False),
            ("BA-412", "Corporate Governance", "MSS", 3, False),
            ("BA-413", "Business Capstone Project", "MSS", 3, False),
        ],
    }
    for sem, items in bba_curricula.items():
        sec_id = f"SEC-BBA-{sem}A"
        for code, title, dept, cr, has_lab in items:
            add_course(code, title, dept, cr, 0, cr, 1, False, pick_inst(dept), sec_id, "BBA", sem)

    # Assemble SchoolDataset and verify integrity + generate full university timetable
    base_payload: dict[str, object] = {
        "metadata": {"schema_version": "1.0", "active_term": "Fall 2026"},
        "departments": departments,
        "instructors": instructors,
        "classrooms": classrooms,
        "sections": sections,
        "timeslots": timeslots,
        "courses": courses,
    }
    ds = SchoolDataset.from_dict(base_payload)
    integrity_errors = ds.validate_integrity()
    assert not integrity_errors, f"Dataset integrity errors: {integrity_errors}"

    # Verify zero placeholder names
    for inst in ds.instructors.values():
        assert "Faculty 0" not in inst.full_name and "Faculty 1" not in inst.full_name, (
            f"Placeholder name found: {inst.full_name}"
        )

    t0 = time.perf_counter()
    sched_res = Scheduler().generate_with_report(
        ds, term_name="Fall 2026", timetable_id="TT-FALL2026-ALL"
    )
    elapsed = time.perf_counter() - t0
    assert sched_res.success, (
        f"Full-university schedule failed! unscheduled={sched_res.unscheduled[:5]}, "
        f"conflicts={sched_res.conflicts[:5]}"
    )
    all_tt = sched_res.timetable
    all_tt.status = TimetableStatus.VALID
    all_tt.audit_log = [
        {
            "timestamp": "2026-12-30T12:00:00",
            "source": "SCHEDULER",
            "action": "SEED",
            "summary": (
                f"Complete Fall 2026 UIT University timetable across all 5 programs "
                f"and Semesters I-VIII ({len(sections)} sections, {len(all_tt.entries)} sessions, 0 conflicts)"
            ),
        }
    ]

    # Exact official Fall 2026 BSSE-VI-A reference sheet
    ref_tt = {
        "timetable_id": "TT-FALL2026-REF",
        "term_name": "Fall 2026",
        "status": "VALID",
        "last_modified": "2026-12-28T10:00:00",
        "entries": [
            {"entry_id": "ENT-001", "course_code": "CSE-304", "instructor_id": "FAC-CS-01", "room_id": "RM-R303", "slot_id": "MON-P1", "offering_tag": "Fall 2026-24SP-BS SE-CSE-304-A-8747", "is_locked": False},
            {"entry_id": "ENT-002", "course_code": "CSE-304", "instructor_id": "FAC-CS-01", "room_id": "RM-R303", "slot_id": "MON-P2", "offering_tag": "Fall 2026-24SP-BS SE-CSE-304-A-8747", "is_locked": False},
            {"entry_id": "ENT-003", "course_code": "CSE-304", "instructor_id": "FAC-CS-01", "room_id": "RM-R303", "slot_id": "MON-P3", "offering_tag": "Fall 2026-24SP-BS SE-CSE-304-A-8747", "is_locked": False},
            {"entry_id": "ENT-004", "course_code": "CSC-315", "instructor_id": "FAC-CS-02", "room_id": "RM-R303", "slot_id": "MON-P4", "offering_tag": "Fall 2026-24SP-BS SE-CSC-315-A-8750", "is_locked": False},
            {"entry_id": "ENT-005", "course_code": "CSE-301 (P)", "instructor_id": "FAC-CS-09", "room_id": "RM-CSLAB", "slot_id": "MON-LAB-01", "offering_tag": "Fall 2026-24SP-BS SE-CSE-301 (P)-A-8752", "is_locked": False},
            {"entry_id": "ENT-006", "course_code": "CNS-302", "instructor_id": "FAC-CS-03", "room_id": "RM-R302", "slot_id": "THU-P1", "offering_tag": "Fall 2026-24SP-BS SE-CNS-302-A-8755", "is_locked": False},
            {"entry_id": "ENT-007", "course_code": "CNS-302", "instructor_id": "FAC-CS-03", "room_id": "RM-R302", "slot_id": "THU-P2", "offering_tag": "Fall 2026-24SP-BS SE-CNS-302-A-8755", "is_locked": False},
            {"entry_id": "ENT-008", "course_code": "CNS-302", "instructor_id": "FAC-CS-03", "room_id": "RM-R302", "slot_id": "THU-P3", "offering_tag": "Fall 2026-24SP-BS SE-CNS-302-A-8755", "is_locked": False},
            {"entry_id": "ENT-009", "course_code": "CSC-315", "instructor_id": "FAC-CS-02", "room_id": "RM-R401", "slot_id": "THU-P6", "offering_tag": "Fall 2026-24SP-BS SE-CSC-315-A-8750", "is_locked": False},
            {"entry_id": "ENT-010", "course_code": "CSC-315", "instructor_id": "FAC-CS-02", "room_id": "RM-R401", "slot_id": "THU-P7", "offering_tag": "Fall 2026-24SP-BS SE-CSC-315-A-8750", "is_locked": False},
            {"entry_id": "ENT-011", "course_code": "CSE-301", "instructor_id": "FAC-CS-05", "room_id": "RM-CLLIB", "slot_id": "THU-P8", "offering_tag": "Fall 2026-24SP-BS SE-CSE-301-A-8759", "is_locked": False},
            {"entry_id": "ENT-012", "course_code": "CSE-301", "instructor_id": "FAC-CS-05", "room_id": "RM-CLLIB", "slot_id": "THU-P9", "offering_tag": "Fall 2026-24SP-BS SE-CSE-301-A-8759", "is_locked": False},
            {"entry_id": "ENT-013", "course_code": "CSC-302", "instructor_id": "FAC-CS-04", "room_id": "RM-CLII", "slot_id": "SAT-P1", "offering_tag": "Fall 2026-24SP-BS SE-CSC-302-A-8760", "is_locked": False},
            {"entry_id": "ENT-014", "course_code": "CSC-302", "instructor_id": "FAC-CS-04", "room_id": "RM-CLII", "slot_id": "SAT-P2", "offering_tag": "Fall 2026-24SP-BS SE-CSC-302-A-8760", "is_locked": False},
            {"entry_id": "ENT-015", "course_code": "CSC-302", "instructor_id": "FAC-CS-04", "room_id": "RM-CLII", "slot_id": "SAT-P3", "offering_tag": "Fall 2026-24SP-BS SE-CSC-302-A-8760", "is_locked": False},
            {"entry_id": "ENT-016", "course_code": "MSC-203", "instructor_id": "FAC-MSS-01", "room_id": "RM-R301", "slot_id": "SAT-P5", "offering_tag": "Fall 2026-24SP-BS SE-MSC-203-A-8763", "is_locked": False},
            {"entry_id": "ENT-017", "course_code": "MSC-203", "instructor_id": "FAC-MSS-01", "room_id": "RM-R301", "slot_id": "SAT-P6", "offering_tag": "Fall 2026-24SP-BS SE-MSC-203-A-8763", "is_locked": False},
            {"entry_id": "ENT-018", "course_code": "MSC-203", "instructor_id": "FAC-MSS-01", "room_id": "RM-R202", "slot_id": "SAT-P7", "offering_tag": "Fall 2026-24SP-BS SE-MSC-203-A-8763", "is_locked": False},
        ],
        "audit_log": [
            {
                "timestamp": "2026-12-28T10:00:00",
                "source": "SYSTEM",
                "action": "SEED",
                "summary": "Official Fall 2026 UIT BSSE-6A reference timetable",
            }
        ],
    }

    # Exact conflict-demonstration timetable triggering all 6 classic conflict types
    demo_tt = {
        "timetable_id": "TT-DEMO-CONFLICT",
        "term_name": "Fall 2026",
        "status": "DRAFT",
        "last_modified": "2026-12-28T10:05:00",
        "entries": [
            {"entry_id": "ENT-001", "course_code": "CSE-304", "instructor_id": "FAC-CS-01", "room_id": "RM-R303", "slot_id": "MON-P1", "offering_tag": "Fall 2026-24SP-BS SE-CSE-304-A-8747", "is_locked": False},
            {"entry_id": "ENT-002", "course_code": "CSE-304", "instructor_id": "FAC-CS-01", "room_id": "RM-R303", "slot_id": "MON-P2", "offering_tag": "Fall 2026-24SP-BS SE-CSE-304-A-8747", "is_locked": False},
            {"entry_id": "ENT-003", "course_code": "CSE-304", "instructor_id": "FAC-CS-01", "room_id": "RM-R303", "slot_id": "MON-P3", "offering_tag": "Fall 2026-24SP-BS SE-CSE-304-A-8747", "is_locked": False},
            {"entry_id": "ENT-004", "course_code": "CSC-315", "instructor_id": "FAC-CS-02", "room_id": "RM-R303", "slot_id": "MON-P3", "offering_tag": "Fall 2026-24SP-BS SE-CSC-315-A-8750", "is_locked": False},
            {"entry_id": "ENT-005", "course_code": "CSE-301 (P)", "instructor_id": "FAC-CS-09", "room_id": "RM-R401", "slot_id": "MON-LAB-01", "offering_tag": "Fall 2026-24SP-BS SE-CSE-301 (P)-A-8752", "is_locked": False},
            {"entry_id": "ENT-006", "course_code": "CNS-302", "instructor_id": "FAC-CS-03", "room_id": "RM-R105", "slot_id": "THU-P1", "offering_tag": "Fall 2026-24SP-BS SE-CNS-302-A-8755", "is_locked": False},
            {"entry_id": "ENT-007", "course_code": "CNS-302", "instructor_id": "FAC-CS-03", "room_id": "RM-R302", "slot_id": "THU-P2", "offering_tag": "Fall 2026-24SP-BS SE-CNS-302-A-8755", "is_locked": False},
            {"entry_id": "ENT-008", "course_code": "CNS-302", "instructor_id": "FAC-CS-03", "room_id": "RM-R302", "slot_id": "THU-P3", "offering_tag": "Fall 2026-24SP-BS SE-CNS-302-A-8755", "is_locked": False},
            {"entry_id": "ENT-009", "course_code": "CSC-315", "instructor_id": "FAC-CS-02", "room_id": "RM-R401", "slot_id": "THU-P6", "offering_tag": "Fall 2026-24SP-BS SE-CSC-315-A-8750", "is_locked": False},
            {"entry_id": "ENT-010", "course_code": "CSC-315", "instructor_id": "FAC-CS-02", "room_id": "RM-R401", "slot_id": "THU-P7", "offering_tag": "Fall 2026-24SP-BS SE-CSC-315-A-8750", "is_locked": False},
            {"entry_id": "ENT-011", "course_code": "CSE-301", "instructor_id": "FAC-CS-05", "room_id": "RM-CLLIB", "slot_id": "MON-P8", "offering_tag": "Fall 2026-24SP-BS SE-CSE-301-A-8759", "is_locked": False},
            {"entry_id": "ENT-012", "course_code": "CSE-301", "instructor_id": "FAC-CS-05", "room_id": "RM-CLLIB", "slot_id": "THU-P9", "offering_tag": "Fall 2026-24SP-BS SE-CSE-301-A-8759", "is_locked": False},
            {"entry_id": "ENT-013", "course_code": "CSC-302", "instructor_id": "FAC-CS-04", "room_id": "RM-CLII", "slot_id": "SAT-P1", "offering_tag": "Fall 2026-24SP-BS SE-CSC-302-A-8760", "is_locked": False},
            {"entry_id": "ENT-014", "course_code": "CSC-302", "instructor_id": "FAC-CS-04", "room_id": "RM-CLII", "slot_id": "SAT-P2", "offering_tag": "Fall 2026-24SP-BS SE-CSC-302-A-8760", "is_locked": False},
            {"entry_id": "ENT-015", "course_code": "CSC-302", "instructor_id": "FAC-CS-04", "room_id": "RM-CLII", "slot_id": "SAT-P3", "offering_tag": "Fall 2026-24SP-BS SE-CSC-302-A-8760", "is_locked": False},
            {"entry_id": "ENT-016", "course_code": "MSC-203", "instructor_id": "FAC-MSS-01", "room_id": "RM-R301", "slot_id": "SAT-P5", "offering_tag": "Fall 2026-24SP-BS SE-MSC-203-A-8763", "is_locked": False},
            {"entry_id": "ENT-017", "course_code": "MSC-203", "instructor_id": "FAC-MSS-01", "room_id": "RM-R301", "slot_id": "SAT-P6", "offering_tag": "Fall 2026-24SP-BS SE-MSC-203-A-8763", "is_locked": False},
            {"entry_id": "ENT-018", "course_code": "MSC-203", "instructor_id": "FAC-MSS-01", "room_id": "RM-R202", "slot_id": "SAT-P7", "offering_tag": "Fall 2026-24SP-BS SE-MSC-203-A-8763", "is_locked": False},
            {"entry_id": "ENT-019", "course_code": "CNS-402", "instructor_id": "FAC-CS-03", "room_id": "RM-R401", "slot_id": "THU-P2", "offering_tag": "Fall 2026-24SP-BS CS-CNS-402-A-8801", "is_locked": False},
        ],
        "audit_log": [
            {
                "timestamp": "2026-12-28T10:05:00",
                "source": "SYSTEM",
                "action": "SEED",
                "summary": "Demo conflict timetable illustrating all 6 hard-constraint violations",
            }
        ],
    }

    validator = ConflictValidator()
    assert validator.validate_timetable(Timetable.from_dict(ref_tt), ds) == []
    assert len(validator.validate_timetable(Timetable.from_dict(demo_tt), ds)) >= 6
    assert validator.validate_timetable(all_tt, ds) == []

    base_payload["timetables"] = [all_tt.to_dict(), ref_tt, demo_tt]
    print(
        f"Built UIT seed cleanly in {elapsed:.3f}s: "
        f"{len(departments)} depts, {len(instructors)} real UIT faculty, "
        f"{len(classrooms)} rooms/labs, {len(sections)} sections (5 programs x 8 sems), "
        f"{len(courses)} courses, {len(all_tt.entries)} scheduled sessions (0 conflicts)."
    )
    return base_payload


def main() -> int:
    payload = build_seed()
    dest = PROJECT_ROOT / "data" / "uitu_seed_data.json"
    dest.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {dest} ({dest.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
