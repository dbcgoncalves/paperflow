"""Automatic checks and progress estimates.

The checks are heuristics: they catch the frequent, mechanical slips
(missing pieces, an abstract that opens with the problem, no numbers in
the evaluation sentence, inconsistent terms, figures never cited...).
They cannot judge whether the Value is really first in the world --
that remains the author's job, recorded in the manual check sheets.
"""
from __future__ import annotations

import datetime as _dt
import re

from .model import (FIGURE_CHECKS, REVIEWER_CHECKS, THREE_POINT_CHECKS,
                    assembled_abstract, chosen_title, section)

STOPWORDS = set("""a an the of for to in on by with and or via using based
through from at as into onto its their our this that these those is are be
been being was were it which who whose than then so such per vs versus
over under between within without new novel proposed method approach""".split())

NEGATIVE_MARKERS = set("""no not non without lack lacking low poor slow
degraded inefficient unstable instability inaccurate inaccuracy limited
limitation large heavy high-cost costly bulky impossible missing unavailable
difficult difficulty insufficient inferior bad error errors noisy noise
nonuniform non-uniform irregular variation variability failure fails
degradation loss losses leakage drift damage uncontrolled unreliable
incompatible incompatibility complex complexity narrow weak
inconsistent inhomogeneous inhomogeneity defects defective unpredictable
uneven imprecise impractical inaccessible incomplete inability unable
infeasible hard expensive fragile unwanted parasitic slowly
unsolved unresolved poorly""".split())

COMPARISON_MARKERS = ("than", "compared", "comparison", "conventional",
                      "baseline", "outperform", "improve", "improvement",
                      "reduction", "reduced", "increase", "times", "%",
                      "state-of-the-art", "best", "highest", "lowest",
                      "previous", "existing", "versus", "vs")

AUX_VERBS = {"is", "are", "was", "were", "can", "could", "will", "would",
             "should", "may", "might", "must", "does", "do", "did", "has",
             "have", "had"}

LEVEL_ICON = {"ok": "✔", "warn": "⚠", "fail": "✖", "info": "ℹ"}


# --------------------------------------------------------------------------
# text helpers
# --------------------------------------------------------------------------
def words(text: str) -> list[str]:
    return re.findall(r"[A-Za-z][A-Za-z0-9\-']*", text or "")


def content_words(text: str) -> list[str]:
    return [w.lower() for w in words(text) if w.lower() not in STOPWORDS
            and len(w) > 2]


