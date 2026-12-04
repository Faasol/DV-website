"""Build data/time-distributions.js for the "Time and distributions" section.

Every number shown in the section comes from this script. Run it again to
check or regenerate the data file:

    pip install pandas openpyxl pyreadstat statsmodels
    python data/prepare_time_distributions.py \
        --bastani  GenAICanHarmLearning/main_regressions/final_data.csv \
        --messages GenAICanHarmLearning/text_analysis/data/raw/valid_student_data_w_time_stamp.csv \
        --kestin   Study-Data-v4/Harvard_AI_Tutor_Study_Data.dta \
        --hepi-wow Third-version-of-2026-data-weighted-WOW-tables.xlsx

Sources (downloaded on 04/12/2026): the same four datasets as
prepare_comparing_categories.py; see its docstring for the links. In addition:
- Bastani et al.: text_analysis/data/raw/valid_student_data_w_time_stamp.csv,
  the AI chat logs with a time stamp: used to date the four sessions and to
  count the messages each student sent. Paper full text (session design,
  "Each session has three contiguous parts"):
  https://europepmc.org/article/PMC/PMC12232635
- Kestin et al., paper full text: https://europepmc.org/article/PMC/PMC12179260
  (time on task: "70% of students in the AI group spent less than 60
  minutes on task ... The median time on task ... was 49 minutes").
- HEPI Student Generative AI Survey 2026, report PDF:
  https://www.hepi.ac.uk/wp-content/uploads/2026/03/HEPI-Report-199-Gen-AI-Survey-2026.pdf

Values from the 2024 wave of the HEPI survey are only published in the
report, so they are typed in below with the page they come from.
"""

import argparse
import json
from pathlib import Path

import openpyxl
import pandas as pd
import pyreadstat
import statsmodels.formula.api as smf

from prepare_comparing_categories import ARMS, hepi_table, pct

OUT = Path(__file__).with_name("time-distributions.js")


# --------------------------------------------------------------------------
# HEPI: three waves (2024, 2025, 2026)
# --------------------------------------------------------------------------

def hepi_counts(path, question_code):
    """Return {answer: {"Pre": count, "Post": count}} for one WOW question.

    The weighted counts sit on the answer's own row, above its proportions.
    The proportions are rounded to whole percentages, so the counts are used
    to break ties when ranking.
    """
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets[1:]:
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        if len(rows) > 3 and str(rows[3][1] or "").startswith(question_code):
            break
    else:
        raise KeyError(f"{question_code} not found in {path}")
    names_row = next(r for r in rows[5:9] if r[2] == "Total")
    pre, post = names_row.index("Pre"), names_row.index("Post")
    return {
        row[1]: {"Pre": row[pre] or 0, "Post": row[post] or 0}
        for i, row in enumerate(rows)
        if isinstance(row[1], str) and isinstance(row[2], (int, float))
        and row[1] not in ("Unweighted Total", "Total")
        and i + 1 < len(rows) and rows[i + 1][1] is None
    }


# Q1 "Which of the following have you used AI for this academic year?"
# (label shown on the site, label in the table, 2024 value from the report,
# Figure 1, p. 11; None = option not asked in 2024). The three wellbeing
# options added in 2026, "Something else" and "None of the above" are left out.
TOOLS = [
    ("Generating text", "Generating text e.g. ChatGPT", 30),
    ("Editing my writing", "Enhancing and editing your writing e.g. Grammarly", 37),
    ("Translation", "Translation or language support e.g. Google Translate", 25),
    ("Speech-to-text", "Speech-to-text transcription e.g. automatic captions on Youtube", 20),
    ("Data analysis", "Data analysis and presentation e.g. Julius AI", 9),
    ("Writing code", "Writing computer code e.g. GitHub Copilot", 6),
    ("Summarising or quizzing textbooks",
     "Summarising, note-taking or quizzing university textbooks e.g. Kortext", None),
    ("Generating images, video or audio", "Generating images, videos or audio e.g. DALL-E", None),
    ("Another use for my studies", "Another use related to my studies e.g. medical software", None),
]


