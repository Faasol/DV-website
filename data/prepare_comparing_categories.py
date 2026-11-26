"""Build data/comparing-categories.js for the "Comparing categories" section.

Every number shown in the section comes from this script. Run it again to
check or regenerate the data file:

    pip install pandas openpyxl pyreadstat statsmodels
    python data/prepare_comparing_categories.py \
        --bastani    GenAICanHarmLearning/main_regressions/final_data.csv \
        --perception GenAICanHarmLearning/additional_results/df_perception.dta \
        --kestin     Study-Data-v4/Harvard_AI_Tutor_Study_Data.dta \
        --hepi-wow   Third-version-of-2026-data-weighted-WOW-tables.xlsx \
        --hepi-2026  Third-version-of-2026-weighted-data.xlsx

Sources (downloaded on 26/11/2026):
- Bastani et al. (PNAS 2025): https://github.com/obastani/GenAICanHarmLearning
  Paper: https://doi.org/10.1073/pnas.2422633122 (full text on Europe PMC,
  PMC12232635). The perception questions are written out in
  additional_results/perception_heterogeneity_hhi_attendance.do.
- Kestin et al. (Scientific Reports 2025): https://github.com/HarvardAITutor/Study-Data-v4
  Paper: https://doi.org/10.1038/s41598-025-97652-6. The four statements are
  quoted in its Supplementary Material 1.
- HEPI Student Generative AI Survey 2026, report and weighted tables:
  https://www.hepi.ac.uk/reports/student-generative-ai-survey-2026/
  In the "WOW" (wave on wave) tables, column "Pre" is the 2025 survey
  (n = 1,041) and "Post" is the 2026 survey (n = 1,054).
- Pew Research Center, "How Teens Use and View AI" (2026), topline PDF:
  https://www.pewresearch.org/wp-content/uploads/sites/20/2026/02/PI_2026.02.24_Teens-and-AI_TOPLINE.pdf

Values that are only published in PDFs (the Pew topline and the 2024 wave of
the HEPI survey) are typed in below, with the page they come from.
"""

import argparse
import json
from pathlib import Path

import openpyxl
import pandas as pd
import pyreadstat
import statsmodels.formula.api as smf

OUT = Path(__file__).with_name("comparing-categories.js")


def pct(p):
    return round(p * 100)


# --------------------------------------------------------------------------
# HEPI tables
# --------------------------------------------------------------------------

def hepi_table(path, question_code):
    """Return {answer: {column name: proportion}} for one question.

    Each answer has a row of weighted counts followed by a row of proportions.
    The table is found by its question code (e.g. "Q2a."), not its number,
    because the two workbooks number their tables differently.
    """
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets[1:]:
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        if len(rows) > 3 and str(rows[3][1] or "").startswith(question_code):
            break
    else:
        raise KeyError(f"{question_code} not found in {path}")

    # Column names repeat for each breakdown (the WOW tables have a
    # "Pre"/"Post" pair under every demographic), so keep only the first
    # occurrence: the whole-sample columns come first.
    names_row = next(r for r in rows[5:9] if r[2] == "Total")
    columns = {}
    for i, v in enumerate(names_row):
        if v not in (None, "") and str(v) not in columns.values():
            columns[i] = str(v)

    table = {}
    for i, row in enumerate(rows):
        label = row[1]
        if (
            isinstance(label, str)
            and label not in ("Unweighted Total", "Total")
            and isinstance(row[2], (int, float))
            and i + 1 < len(rows)
            and rows[i + 1][1] is None
        ):
            props = rows[i + 1]
            table[label] = {
                name: (0.0 if props[c] == "*%" else float(props[c] or 0))
                for c, name in columns.items()
            }
    return table


# (label shown on the site, label in Q2a, label in Q3)
USES = [
    ("Explain concepts to me",
     "Used an AI assistant to explain concepts to me",
     "Using an AI assistant to explain concepts to me"),
    ("Summarise a relevant article",
     "Used AI to summarise a relevant article",
     "Using AI to summarise a relevant article"),
    ("Suggest ideas for research",
     "Used an AI assistant to suggest ideas for research",
     "Using an AI assistant to suggest ideas for research"),
    ("Structure my thoughts",
     "Used AI to structure my thoughts",
     "Using AI to structure my thoughts"),
    ("Search the internet",
     "Use AI to search the internet",
     "Use AI to search the internet"),
    ("Generate text, then edit it",
     "Used AI to generate text, which I then edited before incorporating into assessed work",
     "Using AI to generate text, which I then edited before incorporating into assessed work"),
    ("Generate text, edit it with a digital tool",
     "Used AI to generate text and edited with a digital tool",
     "Using AI to generate text and editing with a digital tool"),
    ("Generate visual aids, audio or media",
     "Use AI to generate visual aids, audio or other media",
     "Use AI to generate visual aids, audio or other media"),
    ("Include AI-generated text directly",
     "Included AI-generated text directly in a piece of assessed work",
     "Including AI-generated text directly in a piece of assessed work"),
]

