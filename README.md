# NU Result Checker — Termux Tool

Check NU Honours 1st Year 2025 results (Govt. B.M. College, Barishal)
by Exam Roll + Registration No., right from Termux.

Data comes from the results website:
https://mhasanm828.github.io/bm-college-results-2025/
All published subjects' data is ALSO bundled in this repo as `.txt`
files in the `data/` folder (same content as the website files), so
the tool works offline right after `git clone` — no download needed.
New subjects appear on the website as they are published — run menu
**3 (Refresh data)** to get the newest data.

## Help download results yourself (menu 4)

Want to help check the departments that are not done yet? The
`pending/` folder has one file per remaining department, each with
`roll,reg` for every student. Pick a department, then for each
student:

1. Open https://result.nu.ac.bd/ in your phone browser, NEW RESULT
   form, Honours 1st Year, Exam Year 2025, enter the roll + reg.
2. In the tool, press **4** and type exactly what the portal sheet
   shows: subject, REG/IRR/IMP, session, roll, reg, name, status,
   and grades as `code:grade,code:grade,...`.
3. The tool computes the GPA and saves the student into
   `data/<subject>.txt`. Send that file to Muse — it will be
   pushed to GitHub and appear on the website.

Copy ONLY what the sheet shows. Never invent a grade. If the portal
says "Registration not found", try again 2-3 times — the message is
flaky and the same student is often found on retry.

## Push a finished department to the website (menu 6)

You extract results one by one (menu 4 saves them into the same JSON
format as the website). When a department is done, press **6** and
type the department number (like `20`) or name (like `sociology`).
The tool pushes 3 things to the website repo:

- `<slug>/results.json` — the data
- `<slug>/index.html` — the subject page (built from the template)
- `index.html` — the home page card turned live

Then anyone can find the results on the website and in search. The
page goes live about a minute after the push. If the department is
not complete yet, the tool asks before pushing it as partial.

**First time only — create a GitHub token:** github.com → your
photo → Settings → Developer settings → Personal access tokens
(classic) → Generate new token (classic) → check `repo` → Generate
→ copy the token (starts with `ghp_`). Paste it when menu 6 asks.
It is saved ONLY on this phone in `.github_token` — never share that
file with anyone. The tool checks the token before pushing anything.

## Update one department (menu 5)

Press **5** and type the department number (like `20`) or name
(like `sociology`). The tool downloads that one department from the
website if it is published there, then shows the full status table —
saved students vs roll-sheet total for all 21 departments, so you
can see what is done and what is left. Your manually saved results
(menu 4) are never deleted by this.

```bash
pkg install python git -y
git clone https://github.com/mhasanm828/nu-result-checker.git
cd nu-result-checker
python nu_result.py
```

## students.txt — the roll/reg list

One student per line, comma-separated:

```
5057157,24223043888
5056607,24222043535
```

Lines starting with `#` are ignored. You can also put just one number
(a roll or a reg) on a line — the tool will try both.

## Menu

```
1 = Check all from students.txt (batch — the main mode)
2 = Single lookup (type roll,reg)
3 = Refresh data (re-download all results)
0 = Exit
```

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
Subject        : 23 - MARKETING
Exam Year      : 2025

1st Year - Attempt 1 - Exam 2025 [PASSED]
------------------------------------------------------------
Code       Course Title                           Credit  Grade
------------------------------------------------------------
8212351    Principles of Marketing                4       B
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
- **NOT FOUND** means the number is not in the downloaded data yet, or
  the portal said "Registration not found". The NU portal is flaky —
  the same student is often found on a retry, so refresh the data and
  try again later.
- Paper names are shown only where verified from the NU official
  syllabus (Marketing + Economics). Any other paper code is shown with
  its code only.

## Files

| File | What it is |
|---|---|
| `nu_result.py` | The tool (Python 3, standard library only — no pip needed) |
| `students.txt` | Your roll,reg list (edit this file) |
| `data/` | Downloaded result files (created on first run) |

## Update

```bash
cd termux
git pull
cd nu-result-checker
python nu_result.py
# then menu 3 to refresh the result data
```
