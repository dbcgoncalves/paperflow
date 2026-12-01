"""The Method: a comprehensive guide to the writing method PaperFlow follows.

Method by Akihiko K. Sugiyama (Damas.cus Corporation; Tokyo Metropolitan
University), presented in the IEEE Signal Processing Society Distinguished
Lecture "Easy and Lazy Technical Writing: Solid logic to invoke an
Aha-Experience" (2025). This is a summary in our own words for use while
writing; the original lecture is the reference.
"""
from __future__ import annotations

import tkinter as tk

from . import guide as G
from .widgets import (COL, PillButton, Rounded, ScrollFrame, WrapLabel, pill,
                      round_rect)

AUTHOR = ("Akihiko K. Sugiyama, Damas.cus Corporation and Tokyo "
          "Metropolitan University")
LECTURE = ("“Easy and Lazy Technical Writing: Solid logic to invoke an "
           "Aha-Experience”, IEEE Signal Processing Society "
           "Distinguished Lecture (2025)")

# Block types: ("p", text) ("h", text) ("bullets", [..]) ("steps", [..])
# ("table", headers, rows) ("tip", text) ("example", title, [blocks])
# ("diagram", name) ("stage", key) ("check", [..])
# which chapter explains each PaperFlow stage
STAGE_CHAPTER = {"dashboard": "overview", "three_point": "three_point",
                 "logic": "logic", "title": "title", "slides": "slides",
                 "abstract": "abstract", "intro": "intro",
                 "manuscript": "slides", "figures": "figures",
                 "terminology": "overview", "review": "summary",
                 "submission": "summary"}