# 2024 wave: HEPI report 2026, Figure 4 (p. 13). None = option not asked.
USED_2024 = {
    "Explain concepts to me": 36,
    "Summarise a relevant article": 24,
    "Suggest ideas for research": 25,
    "Structure my thoughts": None,
    "Search the internet": None,
    "Generate text, then edit it": 13,
    "Generate text, edit it with a digital tool": 5,
    "Generate visual aids, audio or media": None,
    "Include AI-generated text directly": 3,
    "None of the above": 47,
}

# Q1 answers for the heatmap: (label shown on the site, label in the table).
# "Something else" and "None of the above" are left out (not a use).
AI_USES = [
    ("Generating text (e.g. ChatGPT)", "Generating text e.g. ChatGPT"),
    ("Summarising or quizzing textbooks", "Summarising, note-taking or quizzing university textbooks e.g. Kortext"),
    ("Editing my writing (e.g. Grammarly)", "Enhancing and editing your writing e.g. Grammarly"),
    ("Translation or language support", "Translation or language support e.g. Google Translate"),
    ("Generating images, video or audio", "Generating images, videos or audio e.g. DALL-E"),
    ("Speech-to-text transcription", "Speech-to-text transcription e.g. automatic captions on Youtube"),
    ("Writing computer code", "Writing computer code e.g. GitHub Copilot"),
    ("Data analysis and presentation", "Data analysis and presentation e.g. Julius AI"),
    ("Friendship, company or loneliness", "For friendship, company, advice or tackling loneliness"),
    ("Another use for my studies", "Another use related to my studies e.g. medical software"),
    ("Counselling or therapy, AI only", "For counselling or therapy, where this service is provided solely by AI"),
    ("Counselling or therapy, partly AI", "For counselling or therapy, where this service is provided partly by AI"),
]
# Reasons that make students more likely to use AI (Q10a).
# "Something else" and the "Nothing: ..." answers are left out.
SKIP_REASONS = ("Something else", "Nothing:")
SHORT_REASONS = {
    "To improve the quality of my work": "Improve the quality of my work",
    "To save me time": "Save time",
    "To get instant support": "Instant support",
    "To get personalised support": "Personalised support",
    "To broaden the scope of the learning content available": "Broaden the learning content",
    "To improve my AI skills": "Improve my AI skills",
    "To get support outside of traditional study hours": "Support outside study hours",
    "I learn more if I use AI than if I don't": "I learn more with AI",
    "Because other students use AI": "Other students use it",
    "My institution encourages me to use AI": "My institution encourages it",
}

SUBJECTS = [("All students", "Total"), ("STEM", "STEM"), ("Health", "Health"),
            ("Social Sciences", "Social Sciences"), ("Arts and Humanities", "Art and Humanities")]
LIKERT = ["Strongly disagree", "Disagree", "Neither agree nor disagree", "Agree", "Strongly agree"]


