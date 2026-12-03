#!/usr/bin/env python3
"""NU Result Checker — Termux tool by Md Hasan Mahmud.

Looks up NU Honours 1st Year 2025 results (Govt. B.M. College, Barishal)
by Exam Roll + Registration No.

Data source: https://mhasanm828.github.io/bm-college-results-2025/
(per-subject results.json files). The repo also bundles ALL published
subjects' data as .txt files in the data/ folder (same JSON content),
so the tool works offline right after git clone — no download needed.
New subjects appear on the website as they are published — run menu
3 (Refresh data) to get the newest data.

Usage:
    python nu_result.py

Menu:
    1 = Check all students from students.txt (batch)
    2 = Single lookup (type roll,reg)
    3 = Refresh data (re-download all results.json)
    4 = Save a result YOU checked on the portal (manual entry)
    5 = Update ONE department (by number or name) + show status
    6 = Push a FINISHED department to the website (needs GitHub token)
    0 = Exit

students.txt format — one student per line:
    roll,reg
    Example: 5057157,24223043888
Lines starting with # are ignored. Blank lines are ignored.

Python 3, standard library only — no pip packages needed.
Terminal output is English only (Bangla renders broken in Termux).
"""

import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request

SITE = "https://mhasanm828.github.io/bm-college-results-2025/"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
STUDENTS_FILE = os.path.join(BASE_DIR, "students.txt")

BANNER = r"""
============================================================
  _   _ _   _   ____                 _ _     ____ _
 | \ | | | | | |  _ \ ___  ___ _   _| | |_  / ___| |__   ___  ___| | __
 |  \| | | | | | |_) / _ \/ __| | | | | __| | |   | '_ \ / _ \/ __| |/ /
 | |\  | |_| | |  _ <  __/\__ \ |_| | | |_  | |___| | | |  __/ (__|   <
 |_| \_|\___/  |_| \_\___||___/\__,_|_|\__|  \____|_| |_|\___|\___|_|\_\
============================================================
        NU Honours 1st Year Result Checker — 2025
            Govt. B.M. College, Barishal
============================================================"""

# Paper names + credits — ONLY from the NU official syllabus.
# Any code NOT in this map is shown as code only (title "-", credit "-").
# NOTE on code 212301: in the 2025 exam data it appears ONLY on old-syllabus
# (improvement) sheets, so it means "Introduction to Business" here.
# The new-syllabus paper "Principles of Marketing" appears as 8212351.
PAPER_NAMES = {
    # --- Old Marketing (2013-14 syllabus) ---
    "211501": ("History of the Emergence of Independent Bangladesh", 4),
    "212301": ("Introduction to Business", 4),
    "212303": ("Principles of Marketing-I", 4),
    "212305": ("Financial Accounting", 4),
    "212307": ("Principles of Management", 4),
    "212309": ("Introduction to Computer", 4),
    # --- New Marketing core (2024-25 syllabus, new 821xxxx codes) ---
    "8212351": ("Principles of Marketing", 4),
    "8212353": ("Business Environment and Sustainability", 4),
    "8212355": ("Introduction to Business", 4),
    "8212357": ("Business Communication (In English)", 4),
    "8212359": ("Business Mathematics (In English)", 4),
    "8212361": ("Microeconomics", 4),
    # --- Old Economics (2013-14 syllabus) ---
    "212201": ("Basic Microeconomics", 4),
    "212203": ("Basic Macroeconomics", 4),
    "212205": ("Basic Mathematics", 4),
    "212207": ("Basic Statistics", 4),
    # --- New Economics core (2024-25 syllabus, new 821xxxx codes) ---
    "8212251": ("Microeconomics-I", 4),
    "8212253": ("Macroeconomics-I", 4),
    "8212255": ("Mathematics for Economist-I", 4),
    "8212257": ("Statistics for Economist-I", 4),
    # --- Common old-syllabus papers ---
    "212111": ("Introduction to Social Work", 4),
    "212109": ("Introduction to Social Work", 4),
    "212009": ("Introducing Sociology", 4),
}

GRADE_POINTS = {
    "A+": 4.00, "A": 3.75, "A-": 3.50, "B+": 3.25, "B": 3.00,
    "B-": 2.75, "C+": 2.50, "C": 2.25, "D": 2.00, "F": 0.00,
    "Fail": 0.00, "Absent": None,
}


