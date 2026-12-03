# NU Result Checker — SIMPLE version (Termux Tool)

ONE job only: download a department's results LIVE from the portal
(https://result.nu.ac.bd/) and save them as JSON into
`data/<subject>.json`. Then send that JSON file to Muse — it goes on
the website.

Only 1 option. Nothing else.

```
1 = Download a department's results (JSON save)
0 = Exit
```

## Run it (Termux)

```bash
pkg install python git -y
git clone https://github.com/mhasanm828/nu-result-checker.git
cd nu-result-checker
python nu_result.py
```

If you already have the tool, update it first:

```bash
cd nu-result-checker
git pull
python nu_result.py
```

## How it works

1. Press **1**.
2. Type the department number — example: `27` for Physics.
   (Or the name, like `physics`.)
3. The tool reads that department's roll/reg list — it is already in
   the `pending/` folder, you do NOT need to give any TXT file —
   and downloads each student from the portal one by one. It shows
   each result and saves it as JSON right away.
4. Run it again any time: students already saved are skipped, and
   students the portal missed are retried.

You do NOT need to open the portal yourself or type any grades.
The tool reads the portal form itself, submits each roll + reg,
reads the result sheet (name, status, paper codes + grades),
computes the GPA and saves everything as JSON.

If the portal says "Registration not found" for a student, the tool
retries once — the portal is flaky and often finds the same student
on retry. If it still fails, the student is saved as "not found" and
retried on the next run. Nothing is lost: every downloaded student
is saved immediately.

## After the download

The file is `data/<subject>.json` (example: `data/physics.json`).
Send that file to Muse — it will be pushed to the website, and the
results will appear on the subject page and in search.

## What a result looks like

```
============================================================
            National University, Bangladesh
     Bachelor Degree (Honours) Examination - 2025
                  ONLINE RESULT SHEET
============================================================
Exam Roll      : 5057157
Registration No: 24223043888
Session        : 2024-25/REG
Name of Student: PRINCE MAHAMUD
College        : (1101) GOVT. B. M. COLLEGE, BARISHAL
Subject        : Marketing (23)
Exam Year      : 2025

1st Year - Attempt 1 - Exam 2025 [PASSED]
------------------------------------------------------------
Code       Course Title                           Credit  Grade
------------------------------------------------------------
8212351    Principles of Marketing                4       C
...
------------------------------------------------------------
GPA: 2.19   Status: Promoted
============================================================
```

- **GPA** shown here is the **1st-year GPA** (mean of grade points over
  graded papers; Absent papers excluded). It is not a CGPA — CGPA needs
  all four years' results.
- **Improvement (IMP)** students show only their improvement papers and a
  **partial GPA**; their status is "Not shown" on the sheet.
- Paper names are shown only where verified from the NU official
  syllabus (Marketing + Economics). Any other paper code is shown with
  its code only.

## Files

| File | What it is |
|---|---|
| `nu_result.py` | The tool (Python 3, standard library only — no pip needed) |
| `pending/` | Roll/reg lists for all 21 departments (one file each) |
| `data/` | Downloaded result files (JSON, created as you download) |