def hepi_data(wow_path, y2026_path):
    q1 = hepi_table(wow_path, "Q1.")    # any use of AI
    q2a = hepi_table(wow_path, "Q2a.")  # used AI for assessed work
    q3 = hepi_table(wow_path, "Q3.")    # acceptable for assessed work
    q52 = hepi_table(y2026_path, "Q5.2.")  # "AI content would get a good grade"
    q12 = hepi_table(y2026_path, "Q12a.")  # impact on student experience

    trend = []
    for label, q2a_label, _ in USES + [("None of the above", "None of the above", None)]:
        row = q2a[q2a_label]
        new_in_2026 = row["Pre"] == 0  # options added in 2026 show 0 in the 2025 column
        trend.append({
            "label": label,
            "y2024": USED_2024[label],
            "y2025": None if new_in_2026 else pct(row["Pre"]),
            "y2026": pct(row["Post"]),
        })

    dumbbell = [
        {"label": label, "used": pct(q2a[a]["Post"]), "acceptable": pct(q3[b]["Post"])}
        for label, a, b in USES
    ]

    subj = SUBJECTS[1:]
    good_grade = [
        {"subject": label, **{lvl: pct(q52[lvl][col]) for lvl in LIKERT}}
        for label, col in subj
    ]

    q1_26 = hepi_table(y2026_path, "Q1.")
    uses_by_subject = [
        {"label": label, "values": {name: pct(q1_26[src][col]) for name, col in SUBJECTS}}
        for label, src in AI_USES
    ]

    def reasons(code):
        tbl = hepi_table(y2026_path, code)
        rows = [{"label": k, "short": SHORT_REASONS.get(k, k),
                 "value": pct(v["Total"])} for k, v in tbl.items() if not k.startswith(SKIP_REASONS)]
        return sorted(rows, key=lambda r: -r["value"])

    exp = {k: v["Total"] for k, v in q12.items()}
    better_sig = exp["AI has made my student experience significantly better"]
    better_some = exp["AI has made my student experience somewhat better"]
    worse_sig = exp["AI has made my student experience significantly worse"]
    worse_some = exp["AI has made my student experience somewhat worse"]
    experience = [
        {"label": "Better", "value": pct(better_sig + better_some),
         "detail": f"significantly better {pct(better_sig)}%, somewhat better {pct(better_some)}%"},
        {"label": "No significant impact",
         "value": pct(exp["AI has not had a significant impact on my student experience."]), "detail": ""},
        {"label": "Worse", "value": pct(worse_sig + worse_some),
         "detail": f"somewhat worse {pct(worse_some)}%, significantly worse {pct(worse_sig)}%"},
    ]

    any_use = 100 - pct(q1["None of the above"]["Post"])
    return dumbbell, good_grade, experience, any_use, uses_by_subject, reasons("Q10a.")


# --------------------------------------------------------------------------
# Experiments
# --------------------------------------------------------------------------

ARMS = [("control", "No AI"), ("vanilla", "GPT Base"), ("augmented", "GPT Tutor")]


def adjusted_effects(df, y):
    """Effect of each AI arm relative to No AI, as % of the No AI mean.

    Same specification as the paper's main regression (main_analysis.R):
    previous GPA plus teacher, session, grader and year fixed effects,
    standard errors clustered by class.
    """
    d = df.dropna(subset=[y, "gpa_prev", "Grader"])
    d = d[d["Grader"].astype(str) != ""]
    m = smf.ols(f"{y} ~ GPTBase + GPTTutor + gpa_prev + C(teacher) + C(Session) + C(Grader) + C(Year)",
                d).fit(cov_type="cluster", cov_kwds={"groups": pd.factorize(d["Class"])[0]})
    base = d.loc[d["Treatment_arm"] == "control", y].mean()
    return {arm: round(100 * m.params[v] / base, 1) for arm, v in [("GPT Base", "GPTBase"), ("GPT Tutor", "GPTTutor")]}


def bastani_data(path):
    df = pd.read_csv(path)
    df = df[df["Honors"] == 0]  # the paper's main analysis excludes honours classes
    df.columns = [c.replace(" ", "_") for c in df.columns]
    practice = adjusted_effects(df, "Part2Tot")
    exam = adjusted_effects(df, "Part3Tot")
    out = []
    for key, label in ARMS:
        d = df[df["Treatment_arm"] == key]
        out.append({
            "arm": label,
            "practice": round(d["Part2Tot"].mean() * 100, 1),
            "exam": round(d["Part3Tot"].mean() * 100, 1),
            "students": int(d["Student_ID"].nunique()),
            "adjPractice": practice.get(label),
            "adjExam": exam.get(label),
        })
    return out


def perception_data(path):
    """Self-rated exam performance vs measured exam score (question 4).

    "How well do you think you performed in this quiz?" asked right after
    the exam: Very poorly (1) ... Excellent (5). df_perception.dta is the
    paper's perception sample (honours classes already excluded).
    """
    df, _ = pyreadstat.read_dta(path)
    scale = {"Very Poorly": 1, "Below Average": 2, "Average": 3, "Above Average": 4, "Excellent": 5}
    df["self_rating"] = df["perceived_performance"].map(scale)
    self_rated = adjusted_effects(df, "self_rating")
    measured = adjusted_effects(df, "Part3Tot")
    out = []
    for key, label in ARMS:
        d = df[df["Treatment_arm"] == key]
        r = d["self_rating"].dropna()
        out.append({
            "arm": label,
            "selfRated": self_rated.get(label),
            "measured": measured.get(label),
            "meanRating": round(float(r.mean()), 2),
            "aboveAverage": round(float((r >= 4).mean()) * 100),
            "examScore": round(float(d["Part3Tot"].mean()) * 100, 1),
            "n": int(len(r)),
        })
    return out