CHAPTERS = [
    {"id": "overview", "title": "Overview", "glyph": "⌂", "color": "#8E8E93",
     "lead": "Why the method exists, what reviewers look for, and the "
             "order of work: logic first, then slides, then the paper.",
     "blocks": [
         ("h", "The problem it solves"),
         ("p", "Talks and papers, from students and from invited experts "
               "alike, most often fail for the same reason: the story line "
               "is not logical. And writing takes too long, because the steps "
               "are not clear and feedback changes wording from one occasion "
               "to the next."),
         ("p", "The method answers both: a 3-Point Analysis (Value, Trick, "
               "Problem) that fixes the logic, and a step-by-step procedure "
               "with fixed terminology, so every sentence of the paper can be "
               "derived from a few well-chosen words."),
         ("h", "Who you are writing for"),
         ("p", "The goal of writing a paper is to get it accepted. Reviewers "
               "are busy and may not be experts in your exact topic. They "
               "look for two things:"),
         ("steps", ["Novelty / originality: what is new (the Value) and how "
                    "it is achieved (the Trick).",
                    "Experimental validation: how good it is, shown clearly "
                    "and compared with the conventional technology."]),
         ("p", "So be kind to them: a clear Value and Trick, a solid logic, "
               "and results that are visible at a glance (graphs with large "
               "fonts rather than tables)."),
         ("tip", "A well-written paper reads without stopping: the reader "
                 "never has to re-think a sentence, and can predict what "
                 "comes next. When the logic clicks, the reader has an "
                 "“Aha!” experience."),
         ("h", "The order of work"),
         ("diagram", "flow"),
         ("p", "Conventionally, people write the paper first, then summarise "
               "it into slides and read a script at the talk. The method "
               "reverses this: design the logic, build the slides (the "
               "lecture you would give), and only then grow each slide into "
               "a section of the paper. Slides force you to remove "
               "redundancy and make the logic visible; figures are drawn "
               "once and reused in the paper."),
         ("table", ["Phase", "What you do", "In PaperFlow"],
          [["1. Logic design", "3-Point Analysis, logical structure, "
            "title", "Stages 1 to 3"],
           ["2. Slide preparation", "Page allocation and order of "
            "preparation", "Stage 4"],
           ["3. Paper writing", "Abstract, introduction, grow slides into "
            "sections, figures", "Stages 5 to 9"],
           ["4. Finish", "Review and submit", "Stages 10 and 11"]]),
     ]},

    {"id": "three_point", "title": "3-Point Analysis", "glyph": "★",
     "color": "#FF9500",
     "lead": "Three noun phrases that carry the whole paper: the Value, the "
             "Trick, and the Problem it solves.",
     "blocks": [
         ("diagram", "three"),
         ("table", ["Point", "Question", "Becomes"],
          [["Value", "What is first or best in the world?",
            "The title and the abstract's topic sentence"],
           ["Trick", "What achieves the Value?", "The title (after the "
            "conjunction) and the novelty"],
           ["Problem", "What did the Value solve?", "The introduction "
            "(most relevant conventional work)"]]),
         ("h", "Value"),
         ("p", "The benefit, achievement or contribution: what your result "
               "makes possible for the people who use it. Typical kinds:"),
         ("bullets", ["Enabling something that was not possible (a new "
                      "function)",
                      "Better performance (more accurate, more stable, ...)",
                      "Versatility (wider application)",
                      "Quick start-up",
                      "A better structure or algorithm: simpler, parallel, "
                      "regular or symmetric (easier to make, compute or "
                      "maintain)"]),
         ("h", "How to find the Value"),
         ("steps", ["Identify your superiority over the most relevant "
                    "literature.",
                    "Ask: in a single word (a noun), what is the catch?",
                    "Make that word clearer and more accurate by modifying "
                    "or limiting it.",
                    "Re-confirm that it is the first in the world."]),
         ("h", "Trick"),
         ("p", "The solution that realises the Value. It represents the "
               "novelty, and its effect must lead to the Value. Typical "
               "kinds: a new component, a new measure or index, a new "
               "process, a new (or equivalent) model or structure, a new "
               "cost in an optimisation, new ingredients, or the removal of "
               "redundancy."),
         ("h", "Problem"),
         ("p", "The opposite of the Value, and it must be. It is something "
               "negative, it lies with the most relevant conventional work "
               "(or is a new problem identified in an application), and the "
               "Value appears exactly when the Problem disappears."),
         ("h", "Finding the solved Problem"),
         ("steps", ["D: write the Value with “no” or “not”.",
                    "E: say the same thing without “no” or "
                    "“not” (E may not exist).",
                    "Use D or E as the Problem."]),
         ("h", "Rules of the sheet"),
         ("bullets", ["Nouns only, for all three points.",
                      "Same small box for each, never a bigger box: if it "
                      "does not fit, find a simpler, more impressive "
                      "expression.",
                      "It is a spiral, not a one-pass task: improve the "
                      "words by going back and forth between Value and "
                      "Problem.",
                      "Value and Problem mirror each other: impossible vs "
                      "possible, missing vs available, a negative vs a "
                      "positive adjective."]),
         ("table", ["Problem (negative)", "Value (positive)"],
          [["heavy computation", "low complexity"],
           ["inefficient", "efficient"],
           ["slow convergence", "fast convergence"],
           ["degraded performance", "superior performance"],
           ["no analytical support", "analysis"],
           ["no implementation", "implementation"]]),
         ("check", ["Value, Trick and Problem are all nouns",
                    "No redundancy (no word used twice)",
                    "The Value is a technology and a benefit",
                    "The Value is first or best in the world",
                    "The Value is a situation, a characteristic or an item",
                    "The Trick enables the Value through an effect",
                    "The Trick represents the novelty",
                    "The Problem is something negative",
                    "The Problem and the Value are opposite"]),
         ("stage", "three_point"),
     ]},

    {"id": "logic", "title": "Logical Structure", "glyph": "△",
     "color": "#FF3B30",
     "lead": "Two triangles that explain why the Trick works, and where the "
             "reader's “Aha!” comes from.",
     "blocks": [
         ("p", "Reality is a forward chain: a Cause produces an Effect, and "
               "the Effect leads to the Problem, short of the Expectation. "
               "Your proposal is the backward chain: the Trick replaces the "
               "Cause, produces the opposite effect (the antiEffect), and the "
               "antiEffect delivers the Value."),
         ("diagram", "logic"),
         ("table", ["Forward triangle (reality)", "Backward triangle "
                    "(proposal)"],
          [["Expectation (the ideal)", "Value (the goal)"],
           ["Cause", "Trick (replaces the Cause)"],
           ["Effect", "antiEffect (the opposite of the Effect)"],
           ["Reality = Problem", "Problem (solved)"]]),
         ("tip", "When the pairs Cause/Trick, Effect/antiEffect and "
                 "Problem/Value are clean opposites, the reader sees the "
                 "logic at once: that is the “Aha!”."),
         ("stage", "logic"),
     ]},

    {"id": "example", "title": "Worked Example: Blue LED", "glyph": "✷",
     "color": "#5AC8FA",
     "lead": "The method applied to the blue light-emitting diode work "
             "(Nobel Prize in Physics 2014).",
     "blocks": [
         ("p", "In MOCVD growth of GaN, the reactant gas flows parallel to "
               "the substrate and diffuses before reaching it, so the "
               "crystal film is poor."),
         ("example", "Amano (1986)", [
             ("p", "Tricks: an angled substrate (the gas hits the substrate) "
                   "and a delivery tube with fast flow (the gas reaches its "
                   "close vicinity without diffusing). Effect: good "
                   "gas-substrate contact."),
             ("table", ["Point", "Words"],
              [["Value", "High-quality blue LD crystal deposition"],
               ["Trick", "Delivery tube for reactant gas"],
               ["Problem", "Low-quality blue LD crystal deposition"]]),
         ]),
         ("example", "Nakamura (1991)", [
             ("p", "Trick: a pressing gas, an inactive gas flowing "
                   "perpendicular to the substrate, that bends the reactant "
                   "gas onto it. Effect: good contact everywhere, hence "
                   "uniform growth."),
             ("table", ["Point", "Words"],
              [["Value", "Uniform blue LD crystal deposition"],
               ["Trick", "Pressing gas for reactant gas control"],
               ["Problem", "Non-uniform blue LD crystal deposition"],
               ["Title (F)", "Uniform blue LD crystal deposition with "
                "reactant gas control by pressing gas"],
               ["Most relevant work", "H. Amano, Appl. Phys. Lett., Feb. "
                "1986"]]),
             ("p", "The published abstract follows the four parts: it "
                   "presents a new MOCVD system with two flows (the Trick), "
                   "explains what each flow does (details), and reports a "
                   "uniform film over a 2-inch sapphire substrate with a "
                   "carrier concentration of 1×10¹⁸ cm⁻³ and a "
                   "Hall mobility of 200 cm²/Vs, the best for GaN grown "
                   "directly on sapphire by MOCVD (evaluation with numbers "
                   "and comparison)."),
         ]),
         ("tip", "In the Library, “Add the Worked Example” opens "
                 "this case as a complete PaperFlow paper."),
     ]},

    {"id": "title", "title": "Title and Topic Sentence", "glyph": "T",
     "color": "#5856D6",
     "lead": "The title and the first sentence of the abstract come "
             "straight out of the 3 points.",
     "blocks": [
         ("table", ["", "Recipe"],
          [["Title F", "Value + conjunction + Trick (“with”, "
            "“by”, “using”, ...)"],
           ["Title G", "All or part of Value, Trick and Problem, only if it "
            "reads better than F"],
           ["Topic sentence", "“This paper proposes / presents” "
            "+ the title"],
           ["Most relevant conventional work", "The prior work that has "
            "your Problem: 1st author, title, journal or conference, "
            "month and year"]]),
         ("stage", "title"),
     ]},

    {"id": "slides", "title": "Slide First", "glyph": "▭",
     "color": "#FF2D55",
     "lead": "Design the lecture before the paper: about ten slides, one "
             "message each, prepared in a fixed order.",
     "blocks": [
         ("bullets", ["Allocate pages, then design the logic: establish a "
                      "good Problem-Value pair (paired words help).",
                      "Select the figures and tables to use.",
                      "Fill in each page, then balance the allocation.",
                      "Reordering slides is the cheapest way to fix the "
                      "logic.",
                      "Use large fonts (24 pt or more): it removes "
                      "redundancy and makes the logic stand out."]),
         ("h", "Page allocation (10 slides)"),
         ("diagram", "pages"),
         ("h", "Order of preparation"),
         ("steps", ["Slide 10: conclusion (the Value)",
                    "Slides 5 to 6: details of the Trick",
                    "Slide 4: the Trick and why it works",
                    "Slide 3: the Problem of the most relevant work",
                    "Slide 2: the most relevant work",
                    "Slides 7 to 9: evaluation (conditions and results)",
                    "Slide 1: background (relevant research)"]),
         ("h", "From slides to paper"),
         ("table", ["Slides", "Paper section"],
          [["1  Background", "Introduction"],
           ["2 to 3  Most relevant work and its Problem", "Conventional "
            "technology"],
           ["4 to 6  Trick and its details", "Proposed technology"],
           ["7 to 9  Evaluation", "Evaluations"],
           ["10  Value", "Conclusion"]]),
         ("p", "Each slide grows into a section or a paragraph: the slide's "
               "message becomes the topic sentence, its bullets the "
               "supporting sentences. The abstract is written from the "
               "3 points."),
         ("stage", "slides"),
     ]},

    {"id": "abstract", "title": "Abstract", "glyph": "¶",
     "color": "#AF52DE",
     "lead": "Four parts, in this order, each with a fixed recipe.",
     "blocks": [
         ("steps", ["Topic sentence: already done (“This paper "
                    "proposes” + title).",
                    "Trick + verb + Effect, in one sentence.",
                    "Trick details and rationale, in at most two "
                    "sentences.",
                    "Evaluation in one sentence: essential conditions, "
                    "numbers from the results, comparison with the "
                    "conventional work (with numbers)."]),
         ("h", "Trick + verb + Effect"),
         ("p", "Active voice with the Trick as the subject is the most "
               "convincing. The Effect is the other side of the Problem, "
               "and it brings the Value; together, Trick and Effect explain "
               "the rationale to anyone, reviewers included."),
         ("example", "From the blue LED case", [
             ("bullets", ["Reactant-gas delivery by a tube prevents gas "
                          "diffusion.",
                          "Pressing gas ensures gas-substrate contact."]),
         ]),
         ("h", "Trick details"),
         ("p", "Name the components or operations of the Trick, then the "
               "partial effect of each and how they combine into the final "
               "effect."),
         ("h", "Describing results"),
         ("bullets", ["Object and conditions: specific and quantitative.",
                      "Results: quantitative (“as much as x %”, "
                      "“y % under condition z”).",
                      "Conditional superiority is fine (“for x, y is "
                      "better”)."]),
         ("h", "Do not start with the problem"),
         ("p", "Busy reviewers read the abstract (for the Trick and the "
               "results), the second-to-last paragraph of the introduction "
               "(for the Problem) and the evaluation (for validation). Most "
               "papers open with the problem or even a research history. "
               "That gives no information on novelty, frustrates reviewers, "
               "wastes space on the problem and leaves too little for the "
               "Trick."),
         ("stage", "abstract"),
     ]},

    {"id": "intro", "title": "Introduction", "glyph": "≡",
     "color": "#30B0C7",
     "lead": "Designed backwards, from the most relevant work to everyday "
             "applications.",
     "blocks": [
         ("diagram", "intro"),
         ("steps", ["Second-to-last paragraph: the most relevant "
                    "conventional work, with its Value, Trick and Problem "
                    "(that Problem is the one you solve).",
                    "Trace the research history backwards, one paragraph "
                    "per step, repeating Value, Trick and Problem in each.",
                    "First paragraph: general applications, how this field "
                    "benefits daily life.",
                    "Last paragraph: the topic sentence (copied from the "
                    "abstract) and what each section contains."]),
         ("h", "Describing the sections"),
         ("bullets", ["Location + description: “In the following "
                      "section, ... is described.”",
                      "Description + location (reversed order).",
                      "Section number + verb: analyses, describes, "
                      "discusses, explains, introduces, presents, proposes, "
                      "provides, reveals, shows, derives, proves."]),
         ("stage", "intro"),
     ]},

    {"id": "figures", "title": "Figures", "glyph": "▦",
     "color": "#00C7BE",
     "lead": "Turn tables into graphs, decide each figure's message, and "
             "make it readable at a glance.",
     "blocks": [
         ("h", "Table or graph?"),
         ("table", ["Purpose of the table", "Use"],
          [["Compare by numbers", "a graph"],
           ["Compare by characters (qualitative features)", "keep the "
            "table"],
           ["List items (conditions, parameters, methods)", "keep the "
            "table"]]),
         ("p", "Easy to read means: a graph rather than a table (no need to "
               "decode every value), the smallest possible movement of the "
               "eyes, and an intuitive picture that needs no conversion."),
         ("table", ["Data", "Chart"],
          [["Continuous change (time, field, ...)", "Line chart"],
           ["Ratios, parts of a whole", "Stacked bar or pie chart"],
           ["Relative values between methods", "Bar chart (mind the "
            "orientation)"]]),
         ("h", "Design for the message"),
         ("p", "Decide what the figure must say first, then shape it. In "
               "the lecture's example, a table of accuracies for several "
               "parameter values became a bar chart; since the method was "
               "insensitive to the parameter, those bars were merged into "
               "one mean-and-range bar, halving the number of bars with no "
               "loss of information. Align ordinates when comparing panels, "
               "and put time on the abscissa when combining quantities."),
         ("h", "Rules"),
         ("bullets", ["Label both axes, with units.",
                      "Scale font at least the body font; 24 pt minimum "
                      "when drawn at slide size. Avoid graphs straight out "
                      "of Python, Matlab or Excel.",
                      "Space the ticks for visibility.",
                      "Different thicknesses and line types: curve 3 pt, "
                      "frame 2.25 pt, ticks 0.75 pt, indication lines 1 pt.",
                      "Match label colours to their curves.",
                      "Put the legend inside the graph, next to the data; "
                      "group related curves with indication lines.",
                      "Too-long labels: abbreviate, use an acronym "
                      "(spelled out below the figure), slant the label, or "
                      "use general names (Prop, Conv 1) or author names."]),
         ("check", ["Chart type suits the data",
                    "Chart designed to convey the message",
                    "Both axes labelled",
                    "Fonts at least 24 pt (slide size)",
                    "Graph font size at least the body font size",
                    "Enough spacing between ticks",
                    "Different thicknesses for highlight",
                    "Legend inside the figure",
                    "Colours of lines and labels agree"]),
         ("h", "Describing a figure"),
         ("bullets", ["If the message is clear at a glance: state it (the "
                      "character of the proposed method), then add "
                      "comments on exceptions.",
                      "If not: stack clear partial messages, general "
                      "observations before exceptions, then the final "
                      "message.",
                      "Write it concisely: “Figure x shows ...”.",
                      "Keep the figure close to its text; drop figures the "
                      "story does not need.",
                      "Figures at the top of the page or column read "
                      "best."]),
         ("stage", "figures"),
     ]},

    {"id": "summary", "title": "Summary", "glyph": "✓",
     "color": "#34C759",
     "lead": "The whole method on one card.",
     "blocks": [
         ("steps", ["3-Point Analysis before preparing slides: identify the "
                    "Value, the Trick and the Problem; Value and Problem "
                    "are opposite.",
                    "Slide first, to establish a good logic.",
                    "The logical structure is the key: smooth reading with "
                    "no questions, and the next content is predictable.",
                    "Pay attention to the chart type: convert tables to "
                    "graphs designed for their message."]),
         ("stage", "review"),
     ]},
]


