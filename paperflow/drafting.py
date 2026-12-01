"""Template-based first drafts.

These never replace writing. They turn the logic design into a first
sentence you can then edit, so that the words used for the Value, the
Trick and the Problem stay the same everywhere in the paper.
"""
from __future__ import annotations

from .model import (assembled_abstract, chosen_title, compose_topic_sentence,
                    lower_first, section_number, sentence)

ROADMAP_VERBS = ["describes", "presents", "shows", "discusses", "concludes"]
SECTION_VERB = {"conventional": "describes", "proposed": "presents",
                "evaluation": "shows", "conclusion": "concludes"}
SECTION_OBJECT = {
    "conventional": "the most relevant conventional technology and its problem",
    "proposed": "the proposed {trick}",
    "evaluation": "evaluation results",
    "conclusion": "the paper",
}


def compose_title_f(p: dict) -> str:
    v = p["three_point"]["value"].strip()
    t = p["three_point"]["trick"].strip()
    conj = (p["title"].get("conjunction") or "with").strip()
    if not (v and t):
        return ""
    title = f"{v} {conj} {lower_first(t)}"
    return title[0].upper() + title[1:]


def compose_trick_effect(p: dict) -> str:
    a = p["abstract"]
    trick, verb, effect = a["ae_trick"].strip(), a["ae_verb"].strip(), \
        a["ae_effect"].strip()
    if not (trick and effect):
        return ""
    return sentence(f"{trick} {verb} {lower_first(effect)}")


def compose_evaluation(p: dict) -> str:
    a = p["abstract"]
    cond, res, comp = (a["ev_conditions"].strip(), a["ev_results"].strip(),
                       a["ev_comparison"].strip())
    if not res:
        return ""
    s = ""
    if cond:
        s += f"{cond}, "
    s += lower_first(res) if cond else res
    if comp:
        s += f", {comp}"
    return sentence(s)


def compose_solved_problem(value: str) -> str:
    v = value.strip()
    return f"No {lower_first(v)}" if v else ""


def draft_most_relevant(p: dict) -> str:
    c = p["conventional"]
    who = c["first_author"].strip()
    ref = _cite(p, c["ref_key"]) or " [ref]"
    lead = f"{who} et al.{ref}" if who else f"The most relevant work{ref}"
    parts = []
    if c["trick"].strip():
        parts.append(sentence(f"{lead} proposed {lower_first(c['trick'])}"))
    if c["value"].strip():
        parts.append(sentence(f"It achieves {lower_first(c['value'])}"))
    prob = c["problem"].strip() or p["three_point"]["problem"].strip()
    if prob:
        parts.append(sentence(f"However, it still suffers from "
                              f"{lower_first(prob)}"))
    return " ".join(parts)


def _cite(p: dict, key: str) -> str:
    key = (key or "").strip()
    if not key:
        return ""
    return f"~\\cite{{{key}}}" if p["meta"].get("latex_mode") else f" [{key}]"


def draft_history_paragraph(h: dict, p: dict | None = None) -> str:
    ref = _cite(p, h.get("ref", "")) if p else (
        f" [{h['ref']}]" if h.get("ref", "").strip() else "")
    parts = []
    if h.get("trick", "").strip():
        parts.append(sentence(f"In{ref or ' earlier work'}, "
                              f"{lower_first(h['trick'])} was introduced"
                              + (f" to obtain {lower_first(h['value'])}"
                                 if h.get("value", "").strip() else "")))
    elif h.get("value", "").strip():
        parts.append(sentence(f"{h['value']} was reported{ref}"))
    if h.get("problem", "").strip():
        parts.append(sentence(f"However, {lower_first(h['problem'])} remained"))
    return " ".join(parts)


def draft_roadmap(p: dict) -> str:
    trick = lower_first(p["three_point"]["trick"]) or "technique"
    out = []
    for s in p["sections"]:
        if s["key"] in ("abstract", "introduction"):
            continue
        n = section_number(p, s["key"])
        verb = SECTION_VERB.get(s["key"], "presents")
        obj = SECTION_OBJECT.get(s["key"], lower_first(s["heading"]))
        obj = obj.format(trick=trick)
        out.append(sentence(f"Section {n} {verb} {obj}"))
    return " ".join(out)