def hepi_ranks(wow_path):
    """Rank of each use of AI in each wave, among the options asked that wave."""
    q1 = hepi_table(wow_path, "Q1.")
    counts = hepi_counts(wow_path, "Q1.")
    rows = []
    for label, src, v2024 in TOOLS:
        rows.append({
            "label": label,
            "values": {"2024": v2024, "2025": pct(q1[src]["Pre"]), "2026": pct(q1[src]["Post"])},
            # sort keys: the 2024 values are whole percentages with no ties
            "_key": {"2024": v2024, "2025": counts[src]["Pre"], "2026": counts[src]["Post"]},
        })
    for year in ("2024", "2025", "2026"):
        asked = sorted((r for r in rows if r["_key"][year] is not None), key=lambda r: -r["_key"][year])
        for i, r in enumerate(asked):
            r.setdefault("ranks", {})[year] = i + 1
        for r in rows:
            r.setdefault("ranks", {}).setdefault(year, None)
    for r in rows:
        del r["_key"]
    return rows


def hepi_trend(wow_path):
    """Students' use of AI and their institutions' response, 2024-2026.

    2025 and 2026 come from the WOW tables ("Pre" = 2025, "Post" = 2026).
    2024 is typed in from the report; None = not asked in a comparable way.
    """
    q1 = hepi_table(wow_path, "Q1.")
    q2a = hepi_table(wow_path, "Q2a.")
    q54 = hepi_table(wow_path, "Q5.4.")
    q55 = hepi_table(wow_path, "Q5.5.")
    q81 = hepi_table(wow_path, "Q8.1.")
    q9a = hepi_table(wow_path, "Q9a.")

    def series(key, label, group, y2024, row, note=""):
        return {"key": key, "label": label, "group": group, "note": note,
                "values": {"2024": y2024, "2025": pct(row["Pre"]), "2026": pct(row["Post"])}}

    def used(table):
        none = table["None of the above"]
        return {"Pre": 1 - none["Pre"], "Post": 1 - none["Post"]}

    return [
        # Report p. 10: "risen from 66% in 2024 to 92% in 2025 ... 95%".
        series("any", "Use AI in at least one way", "students", 66, used(q1)),
        # Report p. 13 (Figure 4): "None of the above" was 47% in 2024.
        series("assessed", "Use AI for assessed work", "students", 53, used(q2a)),
        # Report p. 34 (Figure 24): 30% agreed in 2024.
        series("should", "Say their institution should provide AI tools", "students", 30, q81["NET: Agree"]),
        # Report p. 35 (Figure 25): 9% said yes in 2024.
        series("provides", "Say their institution provides AI tools", "institutions", 9, q9a["Yes"]),
        # Report p. 29: the 2024 question was worded differently, so it is left out.
        series("assessment", "Say the way they are assessed has changed a lot", "institutions", None,
               q54["NET: Agree"], "Asked from 2025; the 2024 question was worded differently."),
        # Report p. 27: first asked in 2025.
        series("encourages", "Say their institution encourages them to use AI", "institutions", None,
               q55["NET: Agree"], "First asked in 2025."),
    ]


# --------------------------------------------------------------------------
# Bastani et al.: four sessions over one semester
# --------------------------------------------------------------------------

LOG_ARMS = {"vanilla": "GPT Base", "aug": "GPT Tutor"}


def read_logs(path):
    m = pd.read_csv(path, usecols=["role", "username", "session_id", "time_stamp", "treatment"])
    # Some messages (mostly in session 2) have no time stamp: they still
    # count as messages, but cannot date a session.
    m["t"] = pd.to_datetime(m["time_stamp"], format="mixed", errors="coerce")
    return m


def session_dates(logs):
    """When classes held each session, from the AI chat logs.

    Classes held the same session on different school days. A day counts if
    at least 5 students chatted with the AI that day (this drops one stray
    student). "mid" is the median time of all messages.
    """
    out = {}
    for s, g in logs.dropna(subset=["t"]).groupby("session_id"):
        per_day = g.groupby(g["t"].dt.date)["username"].nunique()
        per_day = per_day[per_day >= 5]
        g = g[g["t"].dt.date.isin(per_day.index)]
        out[int(s)] = {
            "start": per_day.index.min().isoformat(), "end": per_day.index.max().isoformat(),
            "mid": g["t"].median().date().isoformat(),
            "days": [{"date": d.isoformat(), "students": int(n)} for d, n in per_day.items()],
        }
    return out