def stem(w: str) -> str:
    w = w.lower()
    for suf in ("ations", "ation", "ities", "ity", "ness", "ments", "ment",
                "ings", "ing", "ies", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            return w[: -len(suf)]
    return w


def stems(text: str) -> set[str]:
    return {stem(w) for w in content_words(text)}


def word_count(text: str) -> int:
    if "\\" in (text or ""):  # LaTeX: count the readable words only
        from .latex import to_plain
        text = to_plain(text)
    return len(re.findall(r"\S+", text or ""))


def sentence_count(text: str) -> int:
    text = (text or "").strip()
    if not text:
        return 0
    # avoid splitting on "e.g.", "Fig.", "et al.", decimals
    t = re.sub(r"\b(e\.g|i\.e|et al|Fig|Figs|Eq|Eqs|Ref|Refs|vs|approx|in|No|Nos)\.",
               r"\1", text)
    t = re.sub(r"(\d)\.(\d)", r"\1\2", t)
    return len([s for s in re.split(r"[.!?]+(?:\s|$)", t) if s.strip()])


def has_number(text: str) -> bool:
    return bool(re.search(r"\d", text or ""))


def is_negative(text: str) -> bool:
    ws = [w.lower() for w in words(text)]
    return any(w in NEGATIVE_MARKERS or w.startswith("non-") for w in ws)


def looks_like_noun_phrase(text: str) -> bool:
    t = (text or "").strip()
    if not t:
        return False
    if t.endswith((".", "!", "?")):
        return False
    ws = [w.lower() for w in words(t)]
    if any(w in AUX_VERBS for w in ws):
        return False
    if ws and ws[0] in ("we", "it", "this", "they", "to"):
        return False
    return True


def repeated_words(*texts: str) -> set[str]:
    seen, dup = set(), set()
    for t in texts:
        local = set()
        for w in content_words(t):
            s = stem(w)
            if s in local or s in seen:
                dup.add(w)
            local.add(s)
        seen |= local
    return dup


def days_left(deadline: str):
    try:
        d = _dt.date.fromisoformat(deadline.strip())
    except (ValueError, AttributeError):
        return None
    return (d - _dt.date.today()).days


# --------------------------------------------------------------------------
# 3-point analysis hints (shown next to the manual check sheet)
# --------------------------------------------------------------------------
def three_point_hints(p: dict) -> dict:
    tp = p["three_point"]
    v, t, pr = tp["value"], tp["trick"], tp["problem"]
    h = {}
    if not (v and t and pr):
        h["nouns"] = ("info", "Fill in Value, Trick and Problem first.")
    else:
        bad = [n for n, x in (("Value", v), ("Trick", t), ("Problem", pr))
               if not looks_like_noun_phrase(x)]
        h["nouns"] = (("warn", "Looks like a sentence: " + ", ".join(bad))
                      if bad else ("ok", "All three read as noun phrases."))
    # Value and Problem are *supposed* to share words; check V/T and each item
    dup = repeated_words(v, t) | repeated_words(pr)
    h["no_redundancy"] = (("warn", "Repeated: " + ", ".join(sorted(dup)))
                          if dup else ("ok", "No repeated word in Value/Trick."))
    h["value_first"] = ("info", "Only you can confirm this - compare with "
                        "the most relevant literature.")
    le = p["logic"]
    h["trick_effect"] = (("ok", "antiEffect defined: " + le["antieffect"])
                         if le.get("antieffect") else
                         ("warn", "Define the antiEffect on the Logical "
                          "Structure page."))
    if pr:
        h["problem_negative"] = (("ok", "Contains a negative marker.")
                                 if is_negative(pr) else
                                 ("warn", "No negative word found - is it "
                                  "really something bad?"))
    if v and pr:
        shared = stems(v) & stems(pr)
        neg_v = is_negative(v)
        if neg_v:
            h["opposite"] = ("warn", "The Value itself sounds negative.")
        elif shared and is_negative(pr):
            h["opposite"] = ("ok", "Share the core words: "
                             + ", ".join(sorted(shared)))
        else:
            h["opposite"] = ("warn", "Value and Problem share no core word - "
                             "are they really opposites?")
    return h


# --------------------------------------------------------------------------
# progress per stage (0..1)
# --------------------------------------------------------------------------
def _frac(items) -> float:
    items = list(items)
    return sum(1 for i in items if i) / len(items) if items else 0.0


def stage_progress(p: dict) -> dict:
    tp, lg, ab, it = p["three_point"], p["logic"], p["abstract"], p["intro"]
    prog = {}
    prog["dashboard"] = _frac([p["meta"]["working_title"], p["meta"]["journal"],
                               p["meta"]["authors"]])
    prog["three_point"] = 0.7 * _frac([tp["value"], tp["trick"], tp["problem"],
                                       tp["problem_negated"]]) + \
        0.3 * _frac(tp["checks"].get(k) for k, _ in THREE_POINT_CHECKS)
    prog["logic"] = _frac(lg.values())
    prog["title"] = _frac([chosen_title(p) if (p["title"]["F"] or p["title"]["G"]) else "",
                           p["title"]["topic_sentence"],
                           p["conventional"]["first_author"],
                           p["conventional"]["title_start"]])
    sl = p["slides"]
    prog["slides"] = (0.5 * _frac(s["message"] for s in sl) +
                      0.5 * _frac(s["status"] == "done" for s in sl)) if sl else 0
    prog["abstract"] = _frac([ab["topic"], ab["trick_effect"],
                              ab["trick_details"], ab["evaluation"]])
    prog["intro"] = _frac([it["applications"], it["most_relevant"],
                           it["last_paragraph"]])
    prog["manuscript"] = _frac(s["text"].strip() for s in p["sections"])
    figs = p["figures"]
    prog["figures"] = _frac(
        bool(f["message"] and f["description"]) and
        all(f["checks"].get(k) for k, _ in FIGURE_CHECKS) for f in figs) \
        if figs else 0
    prog["terminology"] = 1.0 if p["glossary"] else 0.0
    prog["review"] = _frac(p["review"]["checks"].get(k) for k, _ in REVIEWER_CHECKS)
    prog["submission"] = _frac(i["done"] for i in p["submission"]["checklist"])
    return prog


# --------------------------------------------------------------------------
# full review
# --------------------------------------------------------------------------
def run_all_checks(p: dict) -> list[tuple[str, str, str]]:
    """Return (stage_key, level, message) tuples."""
    out: list[tuple[str, str, str]] = []
    add = lambda st, lv, msg: out.append((st, lv, msg))
    tp, lg, ab = p["three_point"], p["logic"], p["abstract"]

    # ---- 3-point analysis
    for k, name in (("value", "Value"), ("trick", "Trick"), ("problem", "Problem")):
        if not tp[k].strip():
            add("three_point", "fail", f"{name} is empty - the whole paper "
                "rests on it.")
        elif len(words(tp[k])) > 14:
            add("three_point", "warn", f"{name} is long ({len(words(tp[k]))} "
                "words). Keep the box small: find a simple, impressive phrase.")
    for key, (lvl, msg) in three_point_hints(p).items():
        if lvl in ("warn", "fail"):
            label = dict(THREE_POINT_CHECKS).get(key, key)
            add("three_point", lvl, f"{label}: {msg}")
    unchecked = [lbl for k, lbl in THREE_POINT_CHECKS if not tp["checks"].get(k)]
    if unchecked:
        add("three_point", "info", f"{len(unchecked)} of {len(THREE_POINT_CHECKS)}"
            " items on the 3-point check sheet are not ticked yet.")

    # ---- logical structure
    empty = [k for k, v in lg.items() if not v.strip()]
    if empty:
        add("logic", "warn", "Logical structure incomplete: " + ", ".join(empty))
    if lg["effect"] and lg["antieffect"] and not (stems(lg["effect"]) & stems(lg["antieffect"])):
        add("logic", "warn", "Effect and antiEffect share no word - they "
            "should be opposites of the same thing.")
    if lg["value"] and tp["value"] and lg["value"].strip() != tp["value"].strip():
        add("logic", "info", "Value differs between Logical Structure and "
            "3-Point Analysis - keep one wording (spiral process).")

    # ---- title
    title = chosen_title(p)
    if not title:
        add("title", "fail", "No title yet.")
    else:
        miss = []
        if tp["value"] and not (stems(title) & stems(tp["value"])):
            miss.append("Value")
        if tp["trick"] and not (stems(title) & stems(tp["trick"])):
            miss.append("Trick")
        if miss:
            add("title", "warn", "Title does not contain words of the "
                + " and ".join(miss) + ".")
        else:
            add("title", "ok", "Title carries the Value and the Trick.")
    if not p["conventional"]["first_author"]:
        add("title", "warn", "Most relevant conventional technology not "
            "identified.")

    # ---- slides
    sl = p["slides"]
    no_msg = [s["title"] or "(untitled)" for s in sl if not s["message"].strip()]
    if no_msg:
        add("slides", "warn", f"{len(no_msg)} slide(s) without a key message: "
            + ", ".join(no_msg[:4]) + ("..." if len(no_msg) > 4 else ""))
    roles = {s["role"] for s in sl}
    for r in ("problem", "trick", "evaluation", "conclusion"):
        if r not in roles:
            add("slides", "warn", f"No slide with role '{r}'.")

    # ---- abstract
    abs_text = assembled_abstract(p)
    first = (ab["topic"] or "").strip()
    if not abs_text:
        add("abstract", "fail", "Abstract is empty.")
    else:
        if not re.match(r"^\s*This (paper|letter|article|work) (proposes|presents)",
                        abs_text):
            add("abstract", "warn", "Abstract does not open with 'This paper "
                "proposes/presents ...' - busy reviewers want the novelty first.")
        if first and is_negative(first):
            add("abstract", "warn", "The first sentence sounds like a problem. "
                "Start with what you propose, not with the problem.")
        if not ab["trick_effect"].strip():
            add("abstract", "warn", "Missing the 'Trick + verb + Effect' sentence.")
        n = sentence_count(ab["trick_details"])
        if n > 2:
            add("abstract", "warn", f"Trick details use {n} sentences (max 2).")
        ev = ab["evaluation"]
        if not ev.strip():
            add("abstract", "fail", "No evaluation sentence in the abstract.")
        else:
            if not has_number(ev):
                add("abstract", "warn", "Evaluation sentence has no numbers.")
            if not any(m in ev.lower() for m in COMPARISON_MARKERS):
                add("abstract", "warn", "Evaluation sentence does not compare "
                    "with the conventional technology.")
            if sentence_count(ev) > 1:
                add("abstract", "info", "Evaluation should fit in one sentence.")
        lim = _int(p["meta"]["abstract_word_limit"])
        wc = word_count(abs_text)
        if lim and wc > lim:
            add("abstract", "fail", f"Abstract has {wc} words (limit {lim}).")
        elif lim:
            add("abstract", "ok", f"Abstract length {wc}/{lim} words.")

    # ---- introduction
    it = p["intro"]
    if not it["last_paragraph"].strip():
        add("intro", "warn", "Last paragraph of the introduction (topic "
            "sentence + section roadmap) is missing.")
    elif "section" not in it["last_paragraph"].lower():
        add("intro", "info", "Last paragraph has no section roadmap.")
    if not it["most_relevant"].strip():
        add("intro", "warn", "Second-to-last paragraph (most relevant work and "
            "its Problem) is missing.")
    if it["applications"] and is_negative(it["applications"].split(".")[0]):
        add("intro", "info", "Introduction opens with a negative statement - "
            "consider opening with the application/benefit.")

    # ---- manuscript
    for s in p["sections"]:
        if not s["text"].strip():
            add("manuscript", "warn", f"Section '{s['heading']}' is empty.")
    concl = section(p, "conclusion")
    if concl and concl["text"].strip() and tp["value"] and \
            not (stems(concl["text"]) & stems(tp["value"])):
        add("manuscript", "warn", "The conclusion does not restate the Value.")
    full = "\n".join(s["text"] for s in p["sections"])
    lim = _int(p["meta"]["word_limit"])
    if lim:
        wc = word_count(full)
        add("manuscript", "fail" if wc > lim else "ok",
            f"Manuscript length {wc}/{lim} words.")

    # ---- LaTeX
    from .latex import problems as latex_problems
    for lvl, msg in latex_problems(p):
        add("manuscript", lvl, "LaTeX: " + msg)

    # ---- figures
    body = "\n".join(s["text"] for s in p["sections"] if s["key"] != "abstract")
    for i, f in enumerate(p["figures"], 1):
        name = f"Fig. {i} ({f['title'] or 'untitled'})"
        if not f["message"].strip():
            add("figures", "warn", f"{name}: no message defined.")
        if f["purpose"].startswith("Compare by numbers") and \
                f["chart_type"].lower().startswith("table"):
            add("figures", "warn", f"{name}: numeric comparison kept as a "
                "table - convert it to a graph.")
        if not re.search(rf"\b(Fig\.?|Figure)\s*{i}\b", body):
            add("figures", "warn", f"{name} is never referred to in the text.")
        if not f["description"].strip():
            add("figures", "info", f"{name}: no in-text description drafted.")
        miss = [lbl for k, lbl in FIGURE_CHECKS if not f["checks"].get(k)]
        if miss:
            add("figures", "info", f"{name}: {len(miss)} check-sheet item(s) "
                "open.")

    # ---- terminology
    for g in p["glossary"]:
        for syn in [x.strip() for x in g.get("avoid", "").split(",") if x.strip()]:
            hits = len(re.findall(rf"\b{re.escape(syn)}\b", full, re.I))
            if hits:
                add("terminology", "warn", f"'{syn}' used {hits}x - write "
                    f"'{g['term']}' instead.")

    # ---- submission
    d = days_left(p["meta"]["deadline"])
    if d is not None:
        lvl = "fail" if d < 0 else "warn" if d < 7 else "info"
        add("submission", lvl, f"{d} day(s) to the deadline." if d >= 0
            else f"Deadline passed {-d} day(s) ago.")
    todo = [i for i in p["submission"]["checklist"] if not i["done"]]
    if todo:
        add("submission", "info", f"{len(todo)} submission checklist item(s) open.")

    if not any(lv in ("fail", "warn") for _, lv, _ in out):
        add("review", "ok", "No warnings. Now ask a colleague to read it cold.")
    return out


def _int(x) -> int:
    try:
        return int(str(x).strip())
    except ValueError:
        return 0
