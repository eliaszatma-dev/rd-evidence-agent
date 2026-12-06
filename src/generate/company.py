"""Fixed facts about Helio Silicon BV, a FICTIONAL chip-design startup.

Every name, role and number in this file is invented. Change this file to
change the company; the generator only reads from it.
"""

from datetime import date

SEED = 20260701  # fixed seed: same seed -> byte-identical data

PERIOD_START = date(2026, 7, 1)
PERIOD_END = date(2026, 12, 31)

# Dutch public holidays in and just after the period. Boxing Day 2026 falls on
# a Saturday, so Christmas Day is the only weekday holiday in the period.
# New Year's Day 2027 matters only for counting confirmation deadlines.
PUBLIC_HOLIDAYS = {
    date(2026, 12, 25): "Christmas Day",
    date(2026, 12, 26): "Boxing Day",
    date(2027, 1, 1): "New Year's Day",
}

# (project_id, name, is_wbso, applied-for R&D hours for the period)
PROJECTS = [
    ("P1", "Memory interface verification", True, 7000),
    ("P2", "Compiler for the SIMD processor array", True, 4300),
    ("P3", "Thermal behaviour of advanced packaging", True, 4500),
    ("P9", "Customer demo preparation", False, 0),
]
WBSO_PROJECTS = [p[0] for p in PROJECTS if p[2]]

# (person_id, name, role, team, is_rd, weekly hours, main project,
#  secondary project, also does legitimate P9 demo work)
PEOPLE = [
    ("E01", "Sanne Verhoek", "Founder & CEO", "management", False, 40, "", "", False),
    ("E02", "Joris Kampstra", "Finance manager", "finance", False, 36, "", "", False),
    ("E03", "Lotte Brinkhuis", "People & HR lead", "people", False, 32, "", "", False),
    ("E04", "Ruben Okafor-Smit", "Sales lead", "sales", False, 40, "P9", "", True),
    ("E05", "Ilse Dekkerman", "Office manager", "office", False, 32, "", "", False),
    ("E06", "Daan Hoefnagel", "Senior design engineer", "design", True, 40, "P1", "P3", True),
    ("E07", "Noor El Amrani", "Design engineer", "design", True, 36, "P1", "P2", False),
    ("E08", "Thijs Vermeulenkamp", "Design engineer", "design", True, 40, "P2", "P1", False),
    ("E09", "Mila Rozendaal", "Design engineer", "design", True, 32, "P3", "P1", False),
    ("E10", "Bram Tjoeng", "Design engineer", "design", True, 40, "P1", "P3", False),
    ("E11", "Yara Schippers", "Lead verification engineer", "verification", True, 40, "P1", "P2", False),
    ("E12", "Sem Overgaauw", "Verification engineer", "verification", True, 40, "P1", "P3", True),
    ("E13", "Eva Lindqvist-de Wit", "Verification engineer", "verification", True, 32, "P1", "P2", False),
    ("E14", "Luuk Haverkort", "Verification engineer", "verification", True, 36, "P1", "P3", False),
    ("E15", "Fenna Bosveld", "Verification engineer", "verification", True, 40, "P1", "P2", False),
    ("E16", "Arjun Mehta-Visser", "Lead compiler engineer", "compiler", True, 40, "P2", "P1", False),
    ("E17", "Jesse Kroonenberg", "Compiler engineer", "compiler", True, 40, "P2", "P1", True),
    ("E18", "Tess van Oorschot", "Compiler engineer", "compiler", True, 32, "P2", "P1", False),
    ("E19", "Milan Hoekstra-Bos", "Software engineer", "compiler", True, 36, "P2", "P3", False),
    ("E20", "Zoe Plantinga", "Software engineer", "compiler", True, 40, "P2", "P1", False),
    ("E21", "Stijn Wagemakers", "Lead packaging engineer", "packaging", True, 40, "P3", "P1", True),
    ("E22", "Isa Koerselman", "Packaging engineer", "packaging", True, 36, "P3", "P1", False),
    ("E23", "Gijs Valkenier", "Thermal engineer", "packaging", True, 40, "P3", "P2", False),
    ("E24", "Roos Tiemersma", "Packaging engineer", "packaging", True, 32, "P3", "P1", False),
    ("E25", "Hamza Bouwmeester", "Reliability engineer", "packaging", True, 40, "P3", "P1", False),
]

# Per-team tools for engineers.
TEAMS = {
    "design": {"repo": "rtl-core", "tools": ["logic-sim", "synthesis", "timing-analysis"], "labs": []},
    "verification": {"repo": "verif-env", "tools": ["logic-sim", "formal-verify", "coverage-merge"], "labs": []},
    "compiler": {"repo": "simd-compiler", "tools": ["compiler-regression"], "labs": []},
    "packaging": {"repo": "pkg-models", "tools": ["thermal-fea", "cfd"], "labs": ["thermal-lab", "reliability-lab"]},
}

# Short, generic work topics per project (used in titles and commit summaries).
TOPICS = {
    "P1": ["DDR PHY training sequence", "memory controller assertions", "refresh timing coverage",
           "read-leveling testbench", "ECC error injection", "write-leveling checks"],
    "P2": ["vector register allocation", "loop tiling pass", "SIMD intrinsics lowering",
           "scheduler cost model", "instruction fusion", "auto-vectoriser tests"],
    "P3": ["thermal via layout", "die-attach thermal model", "warpage simulation",
           "heat spreader options", "hotspot measurement", "interposer stress model"],
    "P9": ["customer demo board setup", "demo script", "benchmark slides for customer"],
}

# Meetings for non-R&D staff, by team.
ROLE_MEETINGS = {
    "management": ["Board prep", "Investor call", "Leadership sync", "Strategy review"],
    "finance": ["Month-end close", "Supplier invoices", "Budget review", "Payroll check"],
    "people": ["Interview: candidate", "Onboarding session", "Policy review", "Recruiter call"],
    "sales": ["Customer call", "Pipeline review", "Partner meeting", "Pricing discussion"],
    "office": ["Facilities check", "Supplier visit", "Event planning", "IT equipment order"],
}

# Planted traps: exact number of person-days per type (one trap per person-day).
# 165 traps in total, about 5% of the 3,275 working person-days.
TRAP_COUNTS = {
    "leave_with_rd": 25,           # R&D evidence on a holiday or sick day
    "non_rd_tagged_rd": 30,        # hiring / all-hands / sales demo / training tagged as a WBSO project
    "p9_mixed": 25,                # non-WBSO P9 work mixed into an R&D day, untagged or tagged WBSO
    "missing_confirmation": 25,    # day not confirmed within 10 working days
    "duplicate_event": 25,         # same calendar event appears twice
    "over_contracted": 20,         # evidence adds up to more than contracted hours
    "weekend_no_evidence": 15,     # weekend R&D calendar block with nothing behind it
}

CONFIRMATION_DEADLINE_WORKING_DAYS = 10
