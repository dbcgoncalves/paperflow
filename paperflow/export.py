"""Exports: manuscript (Markdown / LaTeX / Word), slides (Markdown /
PowerPoint), the logic-design report, and a Matplotlib style file."""
from __future__ import annotations

import re

from .model import (FIGURE_CHECKS, SLIDE_ROLES, THREE_POINT_CHECKS,
                    assembled_abstract, chosen_title, section)


def _sections_body(p):
    return [s for s in p["sections"] if s["key"] != "abstract"]


def _abstract_text(p):
    s = section(p, "abstract")
    return (s["text"].strip() if s and s["text"].strip()
            else assembled_abstract(p))


# --------------------------------------------------------------------------
# Markdown
# --------------------------------------------------------------------------
def manuscript_markdown(p: dict) -> str:
    m = p["meta"]
    out = [f"# {chosen_title(p) or 'Untitled'}", ""]
    if m["authors"]:
        out += [m["authors"], ""]
    if m["affiliations"]:
        out += [f"*{m['affiliations']}*", ""]
    out += ["**Abstract** — " + _abstract_text(p), ""]
    for n, s in enumerate(_sections_body(p), 1):
        out += [f"## {n}. {s['heading']}", "", s["text"].strip(), ""]
    if p["figures"]:
        out += ["## Figures", ""]
        for i, f in enumerate(p["figures"], 1):
            out.append(f"**Fig. {i}.** {f['title']}" +
                       (f"  (file: {f['file']})" if f["file"] else ""))
            out.append("")
    return "\n".join(out)


def slides_markdown(p: dict) -> str:
    out = [f"# Slides — {chosen_title(p) or 'Untitled'}", ""]
    for i, s in enumerate(p["slides"], 1):
        role = SLIDE_ROLES.get(s["role"], SLIDE_ROLES["other"])[0]
        out += [f"## {i}. {s['title']}", f"*Role:* {role}, "
                f"*Status:* {s['status']}", ""]
        if s["message"]:
            out += [f"**Message:** {s['message']}", ""]
        if s["content"]:
            out += [s["content"], ""]
        if s["figures"]:
            out += [f"*Figures:* {s['figures']}", ""]
    return "\n".join(out)


def logic_report_markdown(p: dict) -> str:
    tp, lg, c, ab = p["three_point"], p["logic"], p["conventional"], p["abstract"]
    tick = lambda d, k: "x" if d.get(k) else " "
    out = [f"# Logic design — {chosen_title(p) or 'Untitled'}", "",
           "## 3-Point Analysis", "",
           f"- **A. Value:** {tp['value']}",
           f"- **B. Trick:** {tp['trick']}",
           f"- **C. Solved Problem:** {tp['problem']}",
           f"- **D. Value + no/not:** {tp['problem_negated']}",
           f"- **E. D without no/not:** {tp['problem_positive']}", "",
           "### Check sheet", ""]
    out += [f"- [{tick(tp['checks'], k)}] {lbl}" for k, lbl in THREE_POINT_CHECKS]
    out += ["", "## Logical structure", "",
            "| Forward triangle | | Backward triangle | |",
            "|---|---|---|---|",
            f"| Expectation | {lg['expectation']} | Value | {lg['value']} |",
            f"| Cause | {lg['cause']} | Trick | {lg['trick']} |",
            f"| Effect | {lg['effect']} | antiEffect | {lg['antieffect']} |",
            f"| Reality (Problem) | {lg['reality']} | Problem | {lg['problem']} |",
            "", "## Title and topic sentence", "",
            f"- **F:** {p['title']['F']}",
            f"- **G:** {p['title']['G']}",
            f"- **Chosen:** {chosen_title(p)}",
            f"- **Topic sentence:** {p['title']['topic_sentence']}", "",
            "## Most relevant conventional technology", "",
            f"{c['first_author']}, \"{c['title_start']}...\", {c['venue']}, "
            f"{c['date']}", "",
            f"- Value: {c['value']}", f"- Trick: {c['trick']}",
            f"- Problem: {c['problem']}", "",
            "## Abstract (assembled)", "", assembled_abstract(p), "",
            "## Slide plan", ""]
    for i, s in enumerate(p["slides"], 1):
        out.append(f"{i}. **{s['title']}** — {s['message']}")
    if tp["history"]:
        out += ["", "## Iterations of the 3 points", ""]
        for h in tp["history"]:
            out.append(f"- {h['time']}: V=*{h['value']}* | T=*{h['trick']}* | "
                       f"P=*{h['problem']}* {('— ' + h['note']) if h.get('note') else ''}")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------