def messages_per_student(logs):
    """Messages each student sent to the AI in each session (ridgeline).

    Only students who sent at least one message appear in the logs.
    """
    u = logs[logs["role"] == "user"]
    c = u.groupby(["session_id", "treatment", "username"]).size()
    return [
        {"session": int(s), "arm": LOG_ARMS[t], "counts": sorted(int(v) for v in c.loc[(s, t)])}
        for s in (1, 2, 3, 4) for t in ("vanilla", "aug")
    ]


def session_effects(df, y, session):
    """Effect of each AI arm vs No AI in one session, in score points.

    The paper's specification (previous grades; teacher, grader and grade
    fixed effects; standard errors clustered by class), fitted on one
    session at a time, so session fixed effects drop out.
    """
    d = df[df["Session"] == session].dropna(subset=[y, "gpa_prev", "Grader"])
    d = d[d["Grader"].astype(str) != ""]
    m = smf.ols(f"{y} ~ GPTBase + GPTTutor + gpa_prev + C(teacher) + C(Grader) + C(Year)",
                d).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(d["Class"])[0]})
    ci = m.conf_int()
    out = {"control": round(100 * d.loc[d["Treatment_arm"] == "control", y].mean(), 1)}
    for arm, v in [("GPT Base", "GPTBase"), ("GPT Tutor", "GPTTutor")]:
        out[arm] = {"est": round(100 * m.params[v], 1), "lo": round(100 * ci.loc[v, 0], 1),
                    "hi": round(100 * ci.loc[v, 1], 1), "p": round(float(m.pvalues[v]), 3)}
    return out


def bastani_data(path, messages_path):
    df = pd.read_csv(path)
    df = df[df["Honors"] == 0]  # the paper's main analysis excludes honours classes
    df.columns = [c.replace(" ", "_") for c in df.columns]
    arm_label = dict(ARMS)
    logs = read_logs(messages_path)
    dates = session_dates(logs)

    sessions = []
    for s in (1, 2, 3, 4):
        d = df[df["Session"] == s]
        sessions.append({
            "session": s, **dates[s],
            "n": {arm_label[k]: int(v) for k, v in d.groupby("Treatment_arm")["Student_ID"].nunique().items()},
            "practice": session_effects(df, "Part2Tot", s),
            "exam": session_effects(df, "Part3Tot", s),
        })

    return sessions, messages_per_student(logs)


# --------------------------------------------------------------------------
# Kestin et al.: test scores and time on task
# --------------------------------------------------------------------------

def kestin_data(path):
    df, _ = pyreadstat.read_dta(path)
    lessons = []
    for code, label in [(0, "Active-learning class"), (1, "AI tutor")]:
        d = df[df["lect_AI"] == code]
        lessons.append({
            "lesson": label, "n": int(len(d)),
            "pre": [round(float(v), 2) for v in d["pre_score"]],
            "post": [round(float(v), 2) for v in d["post_score"]],
        })
    # The class is a fixed 60 minutes; only the AI tutor's time was tracked.
    minutes = df.loc[df["lect_AI"] == 1, "new_total_total_time2"].dropna()
    return lessons, sorted(round(float(v), 1) for v in minutes)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bastani", required=True)
    ap.add_argument("--messages", required=True)
    ap.add_argument("--kestin", required=True)
    ap.add_argument("--hepi-wow", required=True)
    a = ap.parse_args()

    sessions, messages = bastani_data(a.bastani, a.messages)
    lessons, minutes = kestin_data(a.kestin)
    data = {
        "hepiRanks": hepi_ranks(a.hepi_wow),
        "hepiTrend": hepi_trend(a.hepi_wow),
        "bastaniSessions": sessions,
        "bastaniMessages": messages,
        "kestinScores": lessons,
        "kestinMinutes": minutes,
    }
    OUT.write_text(
        "// Generated by data/prepare_time_distributions.py. Do not edit by hand.\n"
        "window.TD_DATA = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n",
        encoding="utf-8",
    )
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