def draft_last_paragraph(p: dict) -> str:
    topic = p["abstract"]["topic"].strip() or compose_topic_sentence(p)
    parts = [topic, p["abstract"]["trick_effect"].strip(), draft_roadmap(p)]
    return " ".join(x for x in parts if x)


def assemble_introduction(p: dict) -> str:
    it = p["intro"]
    paras = [it["applications"]]
    paras += [h.get("text", "") for h in it["history"]]
    paras += [it["most_relevant"], it["last_paragraph"]]
    return "\n\n".join(x.strip() for x in paras if x and x.strip())


def draft_figure_description(p: dict, idx: int) -> str:
    f = p["figures"][idx]
    n = idx + 1
    title = f["title"].strip() or "the results"
    lead = (f"Figure~\\ref{{fig:{n}}}" if p["meta"].get("latex_mode")
            else f"Figure {n}")
    parts = [sentence(f"{lead} shows {lower_first(title)}")]
    if f["clear_at_glance"] == "yes":
        if f["message"].strip():
            parts.append(sentence(f["message"]))
        if f["extra"].strip():
            parts.append(sentence(f["extra"]))
    else:
        if f["extra"].strip():
            parts.append(sentence(f["extra"]))
        if f["message"].strip():
            parts.append(sentence("Overall, " + lower_first(f["message"])))
    return " ".join(parts)


def draft_highlights(p: dict) -> str:
    tp, a = p["three_point"], p["abstract"]
    lines = []
    if tp["value"]:
        lines.append(tp["value"])
    if a["trick_effect"]:
        lines.append(a["trick_effect"].rstrip("."))
    elif tp["trick"]:
        lines.append(tp["trick"])
    if a["ev_results"]:
        lines.append(a["ev_results"])
    if a["ev_comparison"]:
        lines.append(a["ev_comparison"])
    return "\n".join("- " + l[0].upper() + l[1:] for l in lines if l)


def draft_cover_letter(p: dict) -> str:
    m, tp = p["meta"], p["three_point"]
    title = chosen_title(p) or "[title]"
    journal = m["journal"] or "[journal]"
    who = m["corresponding"] or (m["authors"].split(",")[0].strip()
                                 if m["authors"] else "[name]")
    art = m["article_type"] or "article"
    lines = [
        "Dear Editor,",
        "",
        f"We are pleased to submit our manuscript entitled \"{title}\" for "
        f"consideration as a{'n' if art[:1].lower() in 'aeiou' else ''} {art} "
        f"in {journal}.",
        "",
    ]
    c = p["conventional"]
    if tp["problem"]:
        ctx = (f"Conventional approaches, such as the work of "
               f"{c['first_author']} et al., suffer from "
               if c["first_author"] else "Conventional approaches suffer from ")
        lines.append(sentence(ctx + lower_first(tp["problem"])))
    if p["abstract"]["trick_effect"]:
        lines.append(f"In this work, {lower_first(p['abstract']['trick_effect'])}")
    elif tp["trick"]:
        lines.append(sentence(f"In this work, we introduce {lower_first(tp['trick'])}"))
    if p["abstract"]["evaluation"]:
        lines.append(p["abstract"]["evaluation"])
    if tp["value"]:
        lines.append(sentence(f"To the best of our knowledge, this is the first "
                              f"demonstration of {lower_first(tp['value'])}"))
    lines += [
        "",
        f"We believe these results will interest the readership of {journal} "
        "because [explain the fit with the journal's scope].",
        "",
        "This manuscript has not been published and is not under "
        "consideration elsewhere. All authors have approved the submission "
        "and declare no conflict of interest.",
        "",
        "Sincerely,",
        who,
        m["affiliations"],
    ]
    return "\n".join(lines).strip() + "\n"