# LaTeX
# --------------------------------------------------------------------------
_TEX_ESC = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
            "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
            "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}


def tex_escape(s: str) -> str:
    return "".join(_TEX_ESC.get(ch, ch) for ch in s or "")


def manuscript_latex(p: dict) -> str:
    m = p["meta"]
    body = []
    fig_labels = {}
    for i, f in enumerate(p["figures"], 1):
        fig_labels[i] = f"fig:{i}"

    def conv(text):
        t = tex_escape(text.strip())
        t = re.sub(r"\b(Fig\.|Figure)\s*(\d+)",
                   lambda mm: f"{mm.group(1)}~\\ref{{fig:{mm.group(2)}}}", t)
        return t

    for s in _sections_body(p):
        body.append(f"\\section{{{tex_escape(s['heading'])}}}\n"
                    f"\\label{{sec:{s['key']}}}\n\n{conv(s['text'])}\n")
    figs = []
    for i, f in enumerate(p["figures"], 1):
        inc = (f"\\includegraphics[width=\\columnwidth]{{{f['file']}}}"
               if f["file"] else "\\fbox{figure placeholder}")
        figs.append("\\begin{figure}[t]\n\\centering\n" + inc +
                    f"\n\\caption{{{tex_escape(f['title'])}}}\n"
                    f"\\label{{fig:{i}}}\n\\end{{figure}}\n")
    return ("\\documentclass[10pt]{article}\n"
            "\\usepackage[utf8]{inputenc}\n\\usepackage{graphicx}\n"
            "\\usepackage{amsmath}\n\n"
            f"\\title{{{tex_escape(chosen_title(p))}}}\n"
            f"\\author{{{tex_escape(m['authors'])}\\\\ "
            f"\\small {tex_escape(m['affiliations'])}}}\n"
            "\\date{}\n\n\\begin{document}\n\\maketitle\n\n"
            f"\\begin{{abstract}}\n{conv(_abstract_text(p))}\n\\end{{abstract}}\n\n"
            + "\n".join(body) + "\n" + "\n".join(figs) +
            "\n% \\bibliographystyle{unsrt}\n% \\bibliography{refs}\n"
            "\\end{document}\n")


# --------------------------------------------------------------------------
# Word / PowerPoint (optional dependencies)
# --------------------------------------------------------------------------
def manuscript_docx(p: dict, path: str) -> None:
    import docx  # python-docx
    from docx.shared import Pt
    d = docx.Document()
    st = d.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(11)
    d.add_heading(chosen_title(p) or "Untitled", level=0)
    m = p["meta"]
    if m["authors"]:
        d.add_paragraph(m["authors"])
    if m["affiliations"]:
        d.add_paragraph(m["affiliations"]).runs[0].italic = True
    para = d.add_paragraph()
    para.add_run("Abstract — ").bold = True
    para.add_run(_abstract_text(p))
    for n, s in enumerate(_sections_body(p), 1):
        d.add_heading(f"{n}. {s['heading']}", level=1)
        for chunk in re.split(r"\n\s*\n", s["text"].strip()):
            if chunk.strip():
                d.add_paragraph(chunk.strip())
    if p["figures"]:
        d.add_heading("Figure captions", level=1)
        for i, f in enumerate(p["figures"], 1):
            fp = d.add_paragraph()
            fp.add_run(f"Fig. {i}. ").bold = True
            fp.add_run(f["title"])
    d.save(path)


