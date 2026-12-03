#!/usr/bin/env python3
"""NU Result Checker — SIMPLE version, by Md Hasan Mahmud.

ONE job only: download a department's results LIVE from the portal
(result.nu.ac.bd) and save them as JSON into data/<subject>.json.
Then send that JSON file to Muse — it goes on the website.

Only 1 option:
    1 = Download a department's results from the portal
    0 = Exit

How it works:
    Press 1, type the department number (example: 27 for Physics).
    The tool reads that department's roll/reg list (already in the
    pending/ folder), downloads each student from the portal, shows
    the result and saves it as JSON right away. Run it again any
    time — saved students are skipped, missed ones are retried.

Terminal output is English only (Bangla renders broken in Termux).
Python 3, standard library only — no pip packages needed.
"""

import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")

BANNER = r"""
============================================================
  _   _ _   _   ____                 _ _     ____ _
 | \ | | | | | |  _ \ ___  ___ _   _| | |_  / ___| |__   ___  ___| | __
 |  \| | | | | | |_) / _ \/ __| | | | | __| | |   | '_ \ / _ \/ __| |/ /
 | |\  | |_| | |  _ <  __/\__ \ |_| | | |_  | |___| | | |  __/ (__|   <
 |_| \_|\___/  |_| \_\___||___/\__,_|_|\__|  \____|_| |_|\___|\___|_|\_\
============================================================
        NU Honours 1st Year Result Checker — SIMPLE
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
    for ext in (".json", ".txt"):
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
    path = os.path.join(DATA_DIR, slug + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    return path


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


# --- Option 1: fetch results LIVE from the portal ---
PORTAL_URL = "https://result.nu.ac.bd/"
PORTAL_UA = ("Mozilla/5.0 (Linux; Android 13; Pixel 7) AppleWebKit/537.36 "
             "(KHTML, like Gecko) Chrome/120.0 Mobile Safari/537.36")
COURSE_VALUE = "Bachelor Degree (Honours) 1st Year"


def portal_get_form():
    """GET the portal form page and read the form from the page itself.
    Returns (action_url, fields dict, field order). No field names are
    hardcoded — the tool learns them from the live page, so a small
    portal change does not break it."""
    req = urllib.request.Request(PORTAL_URL, headers={"User-Agent": PORTAL_UA})
    with urllib.request.urlopen(req, timeout=30) as resp:
        page = resp.read().decode("utf-8", errors="replace")
    action = PORTAL_URL
    m = re.search(r'<form[^>]*>', page, re.I)
    if m:
        am = re.search(r'action="([^"]*)"', m.group(0), re.I)
        if am and am.group(1).strip():
            action = am.group(1).strip()
            if action.startswith("/"):
                action = "https://result.nu.ac.bd" + action
            elif not action.startswith("http"):
                action = PORTAL_URL + action.lstrip("/")
    fields = {}
    order = []
    # Keep document order across inputs and selects.
    tags = []
    for m in re.finditer(r'<input[^>]*>', page, re.I):
        tags.append((m.start(), "input", m.group(0)))
    for m in re.finditer(r'<select[^>]*\bname="([^"]+)"[^>]*>(.*?)</select>',
                         page, re.I | re.S):
        tags.append((m.start(), "select", m.group(0)))
    tags.sort(key=lambda t: t[0])
    for _, kind, tag in tags:
        if kind == "input":
            nm = re.search(r'\bname="([^"]+)"', tag, re.I)
            if not nm:
                continue
            val = re.search(r'\bvalue="([^"]*)"', tag, re.I)
            fields[nm.group(1)] = val.group(1) if val else ""
            order.append(nm.group(1))
        else:
            nm = re.search(r'\bname="([^"]+)"', tag, re.I)
            if not nm:
                continue
            opt = re.search(r'<option[^>]*\bvalue="([^"]*)"[^>]*\bselected\b',
                            tag, re.I)
            if not opt:
                opt = re.search(r'<option[^>]*\bvalue="([^"]*)"', tag, re.I)
            if nm.group(1) not in fields:
                order.append(nm.group(1))
            fields[nm.group(1)] = opt.group(1) if opt else ""
    return action, fields, order


def portal_map_fields(fields, order):
    """Match the discovered fields to course / roll / reg / year.
    Roll, reg and year are matched first (their names are specific);
    course is what is left — a field named 'course', or exactly
    'exam'. Falls back to the form's own order: course, roll, reg,
    year."""
    def find(*keys):
        for name in order:
            low = name.lower()
            if any(k in low for k in keys):
                return name
        return None
    roll = find("roll")
    reg = find("reg")
    year = find("year")
    course = find("course")
    if not course:
        for name in order:
            if name.lower() == "exam":
                course = name
                break
    texts = [n for n in order if n != course]
    if not roll and len(texts) > 0:
        roll = texts[0]
    if not reg and len(texts) > 1:
        reg = texts[1]
    if not year and len(texts) > 2:
        year = texts[2]
    return course, roll, reg, year


def portal_submit(action, fields, course_f, roll_f, reg_f, year_f, roll, reg):
    """POST one student to the portal. Returns the result page HTML."""
    data = dict(fields)
    if course_f:
        data[course_f] = COURSE_VALUE
    if roll_f:
        data[roll_f] = roll
    if reg_f:
        data[reg_f] = reg
    if year_f:
        data[year_f] = "2025"
    body = urllib.parse.urlencode(data).encode("utf-8")
    req = urllib.request.Request(action, data=body, headers={
        "User-Agent": PORTAL_UA,
        "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8", errors="replace")


def clean_cell(text):
    text = re.sub(r'<[^>]+>', '', text)
    text = html.unescape(text)
    return re.sub(r'\s+', ' ', text).strip()


def parse_result_html(page, roll, reg):
    """Read a result sheet page. Returns a dict with name/result/grades,
    or {"error": "..."} when the sheet could not be read.
    The sheet has a 'Student Basic Info' table (Name / Result labels)
    and a paper table with 'Course Code' and 'Letter Grade' columns."""
    low = page.lower()
    if "registraion not found" in low or "registration not found" in low:
        return {"error": "Registration not found"}
    cells = [clean_cell(c)
             for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', page, re.I | re.S)]
    name = ""
    result = ""
    for i, c in enumerate(cells):
        if c.lower() == "name" and i + 1 < len(cells):
            name = cells[i + 1]
        elif c.lower() == "result" and i + 1 < len(cells):
            result = cells[i + 1]
    grades = []
    for m in re.finditer(r'<tr[^>]*>(.*?)</tr>', page, re.I | re.S):
        row = [clean_cell(c)
               for c in re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', m.group(1), re.I | re.S)]
        if (len(row) >= 2 and re.fullmatch(r'\d{6,7}', row[0])
                and row[1] in GRADE_POINTS):
            grades.append({"code": row[0], "grade": row[1]})
    if not name and not grades:
        return {"error": "Could not read the result sheet"}
    if not result:
        result = "Not shown"
    return {"name": name, "result": result, "grades": grades}


def infer_session(reg, is_imp):
    """Session from the registration number: 24... = 2024-25, and so on.
    Type is IMP when the sheet shows no result, else REG."""
    m = re.match(r'(\d{2})', str(reg))
    if m:
        yy = int(m.group(1))
        return "%d-%02d/%s" % (2000 + yy, (yy + 1) % 100,
                               "IMP" if is_imp else "REG")
    return "2024-25/IMP" if is_imp else "2024-25/REG"


def read_pending_list(slug):
    """Roll/reg list for a department, already in the repo.
    Lines: roll,reg  or  roll,reg,session. Returns [(roll, reg, session)]."""
    path = os.path.join(BASE_DIR, "pending", slug + ".txt")
    entries = []
    if not os.path.isfile(path):
        return entries
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip() for p in line.split(",")]
            parts = [p for p in parts if p]
            if len(parts) >= 3:
                entries.append((parts[0], parts[1], parts[2]))
            elif len(parts) == 2:
                entries.append((parts[0], parts[1], None))
    return entries


def read_pasted_lines():
    """Paste roll,reg lines, empty line to finish."""
    print("Paste roll,reg lines (one per line). Empty line when done:")
    entries = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if not line.strip():
            break
        parsed = parse_line(line)
        if parsed:
            entries.append((parsed[0], parsed[1], None))
    return entries


def new_subject_meta(slug):
    from datetime import date
    name_en, code = SUBJECTS[slug]
    return {"exam": "Honours Part-1 Examination 2025",
            "subject": "%s (%s)" % (name_en, code),
            "college": "Govt. B.M. College, Barishal (1101)",
            "total": TOTALS.get(slug, 0), "loaded": 0,
            "sample": False,
            "generated": date.today().isoformat(),
            "source": "result.nu.ac.bd"}


def fetch_results():
    """Option 1 — fetch a department's results LIVE from the portal.

    Type the department number or name. The tool reads that
    department's roll/reg list (pending/<slug>.txt, already in the
    repo), fetches each student from result.nu.ac.bd, shows the
    result and saves it into data/<slug>.txt. Run it again any time
    to pick up students it missed — already-saved students are
    skipped, and 'not found' students are retried.
    """
    raw = input("Department number or name (example: 27 or physics): ").strip().lower()
    slug = None
    if raw in SUBJECTS:
        slug = raw
    elif raw in CODE_TO_SLUG:
        slug = CODE_TO_SLUG[raw]
    if not slug:
        print("Unknown department. Use the code number (10-36) or the")
        print("name, for example: 27 or physics.")
        return
    name_en, code = SUBJECTS[slug]
    total = TOTALS.get(slug, 0)
    data = load_subject_file(slug)
    saved = {}
    if data:
        for s in data.get("students", []):
            if not s.get("error"):
                saved[str(s.get("roll"))] = True
    if total and len(saved) >= total:
        print("%s is already complete (%d/%d)." % (name_en, len(saved), total))
        print("Send data/%s.json to Muse and it will go on the website." % slug)
        return
    entries = read_pending_list(slug)
    if not entries:
        print("No roll list for %s in this tool." % name_en)
        entries = read_pasted_lines()
    if not entries:
        print("Nothing to fetch.")
        return
    print("Connecting to result.nu.ac.bd ...")
    try:
        action, fields, order = portal_get_form()
    except (urllib.error.URLError, OSError) as e:
        print("Could not reach the portal: %s" % e)
        print("Check internet and try again. Nothing was saved.")
        return
    course_f, roll_f, reg_f, year_f = portal_map_fields(fields, order)
    if not (roll_f and reg_f):
        print("Could not understand the portal form (it may have changed).")
        print("Tell Muse — the form layout needs a fix.")
        return
    if data is None:
        data = {"meta": new_subject_meta(slug), "students": []}
    students = [s for s in data.get("students", []) if not s.get("error")]
    data["students"] = students
    todo = [(r, g, s) for (r, g, s) in entries if str(r) not in saved]
    print("%s (%s): %d students to fetch (%d already saved)." %
          (name_en, code, len(todo), len(saved)))
    done = 0
    failed = 0
    for roll, reg, session in todo:
        try:
            page = portal_submit(action, fields, course_f, roll_f, reg_f,
                                 year_f, roll, reg)
            parsed = parse_result_html(page, roll, reg)
        except (urllib.error.URLError, OSError) as e:
            print("%s: network error (%s) — stopping. Saved so far is kept."
                  % (roll, e))
            break
        if parsed.get("error") == "Registration not found":
            # The portal is flaky — one retry before giving up.
            time.sleep(2)
            try:
                page = portal_submit(action, fields, course_f, roll_f,
                                     reg_f, year_f, roll, reg)
                parsed = parse_result_html(page, roll, reg)
            except (urllib.error.URLError, OSError):
                pass
        if "error" in parsed:
            student = {"sl": len(students) + 1, "roll": roll, "reg": reg,
                       "name": "", "session": session or infer_session(reg, False),
                       "result": "Registration not found", "gpa": None,
                       "partial": False, "failed": [], "grades": [],
                       "notes": "portal: Registration not found",
                       "error": "Registration not found"}
            students.append(student)
            data["students"] = students
            save_subject_file(slug, data)
            print("%s: NOT FOUND (will retry next run)" % roll)
            failed += 1
            time.sleep(1)
            continue
        is_imp = (parsed["result"] == "Not shown")
        session_val = session or infer_session(reg, is_imp)
        grades = parsed["grades"]
        gpa = compute_gpa(grades)
        failed_codes = [g["code"] for g in grades if g["grade"] == "Fail"]
        absent = [g["code"] for g in grades if g["grade"] == "Absent"]
        notes = ""
        if is_imp:
            notes = "IMP - improvement papers only; status not shown on sheet"
        elif parsed["result"] == "Reported":
            notes = "status Reported; no paper table on sheet"
        elif absent:
            notes = "Absent: " + ",".join(absent)
        student = {"sl": len(students) + 1, "roll": roll, "reg": reg,
                   "name": parsed["name"], "session": session_val,
                   "result": parsed["result"], "gpa": gpa,
                   "partial": is_imp, "failed": failed_codes,
                   "grades": grades, "notes": notes, "error": ""}
        students.append(student)
        data["students"] = students
        data["meta"]["loaded"] = len([s for s in students if not s.get("error")])
        save_subject_file(slug, data)
        gpa_txt = ("%.2f" % gpa) if gpa is not None else "-"
        print("%s %s: %s  GPA %s" % (roll, parsed["name"], parsed["result"], gpa_txt))
        done += 1
        time.sleep(1)
    print("")
    print("Done: %d fetched, %d not found, %d already saved." %
          (done, failed, len(saved)))
    print("Saved in data/%s.json — %d students now." %
          (slug, len([s for s in students if not s.get("error")])))
    if total:
        print("Progress: %d/%d for %s." %
              (len([s for s in students if not s.get("error")]), total, name_en))


def show_menu():
    print("")
    print("MENU — only 1 option")
    print("  1 = Download a department's results (JSON save)")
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
            fetch_results()
        elif choice == "0":
            print("Goodbye.")
            break
        else:
            print("Wrong choice. Enter 1 or 0.")


if __name__ == "__main__":
    main()
