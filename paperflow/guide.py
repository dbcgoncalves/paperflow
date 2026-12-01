"""Mentor notes shown at the top of each stage.

Paraphrased summary of A. K. Sugiyama's "Easy and Lazy Technical
Writing" method (IEEE SPS Distinguished Lecture). The method is his;
the wording here is a summary for use inside the tool.
"""

STAGES = [
    ("dashboard", "Project"),
    ("three_point", "1  3-Point Analysis"),
    ("logic", "2  Logical Structure"),
    ("title", "3  Title & Conventional Work"),
    ("slides", "4  Slide First"),
    ("abstract", "5  Abstract"),
    ("intro", "6  Introduction"),
    ("manuscript", "7  Grow Slides into Paper"),
    ("figures", "8  Figures"),
    ("terminology", "9  Terminology"),
    ("review", "10 Review"),
    ("submission", "11 Submission"),
]

# sidebar icon (glyph, colour) and phase for each stage
ICONS = {
    "dashboard": ("\u2302", "#8E8E93"), "three_point": ("\u2605", "#FF9500"),
    "logic": ("\u25B3", "#FF3B30"), "title": ("T", "#5856D6"),
    "slides": ("\u25AD", "#FF2D55"), "abstract": ("\u00B6", "#AF52DE"),
    "intro": ("\u2261", "#30B0C7"), "manuscript": ("\u270E", "#007AFF"),
    "figures": ("\u25A6", "#00C7BE"), "terminology": ("Aa", "#A2845E"),
    "review": ("\u2713", "#34C759"), "submission": ("\u27A4", "#5856D6"),
}
PHASES = [("", ["dashboard"]),
          ("Plan", ["three_point", "logic", "title"]),
          ("Build", ["slides"]),
          ("Write", ["abstract", "intro", "manuscript", "figures",
                     "terminology"]),
          ("Finish", ["review", "submission"])]
PHASE_OF = {k: ph for ph, ks in PHASES for k in ks}


def stage_title(key: str) -> str:
    """Stage name without its leading number."""
    import re
    return re.sub(r"^\d+\s+", "", dict(STAGES).get(key, key))


SHORT = {
    "dashboard":
        "The order is: Logic design (3-Point Analysis) → Slides → Paper. "
        "Do not start by writing text. Fill in the project details, then "
        "follow the stages on the left; the bars show how far each one is.",
    "three_point":
        "Write three noun phrases, each short enough to fit a small box: the "
        "VALUE (what is first/best in the world, the benefit), the TRICK "
        "(the novelty that delivers it) and the solved PROBLEM (the negative "
        "opposite of the Value, found in the most relevant prior work). "
        "Iterate: go back and forth between Value and Problem until they are "
        "exact opposites. Snapshot each iteration.",
    "logic":
        "Forward triangle (reality): a Cause produces an Effect that leads to "
        "the Problem, far from the Expectation. Backward triangle (your "
        "proposal): the Trick replaces the Cause, produces the antiEffect "
        "and therefore the Value. Effect/antiEffect and Problem/Value must be "
        "opposites. The reader's 'Aha!' comes from this symmetry.",
    "title":
        "Title F = Value + conjunction + Trick. Title G may add the Problem if "
        "that reads better. The abstract's topic sentence is simply 'This "
        "paper proposes/presents' + title. Then pin down the single most "
        "relevant conventional work: the one that has your Problem.",
    "slides":
        "Slide first: design a ~10-slide lecture before writing. Default "
        "allocation: background, most relevant work, its problem, trick + "
        "rationale, trick details (2), evaluation (3), conclusion. PREPARE "
        "them in this order: conclusion → trick details → trick → problem "
        "→ most relevant work → evaluation → background. One message per "
        "slide; reordering slides is the cheapest way to fix the logic.",
    "abstract":
        "Four pieces: (1) topic sentence - already done; (2) Trick + verb + "
        "Effect in ONE active sentence (the Effect is the other side of the "
        "Problem); (3) trick details and why they work, in at most TWO "
        "sentences; (4) evaluation in ONE sentence with essential conditions, "
        "numbers, and a comparison with the conventional work.",
    "intro":
        "Design it backwards. Start with the second-to-last paragraph: the "
        "most relevant work with its Value/Trick/Problem. Trace the research "
        "history back, one Value/Trick/Problem per paragraph. Paragraph 1 "
        "says how this field benefits daily life. The last paragraph is the "
        "topic sentence (copied from the abstract) + what each section does. "
        "Do not open the paper with the problem or a history lesson.",
    "manuscript":
        "Grow each slide into a paragraph or section: the slide's message "
        "becomes the paragraph's topic sentence, its bullets become the "
        "supporting sentences. Slides 1 → Introduction, 2-3 → Conventional "
        "technology, 4-6 → Proposed technology, 7-9 → Evaluations, "
        "10 → Conclusion (the Value). Rename sections to fit your journal.",
    "figures":
        "Numbers to compare → graph; qualitative features or lists "
        "(conditions, parameters, methods) → keep a table. Continuous change "
        "→ line chart; ratios → stacked bar or pie; relative values → bar "
        "chart. Decide the figure's MESSAGE first and design for it. Label "
        "axes, fonts ≥ body text, thick curves, legend inside, matching "
        "colours. In the text: the main message first, exceptions after.",
    "terminology":
        "One concept = one word, used everywhere. Write down each key term "
        "and the synonyms you must NOT use; the scan finds them in the "
        "manuscript. Inconsistent words make reviewers stop and re-think.",
    "review":
        "Reviewers are busy and may not be experts. They read the abstract "
        "(trick + results), the introduction's second-to-last paragraph (the "
        "problem) and the evaluation. They look for novelty and validation. "
        "Run the automatic checks, tick the reviewer's-eye list honestly, "
        "and log feedback from co-authors.",
    "submission":
        "Final checks against the journal's rules, then the cover letter "
        "and highlights - both drafted from your logic design so the story "
        "stays the same. Export the manuscript and submit.",
}