def slides_pptx(p: dict, path: str) -> None:
    """Slide-first deck: every font >= 24 pt, one message per slide."""
    from pptx import Presentation
    from pptx.util import Inches, Pt
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    blank = prs.slide_layouts[6]

    def box(slide, x, y, w, h, text, size, bold=False, color=None):
        tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        tf = tb.text_frame
        tf.word_wrap = True
        lines = text.split("\n") if text else [""]
        for i, line in enumerate(lines):
            para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            para.text = line
            para.font.size = Pt(size)
            para.font.bold = bold
            if color is not None:
                from pptx.dml.color import RGBColor
                para.font.color.rgb = RGBColor(*color)
        return tb

    s = prs.slides.add_slide(blank)
    box(s, 0.7, 2.3, 12, 1.8, chosen_title(p) or "Title", 40, True)
    box(s, 0.7, 4.3, 12, 1.2, p["meta"]["authors"], 24)
    for i, sl in enumerate(p["slides"], 1):
        s = prs.slides.add_slide(blank)
        box(s, 0.6, 0.35, 12.1, 1.0, sl["title"] or f"Slide {i}", 36, True)
        if sl["message"]:
            box(s, 0.6, 1.4, 12.1, 1.1, sl["message"], 28, True, (0x1F, 0x5F, 0xBF))
        content = "\n".join("\u2022 " + l.lstrip("-*• ").strip()
                            for l in sl["content"].splitlines() if l.strip())
        if content:
            box(s, 0.8, 2.7, 11.8, 3.8, content, 24)
        if sl["figures"]:
            box(s, 0.8, 6.5, 11.8, 0.7, "[Figure: " + sl["figures"] + "]", 24,
                color=(0x80, 0x80, 0x80))
        s.notes_slide.notes_text_frame.text = sl["content"]
    prs.save(path)


# --------------------------------------------------------------------------
# Matplotlib style that follows the figure rules
# --------------------------------------------------------------------------
def mplstyle(width_in: float = 3.5, body_pt: float = 10.0) -> str:
    """Style for figures drawn at their *final printed size*.

    Rule from the method: font size in the graph >= body font size, thick
    curves, thinner frame, thinnest ticks, legend inside, sparse ticks.
    Ratios follow the lecture's 3 / 2.25 / 0.75 pt scheme for slide-size
    drawings, scaled to print size.
    """
    f = body_pt
    scale = max(0.5, width_in / 6.0)  # slide-size drawing is ~2x print size
    lw_curve, lw_frame, lw_tick = (round(3 * scale, 2), round(2.25 * scale, 2),
                                   round(0.75 * scale, 2))
    h = round(width_in * 0.72, 2)
    return f"""# PaperFlow figure style — final width {width_in} in, body text {body_pt} pt
# Usage:  import matplotlib.pyplot as plt; plt.style.use("paperflow.mplstyle")
figure.figsize      : {width_in}, {h}
figure.dpi          : 150
savefig.dpi         : 600
savefig.bbox        : tight
savefig.format      : pdf
font.size           : {f}
axes.labelsize      : {f}
axes.titlesize      : {f}
xtick.labelsize     : {f}
ytick.labelsize     : {f}
legend.fontsize     : {f}
axes.linewidth      : {lw_frame}
lines.linewidth     : {lw_curve}
lines.markersize    : {round(4 * scale + 2, 1)}
xtick.major.width   : {lw_tick}
ytick.major.width   : {lw_tick}
xtick.minor.visible : False
ytick.minor.visible : False
xtick.direction     : in
ytick.direction     : in
axes.grid           : False
axes.spines.top     : True
axes.spines.right   : True
legend.frameon      : False
legend.loc          : best
axes.prop_cycle     : cycler('color', ['d62728', '1f4e9e', '2ca02c', '7f7f7f', 'ff7f0e'])
pdf.fonttype        : 42
ps.fonttype         : 42
# Tips: label every axis with units; prefer direct labels next to curves
# (ax.text in the curve colour) over a legend box; use MaxNLocator(5)
# for sparse ticks; draw the proposed method thickest.
"""