def fetch_text(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8")


def refresh_data():
    """Download index.html, find subject slugs, download each results.json."""
    print("Downloading subject list from the website...")
    try:
        home = fetch_text(SITE + "index.html")
    except (urllib.error.URLError, OSError) as e:
        print("ERROR: could not reach the website: %s" % e)
        print("Check internet and try again.")
        return 0
    slugs = sorted(set(re.findall(r'href="([a-z0-9-]+)/"', home)))
    if not slugs:
        print("ERROR: no subjects found on the website.")
        return 0
    os.makedirs(DATA_DIR, exist_ok=True)
    ok = 0
    for slug in slugs:
        try:
            text = fetch_text(SITE + slug + "/results.json")
            data = json.loads(text)
            with open(os.path.join(DATA_DIR, slug + ".json"), "w",
                      encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False)
            n = len(data.get("students", []))
            print("  %-12s %d students" % (slug, n))
            ok += 1
        except (urllib.error.URLError, OSError, ValueError) as e:
            print("  %-12s FAILED (%s)" % (slug, e))
    print("Refreshed %d/%d subjects." % (ok, len(slugs)))
    return ok


def load_cache():
    """Load all cached subjects. Returns (subjects, by_reg, by_roll).
    Reads both .json (downloaded by Refresh) and .txt files bundled
    in the repo's data/ folder (same JSON content, .txt extension)."""
    subjects = []
    by_reg = {}
    by_roll = {}
    if not os.path.isdir(DATA_DIR):
        return subjects, by_reg, by_roll
    for fname in sorted(os.listdir(DATA_DIR)):
        if not fname.endswith((".json", ".txt")):
            continue
        try:
            with open(os.path.join(DATA_DIR, fname), encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        subjects.append(data)
        for st in data.get("students", []):
            if st.get("reg"):
                by_reg[str(st["reg"])] = (data, st)
            if st.get("roll"):
                by_roll[str(st["roll"])] = (data, st)
    return subjects, by_reg, by_roll


def ensure_data():
    """Make sure data is cached; download on first run."""
    subjects, by_reg, by_roll = load_cache()
    if subjects:
        return subjects, by_reg, by_roll
    print("No result data yet — downloading for the first time...")
    refresh_data()
    return load_cache()


def format_result(data, st):
    """NU online-result-sheet style, plain ASCII, English only."""
    meta = data.get("meta", {})
    subject = meta.get("subject", "?")
    lines = []
    lines.append("=" * 60)
    lines.append("            National University, Bangladesh")
    lines.append("     Bachelor Degree (Honours) Examination - 2025")
    lines.append("                  ONLINE RESULT SHEET")
    lines.append("=" * 60)
    lines.append("Exam Roll      : %s" % st.get("roll", "-"))
    lines.append("Registration No: %s" % st.get("reg", "-"))
    lines.append("Session        : %s" % st.get("session", "-"))
    lines.append("Name of Student: %s" % st.get("name", "-"))
    lines.append("College        : (1101) GOVT. B. M. COLLEGE, BARISHAL")
    lines.append("Subject        : %s" % subject)
    lines.append("Exam Year      : 2025")
    lines.append("")

    result = st.get("result", "")
    partial = bool(st.get("partial"))
    if result == "Registration not found" or st.get("error"):
        lines.append("RESULT NOT FOUND ON PORTAL")
        lines.append("The portal said 'Registration not found' for this")
        lines.append("student. Try again later — the portal is flaky")
        lines.append("and often finds the same student on retry.")
        lines.append("=" * 60)
        return "\n".join(lines)

    if partial:
        lines.append("1st Year - Improvement - Exam 2025")
    else:
        lines.append("1st Year - Attempt 1 - Exam 2025 [%s]" %
                     ("PASSED" if result == "Promoted" else result.upper()))
    lines.append("-" * 60)
    lines.append("%-10s %-38s %-6s %s" % ("Code", "Course Title", "Credit", "Grade"))
    lines.append("-" * 60)
    for g in st.get("grades", []):
        code = str(g.get("code", ""))
        grade = str(g.get("grade", ""))
        title, credit = PAPER_NAMES.get(code, ("-", "-"))
        lines.append("%-10s %-38s %-6s %s" % (code, title, credit, grade))
    lines.append("-" * 60)
    gpa = st.get("gpa")
    if partial:
        gpa_txt = ("%.2f" % gpa) if gpa is not None else "-"
        lines.append("GPA (partial, improvement papers only): %s" % gpa_txt)
        lines.append("Status: Not shown (improvement papers only)")
    else:
        gpa_txt = ("%.2f" % gpa) if gpa is not None else "-"
        lines.append("GPA: %s   Status: %s" % (gpa_txt, result))
    failed = st.get("failed") or []
    if failed:
        lines.append("Failed papers: %s" % ", ".join(str(c) for c in failed))
    if st.get("notes"):
        lines.append("Note: %s" % st["notes"])
    lines.append("=" * 60)
    return "\n".join(lines)


def find_student(by_reg, by_roll, roll, reg):
    if reg and str(reg) in by_reg:
        return by_reg[str(reg)]
    if roll and str(roll) in by_roll:
        return by_roll[str(roll)]
    return None


def parse_line(line):
    """Parse one students.txt line. Returns (roll, reg) or None."""
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    parts = [p.strip() for p in line.split(",")]
    parts = [p for p in parts if p]
    if len(parts) >= 2:
        return parts[0], parts[1]
    if len(parts) == 1:
        return parts[0], parts[0]  # single number: try as roll and as reg
    return None


def read_students_file():
    entries = []
    if not os.path.isfile(STUDENTS_FILE):
        print("students.txt not found. Create it with one student per line:")
        print("    roll,reg")
        print("Example: 5057157,24223043888")
        return entries
    with open(STUDENTS_FILE, encoding="utf-8") as f:
        for line in f:
            parsed = parse_line(line)
            if parsed:
                entries.append(parsed)
    return entries


def check_batch():
    entries = read_students_file()
    if not entries:
        print("No students in students.txt.")
        print("Add lines like: 5057157,24223043888")
        return
    _, by_reg, by_roll = ensure_data()
    found = 0
    not_found = 0
    for roll, reg in entries:
        hit = find_student(by_reg, by_roll, roll, reg)
        if hit is None:
            print("=" * 60)
            print("Roll: %s   Reg: %s" % (roll, reg))
            print("NOT FOUND — no result for this roll/reg in the")
            print("downloaded data. Try again later (portal is flaky).")
            print("=" * 60)
            not_found += 1
        else:
            data, st = hit
            print(format_result(data, st))
            found += 1
        print("")
    print("Checked %d | Found %d | Not found %d" % (len(entries), found, not_found))


def check_single():
    _, by_reg, by_roll = ensure_data()
    raw = input("Enter roll,reg (example: 5057157,24223043888): ").strip()
    if not raw:
        print("Nothing entered.")
        return
    parsed = parse_line(raw)
    if not parsed:
        print("Could not read that. Use the format: roll,reg")
        return
    roll, reg = parsed
    hit = find_student(by_reg, by_roll, roll, reg)
    if hit is None:
        print("=" * 60)
        print("Roll: %s   Reg: %s" % (roll, reg))
        print("NOT FOUND — no result for this roll/reg in the")
        print("downloaded data. Try again later (portal is flaky).")
        print("=" * 60)
    else:
        data, st = hit
        print(format_result(data, st))


# slug -> (English subject name, subject code)
SUBJECTS = {
    "marketing": ("Marketing", "23"),
    "bangla": ("Bengali", "10"),
    "english": ("English", "11"),
    "accounting": ("Accounting", "25"),
    "management": ("Management", "26"),
    "economics": ("Economics", "22"),
    "social-work": ("Social Work", "21"),
    "islamic-history": ("Islamic History & Culture", "16"),
    "sociology": ("Sociology", "20"),
    "political-science": ("Political Science", "19"),
    "history": ("History", "15"),
    "zoology": ("Zoology", "31"),
    "soil-science": ("Soil Science", "33"),
    "philosophy": ("Philosophy", "17"),
    "botany": ("Botany", "30"),
    "finance-banking": ("Finance & Banking", "24"),
    "chemistry": ("Chemistry", "28"),
    "physics": ("Physics", "27"),
    "islamic-studies": ("Islamic Studies", "18"),
    "statistics": ("Statistics", "36"),
    "sanskrit": ("Sanskrit", "13"),
}


def compute_gpa(grades):
    """Mean grade points over graded papers. Absent is excluded.
    Returns None when no paper has a grade (all Absent)."""
    total = 0.0
    count = 0
    for g in grades:
        pts = GRADE_POINTS.get(g["grade"])
        if pts is None:
            continue
        total += pts
        count += 1
    if count == 0:
        return None
    return round(total / count, 2)


def load_subject_file(slug):
    """Load data/<slug>.txt (or .json) if it exists, else None."""
    for ext in (".txt", ".json"):
        path = os.path.join(DATA_DIR, slug + ext)
        if os.path.isfile(path):
            try:
                with open(path, encoding="utf-8") as f:
                    return json.load(f)
            except (OSError, ValueError):
                return None
    return None


def save_subject_file(slug, data):
    os.makedirs(DATA_DIR, exist_ok=True)
    path = os.path.join(DATA_DIR, slug + ".txt")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    return path


def add_manual():
    """Menu 4 — save a result YOU checked on result.nu.ac.bd.

    Workflow: check the student on the portal in your phone browser,
    then type exactly what the sheet shows here. The tool computes the
    GPA the same way as the website and saves the student into
    data/<subject>.txt. Send that file to Muse to push it to GitHub.
    NEVER invent a grade — copy only what the portal sheet shows.
    """
    print("Save a result you checked on the portal.")
    print("Subjects: " + ", ".join(sorted(SUBJECTS)))
    slug = input("Subject (example: sociology): ").strip().lower()
    if slug not in SUBJECTS:
        print("Unknown subject. Use one of: " + ", ".join(sorted(SUBJECTS)))
        return
    name_en, code = SUBJECTS[slug]
    stype = input("Type: REG, IRR or IMP? ").strip().upper()
    if stype not in ("REG", "IRR", "IMP"):
        print("Type must be REG, IRR or IMP.")
        return
    session = input("Session year (example: 2024-25): ").strip()
    if not session:
        session = "2024-25"
    roll = input("Exam Roll: ").strip()
    reg = input("Registration No: ").strip()
    name = input("Name exactly as on the sheet: ").strip()
    if not (roll and reg and name):
        print("Roll, Registration No and Name are all required.")
        return
    if stype == "IMP":
        result = "Not shown"
        print("IMP student: status is Not shown (improvement papers only).")
    else:
        result = input("Status (Promoted / Not Promoted / Conditional Promoted): ").strip()
        if result not in ("Promoted", "Not Promoted", "Conditional Promoted"):
            print("Status must be Promoted, Not Promoted or Conditional Promoted.")
            return
    raw = input("Grades as code:grade,code:grade (example: 8211571:C,8212059:B): ").strip()
    grades = []
    for part in raw.split(","):
        part = part.strip()
        if not part or ":" not in part:
            continue
        c, g = part.split(":", 1)
        grades.append({"code": c.strip(), "grade": g.strip()})
    if not grades:
        print("No grades entered. Nothing saved.")
        return
    bad = [g["grade"] for g in grades if g["grade"] not in GRADE_POINTS]
    if bad:
        print("Unknown grade(s): %s. Use A+, A, A-, B+, B, B-, C+, C, D, Fail, Absent." % ", ".join(bad))
        return
    partial = (stype == "IMP")
    gpa = compute_gpa(grades)
    failed = [g["code"] for g in grades if g["grade"] == "Fail"]
    absent = [g["code"] for g in grades if g["grade"] == "Absent"]
    notes = ""
    if partial:
        notes = "IMP - improvement papers only; status not shown on sheet"
    elif absent:
        notes = "Absent: " + ",".join(absent)
    data = load_subject_file(slug)
    if data is None:
        from datetime import date
        data = {"meta": {"exam": "Honours Part-1 Examination 2025",
                         "subject": "%s (%s)" % (name_en, code),
                         "college": "Govt. B.M. College, Barishal (1101)",
                         "total": TOTALS.get(slug, 0), "loaded": 0,
                         "sample": False,
                         "generated": date.today().isoformat(),
                         "source": "result.nu.ac.bd"},
                "students": []}
    students = data.get("students", [])
    # Replace the same roll if it is already saved, else append.
    students = [s for s in students if str(s.get("roll")) != str(roll)]
    student = {"sl": len(students) + 1, "roll": roll, "reg": reg,
               "name": name, "session": "%s/%s" % (session, stype),
               "result": result, "gpa": gpa, "partial": partial,
               "failed": failed, "grades": grades, "notes": notes,
               "error": ""}
    students.append(student)
    data["students"] = students
    data["meta"]["loaded"] = len(students)
    path = save_subject_file(slug, data)
    print("")
    print("SAVED to %s (%d students in this subject now)." % (path, len(students)))
    print("Send this file to Muse and it will be pushed to GitHub.")
    print("")
    print(format_result(data, student))


# Total students per subject, from the official roll sheets.
TOTALS = {
    "marketing": 189, "bangla": 230, "english": 305, "accounting": 580,
    "management": 577, "economics": 551, "social-work": 442,
    "islamic-history": 360, "sociology": 357, "political-science": 335,
    "history": 300, "zoology": 294, "soil-science": 268,
    "philosophy": 268, "botany": 249, "finance-banking": 235,
    "chemistry": 234, "physics": 201, "islamic-studies": 152,
    "statistics": 139, "sanskrit": 31,
}
CODE_TO_SLUG = {code: slug for slug, (name, code) in SUBJECTS.items()}


def show_status():
    """Table of all 21 departments: saved students vs roll-sheet total."""
    subjects, _, _ = load_cache()
    saved = {}
    for data in subjects:
        meta = data.get("meta", {})
        subject = meta.get("subject", "?")
        rolls = saved.setdefault(subject, set())
        for st in data.get("students", []):
            rolls.add(str(st.get("roll")))
    print("")
    print("DEPARTMENT STATUS (saved / total from roll sheet)")
    print("-" * 60)
    done = 0
    for slug in sorted(SUBJECTS, key=lambda s: int(SUBJECTS[s][1])):
        name_en, code = SUBJECTS[slug]
        key = "%s (%s)" % (name_en, code)
        n = len(saved.get(key, set()))
        total = TOTALS.get(slug, 0)
        mark = "DONE" if total and n >= total else ("..." if n else "-")
        if total and n >= total:
            done += 1
        print("  %-28s %4d / %-4d %s" % (name_en, n, total, mark))
    print("-" * 60)
    print("Departments complete: %d / %d" % (done, len(SUBJECTS)))
    print("")


def update_subject():
    """Menu 5 — update ONE department by its number or name.

    Downloads that department's results from the website (if it is
    published there) and saves it. Then shows the full status table,
    so you can see which departments are done and which are left.
    Your manually saved results (menu 4) are never deleted by this.
    """
    raw = input("Department number or name (example: 20 or sociology): ").strip().lower()
    slug = None
    if raw in SUBJECTS:
        slug = raw
    elif raw in CODE_TO_SLUG:
        slug = CODE_TO_SLUG[raw]
    if not slug:
        print("Unknown department. Use the code number (10-36) or the")
        print("name, for example: 20 or sociology.")
        return
    name_en, code = SUBJECTS[slug]
    print("Updating %s (%s)..." % (name_en, code))
    try:
        text = fetch_text(SITE + slug + "/results.json")
        data = json.loads(text)
        n = len(data.get("students", []))
        os.makedirs(DATA_DIR, exist_ok=True)
        with open(os.path.join(DATA_DIR, slug + ".json"), "w",
                  encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        print("Downloaded from the website: %d students." % n)
    except (urllib.error.URLError, OSError, ValueError):
        print("Not on the website yet (or no internet).")
        print("Check it on the portal yourself and save with menu 4,")
        print("or wait for it to be published on the website.")
    local = load_subject_file(slug)
    if local:
        students = local.get("students", [])
        prom = sum(1 for s in students if s.get("result") == "Promoted")
        print("Saved on this phone: %d students (%d Promoted)." %
              (len(students), prom))
    else:
        print("No saved data for this department yet.")
    show_status()


# --- Menu 6: push a finished department to the website ---
SITE_REPO = "mhasanm828/bm-college-results-2025"
TOKEN_FILE = os.path.join(BASE_DIR, ".github_token")
TEMPLATE_FILE = os.path.join(BASE_DIR, "subject-template.html")

# Bangla subject names, as used on the subject pages.
SUBJECTS_BN = {
    "marketing": "মার্কেটিং", "bangla": "বাংলা", "english": "ইংরেজি",
    "accounting": "হিসাববিজ্ঞান", "management": "ব্যবস্থাপনা",
    "economics": "অর্থনীতি", "social-work": "সমাজকর্ম",
    "islamic-history": "ইসলামের ইতিহাস ও সংস্কৃতি",
    "sociology": "সমাজবিজ্ঞান", "political-science": "রাষ্ট্রবিজ্ঞান",
    "history": "ইতিহাস", "zoology": "প্রাণিবিদ্যা",
    "soil-science": "মৃত্তিকা বিজ্ঞান", "philosophy": "দর্শন",
    "botany": "উদ্ভিদবিদ্যা", "finance-banking": "ফিন্যান্স ও ব্যাংকিং",
    "chemistry": "রসায়ন", "physics": "পদার্থবিদ্যা",
    "islamic-studies": "ইসলামিক স্টাডিজ", "statistics": "পরিসংখ্যান",
    "sanskrit": "সংস্কৃত",
}
# Exam centre, in Bangla, as shown on the subject page.
# Only these three are known from the roll sheets; the rest show no centre.
CENTRE_BN = {
    "marketing": "কেন্দ্র: ১৬৩ — বরিশাল সরকারি মহিলা কলেজ, বরিশাল",
    "economics": "কেন্দ্র: ১৬২ — সরকারি সৈয়দ হাতেম আলী কলেজ, বরিশাল",
    "social-work": "কেন্দ্র: ১৬২ — সরকারি সৈয়দ হাতেম আলী কলেজ, বরিশাল",
}
TEMPLATE_CENTRE = "কেন্দ্র: ১৬৩ — বরিশাল সরকারি মহিলা কলেজ, বরিশাল"
# Subject names exactly as on the roll sheets (home page cards).
HOME_NAMES = {
    "marketing": "MARKETING", "bangla": "BANGLA", "english": "ENGLISH",
    "accounting": "ACCOUNTING", "management": "MANAGEMENT",
    "economics": "ECONOMICS", "social-work": "SOCIAL WORK",
    "islamic-history": "ISLAMIC HISTORY & CULTURE",
    "sociology": "SOCIOLOGY", "political-science": "POLITICAL SCIENCE",
    "history": "HISTORY", "zoology": "Zoology",
    "soil-science": "Soil Science", "philosophy": "PHILOSOPHY",
    "botany": "BOTANY", "finance-banking": "FINANCE & BANKING",
    "chemistry": "Chemistry", "physics": "Physics",
    "islamic-studies": "ISLAMIC STUDIES", "statistics": "Statistics",
    "sanskrit": "SANSKRIT",
}

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


def bn(n):
    return str(n).translate(BN_DIGITS)


def build_subject_page(slug, data):
    """Build the subject page HTML from the template + this data.
    Same replacements as the website publisher: Bangla title, centre,
    subject line, partial-results note, embedded JSON."""
    with open(TEMPLATE_FILE, encoding="utf-8") as f:
        html = f.read()
    bn_name = SUBJECTS_BN[slug]
    code = SUBJECTS[slug][1]
    html = html.replace("মার্কেটিং ১ম বর্ষ পরীক্ষা ২০২৫",
                        "%s ১ম বর্ষ পরীক্ষা ২০২৫" % bn_name)
    centre = CENTRE_BN.get(slug)
    if centre is None:
        html = html.replace(TEMPLATE_CENTRE + " &nbsp;|&nbsp; ", "")
    elif centre != TEMPLATE_CENTRE:
        html = html.replace(TEMPLATE_CENTRE, centre)
    html = html.replace("বিষয়: মার্কেটিং (২৩)",
                        "বিষয়: %s (%s)" % (bn_name, code))
    loaded = len(data.get("students", []))
    total = TOTALS.get(slug, 0)
    if total and loaded < total:
        note = ('<div style="background:#fdf3cd;color:#5c4a00;border:1px solid #e8d27a;'
                'border-radius:10px;padding:10px 14px;margin:14px auto 0;max-width:960px;'
                'font-size:.95rem">আংশিক ফলাফল — এখন পর্যন্ত %d/%d জনের '
                'ফলাফল এসেছে; বাকি আসছে।</div>' % (loaded, total))
        html = html.replace("</header>\n\n<div class=\"wrap\">",
                            "</header>\n\n%s\n\n<div class=\"wrap\">" % note, 1)
    json_str = json.dumps(data, indent=1, ensure_ascii=False)
    html = re.sub(r'<script type="application/json" id="embedded-data">.*?</script>',
                  '<script type="application/json" id="embedded-data">\n'
                  + json_str + '\n</script>',
                  html, flags=re.S, count=1)
    return html, json_str


def build_home_card(slug, loaded, total):
    name_en, code = SUBJECTS[slug]
    if loaded >= total:
        badge = '<span class="live-badge">ফলাফল প্রস্তুত</span>'
        count = "%s জন শিক্ষার্থী" % bn(total)
    else:
        badge = '<span class="soon-badge">আংশিক ফলাফল</span>'
        count = "%s/%s জনের ফলাফল" % (bn(loaded), bn(total))
    return ('<a class="card live" href="%s/">\n'
            '      <div class="card-top"><span class="code">বিষয় %s</span>%s</div>\n'
            '      <h2>%s</h2><p class="count">%s</p><p class="go">ফলাফল দেখুন →</p></a>'
            % (slug, code, badge, HOME_NAMES[slug], count))


def update_home_page(home_html, slug, loaded, total):
    """Swap this subject's home-page card to the live version and fix
    the 'subjects ready' counter. Returns the new HTML, or None if the
    card pattern did not match (home page format changed)."""
    code = SUBJECTS[slug][1]
    card = build_home_card(slug, loaded, total)
    pending = re.compile(
        r'<div class="card">\s*'
        r'<div class="card-top"><span class="code">বিষয় ' + re.escape(code) +
        r'</span><span class="soon-badge">ফলাফল আসছে</span></div>\s*'
        r'<h2>' + re.escape(HOME_NAMES[slug]) +
        r'</h2><p class="count">[^<]*</p><p class="go dim">ফলাফল এখনো আনা হয়নি</p></div>',
        re.S)
    home_html, n = pending.subn(card, home_html, count=1)
    if n == 0:
        live = re.compile(r'<a class="card live" href="' + re.escape(slug) +
                          r'/">.*?</a>', re.S)
        home_html, n = live.subn(card, home_html, count=1)
    if n == 0:
        return None
    live_count = home_html.count('<a class="card live"')
    home_html = re.sub(
        r'(<div class="num">)[০-৯0-9]+(</div><div class="lbl">বিষয়ের ফলাফল এসেছে</div>)',
        lambda m: m.group(1) + bn(live_count) + m.group(2),
        home_html, count=1)
    return home_html


def get_github_token():
    """Read the saved token, or ask for it once and save it on this phone.
    The token file stays here only — never share it, it can write to
    your GitHub repos."""
    if os.path.isfile(TOKEN_FILE):
        with open(TOKEN_FILE, encoding="utf-8") as f:
            token = f.read().strip()
        if token:
            return token
    print("To push to the website, the tool needs your GitHub token.")
    print("Create one: github.com -> your photo -> Settings ->")
    print("Developer settings -> Personal access tokens (classic) ->")
    print("Generate new token (classic) -> check 'repo' -> Generate ->")
    print("copy the token (it starts with ghp_).")
    print("The token is saved ONLY on this phone, in .github_token.")
    print("Never share that file with anyone.")
    token = input("Paste your GitHub token: ").strip()
    if not token:
        return None
    with open(TOKEN_FILE, "w", encoding="utf-8") as f:
        f.write(token)
    return token


def gh_get_file(token, path):
    """GET a file from the website repo. Returns (text, sha) or (None, None)."""
    url = "https://api.github.com/repos/%s/contents/%s" % (SITE_REPO, path)
    req = urllib.request.Request(url, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": "Bearer " + token,
        "User-Agent": "nu-result-checker"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None, None
        raise
    text = base64.b64decode(data["content"]).decode("utf-8")
    return text, data.get("sha")


def gh_put_file(token, path, content_bytes, message):
    """Create or update a file in the website repo. Returns HTTP status."""
    _, sha = gh_get_file(token, path)
    url = "https://api.github.com/repos/%s/contents/%s" % (SITE_REPO, path)
    body = {"message": message,
            "content": base64.b64encode(content_bytes).decode(),
            "branch": "main"}
    if sha:
        body["sha"] = sha
    req = urllib.request.Request(url, data=json.dumps(body).encode(),
                                 method="PUT", headers={
                                     "Accept": "application/vnd.github+json",
                                     "Authorization": "Bearer " + token,
                                     "User-Agent": "nu-result-checker"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.status


def push_subject():
    """Menu 6 — push a FINISHED department to the website.

    You extract results one by one (menu 4 saves them into the same
    JSON format as the website). When the department is done, this
    option pushes 3 things to the website repo:
      <slug>/results.json  (the data)
      <slug>/index.html    (the subject page, built from the template)
      index.html           (home page card turned live)
    Then anyone can find the results on the website and in search.
    Needs your GitHub token once (saved only on this phone)."""
    raw = input("Department number or name (example: 20 or sociology): ").strip().lower()
    slug = None
    if raw in SUBJECTS:
        slug = raw
    elif raw in CODE_TO_SLUG:
        slug = CODE_TO_SLUG[raw]
    if not slug:
        print("Unknown department. Use the code number (10-36) or the")
        print("name, for example: 20 or sociology.")
        return
    name_en, code = SUBJECTS[slug]
    data = load_subject_file(slug)
    if data is None or not data.get("students"):
        print("No saved data for %s yet. Save results with menu 4 first." % name_en)
        return
    students = data["students"]
    loaded = len(students)
    total = TOTALS.get(slug, 0)
    print("%s (%s): %d students saved, total %d." % (name_en, code, loaded, total))
    if total and loaded < total:
        ans = input("Not complete yet (%d/%d). Push as partial anyway? (y/n): " % (loaded, total)).strip().lower()
        if ans != "y":
            print("Cancelled. Finish the department first, then push.")
            return
    token = get_github_token()
    if not token:
        print("No token given. Nothing pushed.")
        return
    # Validate the token before pushing anything.
    try:
        _, _ = gh_get_file(token, "index.html")
    except urllib.error.HTTPError as e:
        print("GitHub said %s — the token is wrong or has no access." % e.code)
        print("Deleting the saved token. Run menu 6 again with a new one.")
        try:
            os.remove(TOKEN_FILE)
        except OSError:
            pass
        return
    except (urllib.error.URLError, OSError) as e:
        print("Could not reach GitHub: %s" % e)
        return
    # Fix the meta so the website shows the right totals.
    from datetime import date
    data["meta"]["total"] = total
    data["meta"]["loaded"] = loaded
    data["meta"]["subject"] = "%s (%s)" % (name_en, code)
    data["meta"]["generated"] = date.today().isoformat()
    data["meta"]["source"] = "result.nu.ac.bd"
    data["meta"]["sample"] = False
    save_subject_file(slug, data)
    html, json_str = build_subject_page(slug, data)
    print("Pushing %s to the website..." % name_en)
    try:
        st1 = gh_put_file(token, "%s/results.json" % slug,
                          json_str.encode("utf-8"),
                          "Update %s results: %d/%d" % (slug, loaded, total))
        st2 = gh_put_file(token, "%s/index.html" % slug,
                          html.encode("utf-8"),
                          "Update %s page: %d/%d" % (slug, loaded, total))
        print("  %s/results.json: %s" % (slug, st1))
        print("  %s/index.html: %s" % (slug, st2))
        home_html, _ = gh_get_file(token, "index.html")
        if home_html is not None:
            new_home = update_home_page(home_html, slug, loaded, total)
            if new_home is not None:
                st3 = gh_put_file(token, "index.html",
                                  new_home.encode("utf-8"),
                                  "Update home page")
                print("  index.html (home): %s" % st3)
            else:
                print("  Home page card pattern did not match — home page")
                print("  left unchanged. Tell Muse and it will fix the card.")
        print("")
        print("DONE. Live in about a minute at:")
        print("  https://mhasanm828.github.io/bm-college-results-2025/%s/" % slug)
        print("Search page finds it too, once the home card is live.")
    except urllib.error.HTTPError as e:
        print("GitHub push failed: %s" % e)
        print("Nothing was changed on the website. Check the token and")
        print("your internet, then try again.")
    except (urllib.error.URLError, OSError) as e:
        print("Could not reach GitHub: %s" % e)


def show_menu():
    print("")
    print("MENU")
    print("  1 = Check all from students.txt (batch)")
    print("  2 = Single lookup (type roll,reg)")
    print("  3 = Refresh data (re-download all results)")
    print("  4 = Save a result YOU checked on the portal")
    print("  5 = Update ONE department (number or name) + status")
    print("  6 = Push a FINISHED department to the website")
    print("  0 = Exit")
    print("")


def main():
    print(BANNER)
    while True:
        show_menu()
        try:
            choice = input("Enter number: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            break
        if choice == "1":
            check_batch()
        elif choice == "2":
            check_single()
        elif choice == "3":
            refresh_data()
        elif choice == "4":
            add_manual()
        elif choice == "5":
            update_subject()
        elif choice == "0":
            print("Goodbye.")
            break
        else:
            print("Wrong choice. Enter 1, 2, 3, 4, 5 or 0.")


if __name__ == "__main__":
    main()