# ==========================================================================
# viewer
# ==========================================================================
class MethodView(tk.Frame):
    """Chapters on the left, the guide on the right."""

    def __init__(self, parent, open_stage=None):
        super().__init__(parent, bg=COL["bg"])
        self.open_stage = open_stage
        toc = tk.Frame(self, bg=COL["bg"], width=230)
        toc.pack(side="left", fill="y", padx=(22, 0))
        toc.pack_propagate(False)
        tk.Label(toc, text="CHAPTERS", bg=COL["bg"], fg=COL["tertiary"],
                 font="PF.caption_b", anchor="w").pack(fill="x", pady=(2, 6))
        self.sf = ScrollFrame(self)
        self.sf.pack(side="left", fill="both", expand=True)
        self.cards = {}
        self._build_intro()
        for ch in CHAPTERS:
            self.cards[ch["id"]] = self._chapter(ch)
            row = tk.Frame(toc, bg=COL["bg"], cursor="hand2")
            row.pack(fill="x", pady=1)
            ic = tk.Canvas(row, width=22, height=22, bg=COL["bg"],
                           highlightthickness=0)
            round_rect(ic, 1, 1, 21, 21, 6, fill=ch["color"],
                       outline=ch["color"])
            ic.create_text(11, 11, text=ch["glyph"], fill="white",
                           font="PF.icon")
            ic.pack(side="left")
            lbl = tk.Label(row, text=ch["title"], bg=COL["bg"],
                           fg=COL["text"], font="PF.body", anchor="w")
            lbl.pack(side="left", padx=8, pady=3)
            for w in (row, ic, lbl):
                w.bind("<Button-1>", lambda e, k=ch["id"]: self.goto(k))
                w.bind("<Enter>", lambda e, l=lbl: l.configure(fg=COL["accent"]))
                w.bind("<Leave>", lambda e, l=lbl: l.configure(fg=COL["text"]))
        tk.Frame(toc, bg=COL["bg"]).pack(fill="both", expand=True)
        WrapLabel(toc, "Method by " + AUTHOR + ".", bg=COL["bg"],
                  fg=COL["tertiary"], font="PF.caption").pack(fill="x",
                                                              pady=(0, 14))

    def goto(self, key):
        card = self.cards.get(key)
        if not card:
            return
        self.update_idletasks()
        total = max(1, self.sf.inner.winfo_height())
        self.sf.canvas.yview_moveto(max(0.0, (card.winfo_y() - 6) / total))

    # ------------------------------------------------------------ building
    def _build_intro(self):
        box = Rounded(self.sf.inner, fill=COL["guide"], radius=16, padx=22,
                      pady=18)
        box.pack(fill="x", padx=(18, 22), pady=(0, 16))
        b = box.inner
        tk.Label(b, text="THE METHOD", bg=COL["guide"], fg=COL["accent"],
                 font="PF.caption_b", anchor="w").pack(fill="x")
        tk.Label(b, text="Easy and Lazy Technical Writing", bg=COL["guide"],
                 fg=COL["text"], font="PF.title2", anchor="w").pack(fill="x")
        WrapLabel(b, "Solid logic to invoke an Aha-Experience", bg=COL["guide"],
                  fg=COL["muted"], font="PF.title3").pack(fill="x")
        WrapLabel(b, f"By {AUTHOR}. Presented as the {LECTURE}. PaperFlow "
                  "turns each step into a stage; this guide summarises the "
                  "method in our own words, so refer to the original lecture "
                  "for the full material.", bg=COL["guide"],
                  font="PF.callout").pack(fill="x", pady=(10, 0))

    def _chapter(self, ch):
        box = Rounded(self.sf.inner, fill=COL["card"], outline=COL["separator"],
                      radius=16, padx=22, pady=18)
        box.pack(fill="x", padx=(18, 22), pady=(0, 16))
        b = box.inner
        head = tk.Frame(b, bg=COL["card"])
        head.pack(fill="x")
        ic = tk.Canvas(head, width=40, height=40, bg=COL["card"],
                       highlightthickness=0)
        round_rect(ic, 1, 1, 39, 39, 10, fill=ch["color"], outline=ch["color"])
        ic.create_text(20, 20, text=ch["glyph"], fill="white",
                       font="PF.title3")
        ic.pack(side="left", padx=(0, 12))
        tt = tk.Frame(head, bg=COL["card"])
        tt.pack(side="left", fill="x", expand=True)
        tk.Label(tt, text=ch["title"], bg=COL["card"], fg=COL["text"],
                 font="PF.title2", anchor="w").pack(fill="x")
        WrapLabel(tt, ch["lead"], bg=COL["card"], fg=COL["muted"],
                  font="PF.callout").pack(fill="x")
        tk.Frame(b, bg=COL["separator"], height=1).pack(fill="x", pady=(12, 4))
        for blk in ch["blocks"]:
            self._block(b, blk, COL["card"])
        return box

    def _block(self, parent, blk, bg):
        kind = blk[0]
        if kind == "h":
            tk.Label(parent, text=blk[1], bg=bg, fg=COL["text"],
                     font="PF.headline", anchor="w").pack(fill="x",
                                                         pady=(12, 2))
        elif kind == "p":
            WrapLabel(parent, blk[1], bg=bg).pack(fill="x", pady=(2, 4))
        elif kind in ("bullets", "steps", "check"):
            for i, item in enumerate(blk[1], 1):
                row = tk.Frame(parent, bg=bg)
                row.pack(fill="x", pady=2)
                if kind == "steps":
                    pill(row, str(i), "white", COL["accent"]).pack(
                        side="left", anchor="n", padx=(0, 10))
                elif kind == "check":
                    cv = tk.Canvas(row, width=18, height=18, bg=bg,
                                   highlightthickness=0)
                    round_rect(cv, 1, 1, 17, 17, 4.5, fill=COL["card"],
                               outline="#B9B9BF")
                    cv.pack(side="left", anchor="n", padx=(2, 10), pady=1)
                else:
                    tk.Label(row, text="•", bg=bg, fg=COL["accent"],
                             font="PF.body_b").pack(side="left", anchor="n",
                                                    padx=(4, 10))
                WrapLabel(row, item, bg=bg).pack(side="left", fill="x",
                                                 expand=True)
        elif kind == "table":
            self._table(parent, blk[1], blk[2], bg)
        elif kind == "tip":
            box = Rounded(parent, fill="#FFF8E6", radius=12, padx=14, pady=10)
            box.pack(fill="x", pady=(8, 6))
            WrapLabel(box.inner, "✦  " + blk[1], bg="#FFF8E6",
                      font="PF.callout").pack(fill="x")
        elif kind == "example":
            box = Rounded(parent, fill="#F5F5F7", radius=12, padx=16, pady=12)
            box.pack(fill="x", pady=(8, 6))
            tk.Label(box.inner, text=blk[1], bg="#F5F5F7", fg=COL["text"],
                     font="PF.body_b", anchor="w").pack(fill="x")
            for sub in blk[2]:
                self._block(box.inner, sub, "#F5F5F7")
        elif kind == "diagram":
            self._diagram(parent, blk[1], bg)
        elif kind == "stage" and self.open_stage:
            row = tk.Frame(parent, bg=bg)
            row.pack(fill="x", pady=(12, 0))
            name = G.stage_title(blk[1])
            PillButton(row, f"Do it in PaperFlow: {name}  ›",
                       lambda k=blk[1]: self.open_stage(k), "plain").pack(
                side="left")

    def _table(self, parent, headers, rows, bg):
        box = Rounded(parent, fill=COL["card"], outline=COL["separator"],
                      radius=10, padx=2, pady=2)
        box.pack(fill="x", pady=(6, 6))
        t = tk.Frame(box.inner, bg=COL["card"])
        t.pack(fill="x")
        n = len(headers)
        for c in range(n):
            t.columnconfigure(c, weight=1, uniform="t")
        for c, h in enumerate(headers):
            tk.Label(t, text=h.upper(), bg="#F7F7F9", fg=COL["muted"],
                     font="PF.caption_b", anchor="w", padx=10,
                     pady=6).grid(row=0, column=c, sticky="nsew")
        for r, row in enumerate(rows, 1):
            for c, cell in enumerate(row):
                lab = WrapLabel(t, cell, bg=COL["card"], font="PF.callout",
                                padx=10, pady=5)
                lab.grid(row=r, column=c, sticky="nsew")
            if r < len(rows):
                tk.Frame(t, bg=COL["separator"], height=1).grid(
                    row=r, column=0, columnspan=n, sticky="sew")

    # ------------------------------------------------------------ diagrams
    def _diagram(self, parent, name, bg):
        cv = tk.Canvas(parent, height={"flow": 170, "three": 130,
                                       "logic": 300, "pages": 150,
                                       "intro": 210}[name],
                       bg=bg, highlightthickness=0)
        cv.pack(fill="x", pady=(8, 8))
        cv.bind("<Configure>", lambda e: getattr(self, "_d_" + name)(
            cv, e.width))

    @staticmethod
    def _box(cv, x, y, w, h, title, body, fill, edge, fg=None):
        round_rect(cv, x, y, x + w, y + h, 12, fill=fill, outline=edge,
                   width=1.5)
        if title:
            cv.create_text(x + w / 2, y + 14, text=title, fill=edge,
                           font="PF.caption_b")
        cv.create_text(x + w / 2, y + h / 2 + (6 if title else 0), text=body,
                       width=w - 16, justify="center", fill=fg or COL["text"],
                       font="PF.callout")

    def _d_flow(self, cv, W):
        cv.delete("all")
        rows = [("Conventional", ["Write paper", "Summarise into slides",
                                  "Read a script"], "#ECECEF", COL["muted"]),
                ("This method", ["Logic design (3 points)", "Slides",
                                 "Grow slides into paper",
                                 "Explain the slides"], COL["accent_soft"],
                 COL["accent"])]
        y = 14
        for label, steps, fill, edge in rows:
            cv.create_text(4, y + 26, text=label, anchor="w", fill=edge,
                           font="PF.body_b")
            x0, n = 130, len(steps)
            w = (W - x0 - 10 - (n - 1) * 26) / n
            for i, s in enumerate(steps):
                x = x0 + i * (w + 26)
                self._box(cv, x, y, w, 52, "", s, fill, edge)
                if i < n - 1:
                    cv.create_line(x + w + 4, y + 26, x + w + 22, y + 26,
                                   arrow="last", width=2, fill=edge)
            y += 80

    def _d_three(self, cv, W):
        cv.delete("all")
        items = [("VALUE", "first / best in the world", COL["orange"]),
                 ("TRICK", "what achieves it (novelty)", COL["accent"]),
                 ("PROBLEM", "opposite of the Value", COL["red"])]
        w = (W - 40) / 3
        for i, (t, s, col) in enumerate(items):
            x = i * (w + 20)
            round_rect(cv, x, 10, x + w, 110, 14, fill="white", outline=col,
                       width=2)
            cv.create_text(x + w / 2, 42, text=t, fill=col, font="PF.title3")
            cv.create_text(x + w / 2, 76, text=s, fill=COL["muted"],
                           font="PF.callout", width=w - 20, justify="center")

    def _d_logic(self, cv, W):
        cv.delete("all")
        bw = min(260, (W - 140) / 2)
        xl, xr = W * 0.25 - bw / 2, W * 0.75 - bw / 2
        ys = [30, 120, 210]
        left = [("CAUSE", "Gas diffusion"), ("EFFECT", "Poor gas-substrate "
                                                       "contact"),
                ("REALITY = PROBLEM", "Non-uniform crystal deposition")]
        right = [("TRICK", "Pressing gas"), ("ANTIEFFECT", "Good gas-substrate "
                                                           "contact"),
                 ("VALUE", "Uniform crystal deposition")]
        cv.create_text(xl + bw / 2, 12, text="Reality (forward)",
                       fill=COL["red"], font="PF.body_b")
        cv.create_text(xr + bw / 2, 12, text="Proposal (backward)",
                       fill=COL["ok"], font="PF.body_b")
        for (t, s), y in zip(left, ys):
            self._box(cv, xl, y, bw, 62, t, s, "#FFF1F0", COL["red"])
        for (t, s), y in zip(right, ys):
            self._box(cv, xr, y, bw, 62, t, s, "#EAF9EE", COL["ok"])
        for x in (xl, xr):
            for y0, y1 in zip(ys[:-1], ys[1:]):
                cv.create_line(x + bw / 2, y0 + 64, x + bw / 2, y1 - 2,
                               arrow="last", width=2, fill=COL["tertiary"])
        for y, lab in zip(ys, ["replaced by", "opposite", "opposite: Aha!"]):
            cv.create_line(xl + bw + 4, y + 31, xr - 4, y + 31, arrow="both",
                           dash=(4, 3), width=2, fill=COL["accent"])
            cv.create_text(W / 2, y + 20, text=lab, fill=COL["accent"],
                           font="PF.caption_i")
        cv.create_text(W / 2, 290, text="Example: Nakamura (1991), blue LED "
                       "crystal growth", fill=COL["tertiary"],
                       font="PF.caption")

    def _d_pages(self, cv, W):
        cv.delete("all")
        pages = [("1", "Background", 7), ("2", "Most relevant work", 5),
                 ("3", "Its Problem", 4), ("4", "Trick + rationale", 3),
                 ("5", "Trick details", 2), ("6", "Trick details", 2),
                 ("7", "Evaluation", 6), ("8", "Evaluation", 6),
                 ("9", "Evaluation", 6), ("10", "Conclusion (Value)", 1)]
        per_row = 10 if W >= 1000 else 5
        rows = -(-len(pages) // per_row)
        rh = 118
        height = rows * rh + 24
        if int(float(cv.cget("height"))) != height:
            cv.configure(height=height)
        w = (W - (per_row - 1) * 8) / per_row
        for i, (no, name, order) in enumerate(pages):
            x = (i % per_row) * (w + 8)
            y0 = (i // per_row) * rh
            round_rect(cv, x, y0 + 28, x + w, y0 + 108, 10, fill="#FFFFFF",
                       outline=COL["border"], width=1.5)
            cv.create_text(x + w / 2, y0 + 46, text=no, fill=COL["text"],
                           font="PF.headline")
            cv.create_text(x + w / 2, y0 + 80, text=name, width=w - 8,
                           justify="center", fill=COL["muted"],
                           font="PF.caption")
            round_rect(cv, x + w / 2 - 12, y0 + 4, x + w / 2 + 12, y0 + 22, 9,
                       fill=COL["pink"], outline=COL["pink"])
            cv.create_text(x + w / 2, y0 + 13, text=str(order), fill="white",
                           font="PF.caption_b")
        cv.create_text(0, height - 10, anchor="w", text="Pink badge = order "
                       "of preparation (1 first)", fill=COL["tertiary"],
                       font="PF.caption")

    def _d_intro(self, cv, W):
        cv.delete("all")
        paras = [("Paragraph 1", "Applications: how the field benefits "
                                 "daily life", "3. write third"),
                 ("Middle paragraphs", "Research history, each with Value, "
                                       "Trick and Problem", "2. trace back"),
                 ("Second-to-last", "Most relevant work: its Value, Trick "
                                    "and Problem", "1. write first"),
                 ("Last paragraph", "“This paper proposes ...” + "
                                    "what each section does", "4. from the "
                                                              "abstract")]
        h = 44
        for i, (t, s, o) in enumerate(paras):
            y = 6 + i * (h + 6)
            col = COL["accent"] if i == 2 else COL["teal"]
            round_rect(cv, 0, y, W - 150, y + h, 10, fill="#FFFFFF",
                       outline=col, width=1.5)
            cv.create_text(14, y + h / 2, anchor="w", text=t, fill=col,
                           font="PF.body_b")
            cv.create_text(180, y + h / 2, anchor="w", text=s,
                           fill=COL["text"], font="PF.callout",
                           width=W - 340)
            cv.create_text(W - 140, y + h / 2, anchor="w", text=o,
                           fill=COL["muted"], font="PF.caption_i")