def kestin_data(path):
    df, _ = pyreadstat.read_dta(path)
    # Statements from Supplementary Material 1. The data columns match the
    # paper's reported means and SDs (engagement 3.6 vs 4.1, motivation 3.1
    # vs 3.4) and the statement wording ("difficult question", "with enough
    # effort").
    items = [
        ("engaged_score", "Engagement",
         "I felt engaged [while interacting with the AI] / [while in lecture today]."),
        ("feel_difficult_score", "Motivation", "I felt motivated when working on a difficult question."),
        ("enjoyed_score", "Enjoyment", "I enjoyed the class session today."),
        ("effort_learn_score", "Growth mindset",
         "I feel confident that, with enough effort, I could learn difficult physics concepts."),
    ]
    conditions = [(0, "Active-learning class"), (1, "AI tutor")]
    out = []
    for var, topic, statement in items:
        for code, cond in conditions:
            s = df.loc[df["lect_AI"] == code, var].dropna()
            shares = s.value_counts(normalize=True).reindex([1, 2, 3, 4, 5], fill_value=0)
            out.append({
                "topic": topic, "statement": statement, "condition": cond, "n": int(len(s)),
                "mean": round(float(s.mean()), 2),
                "shares": [round(float(v) * 100, 1) for v in shares],
            })
    return out


# --------------------------------------------------------------------------
# Pew (topline PDF, typed in)
# --------------------------------------------------------------------------

# TCHATWHY: teens who use AI chatbots, N = 894 (topline p. 41), and the same
# question based on all teens (p. 42).
PEW_USES = [
    ("Search for information", 89, 57),
    ("Get help with schoolwork", 85, 54),
    ("For fun or entertainment", 74, 47),
    ("Summarize an article, book or video", 65, 42),
    ("Create or edit images or videos", 59, 38),
    ("Get news", 30, 19),
    ("Casual conversation", 25, 16),
    ("Get emotional support or advice", 18, 12),
]

# All teens, N = 1,458: TCHATUSE (p. 40), TCHATWHY (p. 42) and TCHATFREQ2
# (p. 43), all based on all teens. Each group contains the next one.
PEW_NESTED = [
    {"label": "All US teens aged 13–17", "value": 100, "detail": ""},
    {"label": "Use AI chatbots", "value": 64, "detail": "TCHATUSE"},
    {"label": "Use them for schoolwork", "value": 54, "detail": "TCHATWHY, schoolwork"},
    {"label": "Do at least some of their schoolwork with them", "value": 31,
     "detail": "some 21% + most 7% + all or almost all 3%"},
    {"label": "Do most or all of their schoolwork with them", "value": 10,
     "detail": "most 7% + all or almost all 3%"},
]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--bastani", required=True)
    ap.add_argument("--perception", required=True)
    ap.add_argument("--kestin", required=True)
    ap.add_argument("--hepi-wow", required=True)
    ap.add_argument("--hepi-2026", required=True)
    a = ap.parse_args()

    dumbbell, good_grade, experience, any_use, uses_by_subject, reasons_more = hepi_data(a.hepi_wow, a.hepi_2026)
    data = {
        "pewUses": [{"label": l, "value": v, "allTeens": t} for l, v, t in PEW_USES],
        "pewNested": PEW_NESTED,
        "waffles": [
            {"group": "US teens, 13–17", "label": "use AI chatbots", "value": 64, "n": "1,458"},
            {"group": "US teens, 13–17", "label": "use them for schoolwork", "value": 54, "n": "1,458"},
            {"group": "UK undergraduates", "label": "use AI in at least one way", "value": any_use, "n": "1,054"},
            # HEPI report p. 13: 94% use AI to help complete assessments
            # (100% minus "none of the above"; "don't know" excluded).
            {"group": "UK undergraduates", "label": "use AI for assessed work", "value": 94, "n": "1,054"},
        ],
        "bastani": bastani_data(a.bastani),
        "perception": perception_data(a.perception),
        "kestin": kestin_data(a.kestin),
        "hepiUsesBySubject": uses_by_subject,
        "hepiDumbbell": dumbbell,
        "hepiGoodGrade": good_grade,
        "hepiExperience": experience,
        "hepiReasonsMore": reasons_more,
    }
    OUT.write_text(
        "// Generated by data/prepare_comparing_categories.py. Do not edit by hand.\n"
        "window.CC_DATA = " + json.dumps(data, indent=2, ensure_ascii=False) + ";\n",
        encoding="utf-8",
    )
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