VALUE_KINDS = ["Enables something new (new function)",
               "Better performance (accuracy, stability, ...)",
               "Versatility (wide application)", "Quick start-up",
               "Simpler / parallel / regular structure or algorithm",
               "Other"]

TRICK_KINDS = ["New component", "New measure / index", "New process",
               "New or equivalent model / structure",
               "New cost function (optimisation)", "New ingredient(s)",
               "Redundancy removal", "Other"]

CONJUNCTIONS = ["with", "by", "using", "via", "based on", "through",
                "employing", "by means of"]

ABSTRACT_VERBS = ["prevents", "ensures", "eliminates", "enables", "reduces",
                  "suppresses", "guarantees", "increases", "avoids",
                  "compensates for", "removes", "decouples"]

PAIRED_WORDS = [
    ("heavy computation", "low complexity"), ("inefficient", "efficient"),
    ("bulky", "compact"), ("high power consumption", "low power"),
    ("slow convergence", "fast convergence"),
    ("degraded performance", "superior performance"),
    ("no analytical support", "analytical support"),
    ("no implementation", "implementation"), ("unstable", "stable"),
    ("inaccurate", "accurate"), ("non-uniform", "uniform"),
    ("low-quality", "high-quality"), ("narrow applicability", "versatility"),
    ("slow start-up", "quick start-up"), ("high noise", "low noise"),
    ("large variation", "small variation"), ("high cost", "low cost"),
    ("impossible", "possible"), ("unavailable", "available"),
    ("irregular structure", "regular structure"),
    ("sequential processing", "parallel processing"),
    ("high switching current", "low switching current"),
    ("thermal instability", "thermal stability"), ("low yield", "high yield"),
    ("poor reproducibility", "high reproducibility"),
    ("small signal", "large signal"), ("hysteretic", "hysteresis-free"),
]

FIG_PURPOSES = ["Compare by numbers", "Compare by characters (qualitative)",
                "List items (conditions, parameters, methods)"]
FIG_NATURE = ["Continuous change (vs time, field, ...)",
              "Ratios / parts of a whole", "Relative values between methods",
              "Other"]
CHART_FOR_NATURE = {
    FIG_NATURE[0]: "Line chart",
    FIG_NATURE[1]: "Stacked bar chart (or pie chart)",
    FIG_NATURE[2]: "Bar chart",
}
