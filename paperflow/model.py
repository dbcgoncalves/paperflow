"""Project data model for PaperFlow.

A project is a plain JSON-serialisable dict. Every stage of the
writing method stores its data under its own key. Loading merges the
file with the defaults, so older project files keep working when new
fields are added.
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import shutil
import uuid

SCHEMA_VERSION = 1
FILE_SUFFIX = ".paper.json"

# --------------------------------------------------------------------------
# Slide roles: (display name, order of preparation, default section key)
# Order of preparation follows the method: conclusion first, then the trick
# details, the trick, the problem, the most relevant work, the evaluation and
# finally the background.
# --------------------------------------------------------------------------
SLIDE_ROLES = {
    "background":    ("Background (relevant research)",    7, "introduction"),
    "most_relevant": ("Most relevant research",            5, "conventional"),
    "problem":       ("Problem of the most relevant work", 4, "conventional"),
    "trick":         ("Trick and its rationale",           3, "proposed"),
    "trick_detail":  ("Details of the Trick",              2, "proposed"),
    "evaluation":    ("Evaluation (conditions/results)",   6, "evaluation"),
    "conclusion":    ("Conclusion (the Value)",            1, "conclusion"),
    "other":         ("Other",                             8, ""),
}

DEFAULT_SLIDE_PLAN = [
    ("background", "Background"),
    ("most_relevant", "Most relevant research"),
    ("problem", "Problem of the most relevant research"),
    ("trick", "Proposed trick and rationale"),
    ("trick_detail", "Trick details (1)"),
    ("trick_detail", "Trick details (2)"),
    ("evaluation", "Evaluation conditions"),
    ("evaluation", "Evaluation results (1)"),
    ("evaluation", "Evaluation results (2)"),
    ("conclusion", "Conclusion"),
]

DEFAULT_SECTIONS = [
    ("abstract", "Abstract"),
    ("introduction", "Introduction"),
    ("conventional", "Conventional Technology"),
    ("proposed", "Proposed Technology"),
    ("evaluation", "Evaluations"),
    ("conclusion", "Conclusion"),
]

THREE_POINT_CHECKS = [
    ("nouns", "Value, Trick and Problem are all noun phrases"),
    ("no_redundancy", "No redundancy (the same word is not used twice)"),
    ("value_technology", "The Value is a technology"),
    ("value_benefit", "The Value is a benefit"),
    ("value_first", "The Value is first / best in the world"),
    ("value_kind", "The Value is a situation, a characteristic or an item"),
    ("trick_effect", "The Trick enables the Value through an effect"),
    ("trick_novel", "The Trick represents the novelty"),
    ("problem_negative", "The Problem is something negative"),
    ("opposite", "The Problem and the Value are opposite to each other"),
]

FIGURE_CHECKS = [
    ("chart_type", "Chart type suits the data"),
    ("message", "Chart is designed to convey the message best"),
    ("axis_labels", "Both axes have a label (with units)"),
    ("font_min", "Fonts are large enough (≥ 24 pt if drawn at slide size)"),
    ("font_body", "Graph font size ≥ body text font size at print size"),
    ("tick_spacing", "Tick spacing is sparse enough to read"),
    ("thickness", "Different line thicknesses/types highlight the proposal"),
    ("legend_inside", "Legend sits inside the plot, next to the curves"),
    ("colors", "Label colours match their curves"),
]

REVIEWER_CHECKS = [
    ("novelty", "Novelty/originality is stated in the abstract (the Trick)"),
    ("validation", "Experimental validation shows how good it is, with numbers"),
    ("comparison", "Results are compared with the conventional technology"),
    ("value_trick", "Value (what) and Trick (how) are explicit"),
    ("logic", "The logic flows: Problem -> Trick -> Effect -> Value"),
    ("no_questions", "A reader never needs to stop and re-think"),
    ("predictable", "Each paragraph lets the reader predict the next one"),
    ("graphs", "Graphs are used rather than tables for numeric comparison"),
    ("terms", "Terminology is consistent (one word per concept)"),
    ("busy_reader", "A busy non-expert gets the point from abstract + figures"),
]

DEFAULT_SUBMISSION_CHECKLIST = [
    "Read the journal's guide for authors (scope, article type, format)",
    "Abstract within the word limit",
    "Manuscript within the page/word limit",
    "Title is Value + conjunction + Trick (or an improved variant)",
    "References complete and in the journal's style",
    "Figures at final size, fonts ≥ body text, vector or ≥ 300 dpi",
    "Figure captions and in-text descriptions checked",
    "Units, symbols and abbreviations defined at first use",
    "All co-authors have read and approved the final version",
    "Author contributions / funding / acknowledgements",
    "Data availability and conflict-of-interest statements",
    "Supplementary material prepared",
    "Cover letter written",
    "Highlights / graphical abstract (if required)",
    "Suggested reviewers (if required)",
    "Final proofreading (spelling, consistent terminology)",
]

STATUS_OPTIONS = ["Logic design", "Slides", "Drafting", "Internal review",
                  "Ready to submit", "Submitted", "Under review",
                  "Revision", "Accepted", "Rejected"]


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


def new_id() -> str:
    return uuid.uuid4().hex[:8]


def new_slide(role: str = "other", title: str = "") -> dict:
    return {"id": new_id(), "role": role, "title": title, "message": "",
            "content": "", "figures": "", "status": "to do",
            "section": SLIDE_ROLES.get(role, SLIDE_ROLES["other"])[2]}


def new_figure() -> dict:
    return {"id": new_id(), "title": "", "slide_id": "", "purpose": "",
            "data_nature": "", "chart_type": "", "message": "",
            "clear_at_glance": "yes", "extra": "", "description": "",
            "file": "", "position": "top", "checks": {}}


def default_project() -> dict:
    return {
        "schema": SCHEMA_VERSION,
        "id": new_id(),
        "created": _now(),
        "modified": _now(),
        "meta": {
            "working_title": "", "authors": "", "affiliations": "",
            "corresponding": "", "journal": "", "article_type": "",
            "abstract_word_limit": "200", "word_limit": "",
            "deadline": "", "status": "Logic design", "submitted_on": "",
            "notes": "", "archived": False,
            "latex_mode": False, "latex_template": "revtex-aps",
        },
        "three_point": {
            "superiority": "", "single_word": "",
            "value": "", "value_kind": "", "trick": "", "trick_kind": "",
            "problem": "", "problem_negated": "", "problem_positive": "",
            "checks": {}, "history": [],
        },
        "logic": {
            "expectation": "", "cause": "", "effect": "", "reality": "",
            "value": "", "trick": "", "antieffect": "", "problem": "",
        },
        "title": {"conjunction": "with", "F": "", "G": "", "chosen": "F",
                  "verb": "proposes", "topic_sentence": ""},
        "conventional": {"first_author": "", "title_start": "", "venue": "",
                         "date": "", "value": "", "trick": "", "problem": "",
                         "ref_key": ""},
        "slides": [new_slide(r, t) for r, t in DEFAULT_SLIDE_PLAN],
        "abstract": {"topic": "", "ae_trick": "", "ae_verb": "prevents",
                     "ae_effect": "", "trick_effect": "", "trick_details": "",
                     "ev_conditions": "", "ev_results": "",
                     "ev_comparison": "", "evaluation": ""},
        "intro": {"applications": "", "history": [], "most_relevant": "",
                  "last_paragraph": ""},
        "sections": [{"key": k, "heading": h, "text": ""}
                     for k, h in DEFAULT_SECTIONS],
        "figures": [],
        "bib": {"path": "", "content": ""},
        "glossary": [],
        "review": {"checks": {}, "rounds": []},
        "submission": {
            "checklist": [{"item": i, "done": False}
                          for i in DEFAULT_SUBMISSION_CHECKLIST],
            "highlights": "", "cover_letter": "", "reviewers": "",
        },
    }


# --------------------------------------------------------------------------
# Dotted-path access, e.g. get_path(p, "three_point.value")
# --------------------------------------------------------------------------
def get_path(data: dict, path: str, default=""):
    cur = data
    for part in path.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return default
    return cur


def set_path(data: dict, path: str, value) -> None:
    parts = path.split(".")
    cur = data
    for part in parts[:-1]:
        cur = cur.setdefault(part, {})
    cur[parts[-1]] = value


def _merge(defaults, loaded):
    """Recursively fill keys missing from *loaded* with *defaults*."""
    if isinstance(defaults, dict) and isinstance(loaded, dict):
        out = dict(loaded)
        for k, v in defaults.items():
            out[k] = _merge(v, loaded[k]) if k in loaded else copy.deepcopy(v)
        return out
    return loaded


def load_project(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as fh:
        data = json.load(fh)
    data = _merge(default_project(), data)
    # list items may also miss newer keys
    data["slides"] = [_merge(new_slide(), s) for s in data["slides"]]
    data["figures"] = [_merge(new_figure(), f) for f in data["figures"]]
    return data


def display_title(p: dict) -> str:
    return chosen_title(p) or p["meta"].get("working_title") or "Untitled paper"


def save_project(path: str, data: dict) -> None:
    data["modified"] = _now()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
    if os.path.exists(path):  # keep the previous version in .backups/
        try:
            bdir = os.path.join(os.path.dirname(path) or ".", ".backups")
            os.makedirs(bdir, exist_ok=True)
            shutil.copy2(path, os.path.join(bdir, os.path.basename(path) + ".bak"))
        except OSError:
            pass
    os.replace(tmp, path)


# --------------------------------------------------------------------------
# Derived text used by several stages
# --------------------------------------------------------------------------
def chosen_title(p: dict) -> str:
    t = p["title"]
    title = t.get("G") if t.get("chosen") == "G" and t.get("G") else t.get("F")
    return (title or p["meta"].get("working_title") or "").strip()


def lower_first(s: str) -> str:
    s = s.strip()
    if len(s) > 1 and s[0].isupper() and not s[1].isupper():
        return s[0].lower() + s[1:]
    return s


def sentence(s: str) -> str:
    s = " ".join(s.split())
    if s and s[-1] not in ".!?":
        s += "."
    if s:
        s = s[0].upper() + s[1:]
    return s


def compose_topic_sentence(p: dict) -> str:
    title = chosen_title(p)
    if not title:
        return ""
    verb = p["title"].get("verb") or "proposes"
    return sentence(f"This paper {verb} {lower_first(title)}")


def assembled_abstract(p: dict) -> str:
    a = p["abstract"]
    parts = [a.get("topic") or compose_topic_sentence(p),
             a.get("trick_effect"), a.get("trick_details"),
             a.get("evaluation")]
    return " ".join(x.strip() for x in parts if x and x.strip())


def section(p: dict, key: str) -> dict | None:
    for s in p["sections"]:
        if s["key"] == key:
            return s
    return None


def section_number(p: dict, key: str) -> int:
    """Section number as it appears in the paper (abstract unnumbered)."""
    n = 0
    for s in p["sections"]:
        if s["key"] == "abstract":
            continue
        n += 1
        if s["key"] == key:
            return n
    return 0
