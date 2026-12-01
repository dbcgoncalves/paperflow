"""LaTeX support: journal templates, BibTeX, Overleaf package, checks.

Two ways of writing, chosen per paper (meta.latex_mode):
- plain text: everything is escaped on export, so it always compiles;
- LaTeX: text is passed through as written ($\\mu_0 H$, \\SI{}{}, \\cite{},
  \\ref{}), and the Word/Markdown exports show a readable version.
"""
from __future__ import annotations

import io
import os
import re
import zipfile
from pathlib import Path

from .model import assembled_abstract, chosen_title, section

TEMPLATES = [  # key, label
    ("revtex-aps", "APS (PRB, PR Applied, PRL), REVTeX"),
    ("revtex-aip", "AIP (APL, JAP, AIP Advances), REVTeX"),
    ("ieee", "IEEE (Trans. Magn., Magn. Lett.), IEEEtran"),
    ("elsevier", "Elsevier (JMMM, ...), elsarticle"),
    ("article", "Generic article"),
]
TEMPLATE_LABEL = dict(TEMPLATES)

# --------------------------------------------------------------------------
# text conversion
# --------------------------------------------------------------------------
_TEX_ESC = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
            "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
            "~": r"\textasciitilde{}", "^": r"\textasciicircum{}"}
_UNICODE = {  # symbols that pdfLaTeX (Overleaf default) cannot take raw
    "\u00b5": r"\textmu{}", "\u03bc": r"$\mu$", "\u00b0": r"\textdegree{}",
    "\u2265": r"$\geq$", "\u2264": r"$\leq$", "\u00d7": r"$\times$",
    "\u00b1": r"$\pm$", "\u2248": r"$\approx$", "\u2192": r"$\rightarrow$",
    "\u03a9": r"$\Omega$", "\u03b1": r"$\alpha$", "\u03b2": r"$\beta$",
    "\u03b3": r"$\gamma$", "\u03b8": r"$\theta$", "\u03c1": r"$\rho$",
    "\u0394": r"$\Delta$", "\u00c5": r"\AA{}", "\u2013": "--", "\u2014": "---",
    "\u2212": "$-$", "\u00b2": r"$^2$", "\u00b3": r"$^3$", "\u2032": r"$'$",
}


def escape(s: str) -> str:
    out = []
    for ch in s or "":
        out.append(_TEX_ESC.get(ch) or _UNICODE.get(ch) or ch)
    return "".join(out)


def is_latex(p: dict) -> bool:
    return bool(p["meta"].get("latex_mode"))


def to_tex(p: dict, text: str) -> str:
    """Text as it should appear in the .tex file."""
    text = (text or "").strip()
    if not is_latex(p):
        text = escape(text)
    # plain "Fig. 3" / "Figure 3" -> Fig.~\ref{fig:3} (not when already \ref'd)
    return re.sub(r"\b(Fig\.|Figs\.|Figure)\s*(\d+)\b(?!\})",
                  lambda m: f"{m.group(1)}~\\ref{{fig:{m.group(2)}}}", text)


_SYMBOLS = {
    "mu": "\u00b5", "neq": "\u2260", "approx": "\u2248", "times": "\u00d7",
    "pm": "\u00b1", "leq": "\u2264", "geq": "\u2265", "le": "\u2264",
    "ge": "\u2265", "Delta": "\u0394", "delta": "\u03b4", "theta": "\u03b8",
    "alpha": "\u03b1", "beta": "\u03b2", "gamma": "\u03b3", "rho": "\u03c1",
    "sigma": "\u03c3", "tau": "\u03c4", "phi": "\u03c6", "chi": "\u03c7",
    "omega": "\u03c9", "Omega": "\u03a9", "lambda": "\u03bb", "eta": "\u03b7",
    "xi": "\u03be", "pi": "\u03c0", "infty": "\u221e", "propto": "\u221d",
    "rightarrow": "\u2192", "to": "\u2192", "cdot": "\u22c5",
    "percent": "%", "degree": "\u00b0", "ohm": "\u03a9", "AA": "\u00c5",
    "parallel": "\u2225", "perp": "\u22a5",
}


def fig_refs(text: str) -> str:
    """'Fig. 3' / 'Figure 3' -> 'Fig.~\\ref{fig:3}' (for LaTeX-mode text)."""
    return re.sub(r"\b(Figs?\.|Figure)\s*(\d+)\b",
                  lambda m: f"{m.group(1)}~\\ref{{fig:{m.group(2)}}}", text or "")


def figure_env(p: dict, i: int) -> str:
    """LaTeX figure block for figure number i (1-based), ready to paste into
    the text; its image path matches the Overleaf zip (figures/...)."""
    f = p["figures"][i - 1]
    path = _fig_path(f, for_zip=True)
    inc = (f"\\includegraphics[width=\\columnwidth]{{{path}}}" if path else
           "% \\includegraphics[width=\\columnwidth]{figures/...}  "
           "(choose the file in stage 8)")
    cap = f.get("title", "") if is_latex(p) else escape(f.get("title", ""))
    return ("\n\\begin{figure}[t]\n\\centering\n" + inc + "\n"
            f"\\caption{{{cap}}}\n\\label{{fig:{i}}}\n\\end{{figure}}\n")


def placed_figures(p: dict) -> set[int]:
    """Figure numbers whose \\label{fig:N} is already in the text."""
    text = "\n".join(s["text"] for s in p["sections"])
    return {int(n) for n in re.findall(r"\\label\{fig:(\d+)\}", text)}


def to_plain(text: str) -> str:
    """Readable version of LaTeX text for Word / Markdown / word counts."""
    t = text or ""
    t = re.sub(r"(?<!\\)%.*", "", t)                       # comments
    t = re.sub(r"\\begin\{(figure|table)\*?\}.*?\\end\{(figure|table)\*?\}",
               "", t, flags=re.S)                           # floats
    t = t.replace("\\%", "%").replace("\\,", " ").replace("\\ ", " ")
    t = re.sub(r"\\(SI|qty)\{([^}]*)\}\{([^}]*)\}", r"\2 \3", t)
    t = re.sub(r"\\(si|unit)\{([^}]*)\}", r"\2", t)
    t = re.sub(r"\\(num)\{([^}]*)\}", r"\2", t)
    t = re.sub(r"\\([A-Za-z]+)(?![A-Za-z])",
               lambda m: _SYMBOLS.get(m.group(1), m.group(0)), t)
    # inside $...$: drop _ ^ and braces ("H_{x}" -> "Hx")
    t = re.sub(r"(?<!\\)\$([^$]*)(?<!\\)\$",
               lambda m: re.sub(r"[_^{}]", "", m.group(1)), t)
    t = re.sub(r"\\cite[pt]?\*?(\[[^\]]*\])?\{([^}]*)\}",
               lambda m: "[" + ", ".join(k.strip() for k in m.group(2).split(","))
               + "]", t)
    t = re.sub(r"\\(eq)?ref\{(?:fig|sec|eq|tab):?([^}]*)\}", r"\2", t)
    t = t.replace("~", " ").replace("\\%", "%").replace("\\&", "&")
    t = re.sub(r"\\[a-zA-Z]+\*?(\[[^\]]*\])?\{([^}]*)\}", r"\2", t)  # \cmd{x}
    t = re.sub(r"\\([a-zA-Z]+)", r"\1", t)                 # \mu -> mu
    t = t.replace("$", "").replace("{", "").replace("}", "")
    return re.sub(r"[ \t]+", " ", t)


# --------------------------------------------------------------------------
# BibTeX
# --------------------------------------------------------------------------
_ENTRY = re.compile(r"@(\w+)\s*\{\s*([^,\s]+)\s*,", re.I)


def _field(body: str, name: str) -> str:
    m = re.search(rf"\b{name}\s*=\s*", body, re.I)
    if not m:
        return ""
    i = m.end()
    if i < len(body) and body[i] in "{\"":
        close = "}" if body[i] == "{" else "\""
        depth, j = 0, i
        while j < len(body):
            c = body[j]
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
            if (close == "}" and depth == 0 and j > i) or \
                    (close == "\"" and c == "\"" and j > i):
                return re.sub(r"\s+", " ", body[i + 1:j].replace("{", "")
                              .replace("}", "")).strip()
            j += 1
        return ""
    m2 = re.match(r"[^,}\n]+", body[i:])
    return m2.group(0).strip() if m2 else ""


def parse_bib(text: str) -> list[dict]:
    """Minimal BibTeX reader: key, type, author, title, journal, year."""
    out = []
    starts = [m for m in _ENTRY.finditer(text or "")]
    for k, m in enumerate(starts):
        typ = m.group(1).lower()
        if typ in ("comment", "string", "preamble"):
            continue
        end = starts[k + 1].start() if k + 1 < len(starts) else len(text)
        body = text[m.end():end]
        out.append({
            "key": m.group(2), "type": typ,
            "author": _field(body, "author"), "title": _field(body, "title"),
            "journal": _field(body, "journal") or _field(body, "booktitle"),
            "year": _field(body, "year"), "month": _field(body, "month"),
            "volume": _field(body, "volume"), "pages": _field(body, "pages"),
        })
    return out


def first_author(entry: dict) -> str:
    a = entry.get("author", "").split(" and ")[0].strip()
    if "," in a:  # "Amano, H." -> "H. Amano"
        last, first = [x.strip() for x in a.split(",", 1)]
        return f"{first} {last}".strip()
    return a


def bib_text(p: dict) -> str:
    """Current .bib content: re-read the file if it is still there."""
    b = p.get("bib", {})
    path = b.get("path", "")
    if path and os.path.exists(path):
        try:
            b["content"] = Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            pass
    return b.get("content", "")


def bib_entries(p: dict) -> list[dict]:
    return parse_bib(bib_text(p))


def cite_keys(text: str) -> list[str]:
    keys = []
    for m in re.finditer(r"\\cite[pt]?\*?(?:\[[^\]]*\])?\{([^}]*)\}", text or ""):
        keys += [k.strip() for k in m.group(1).split(",") if k.strip()]
    return keys


# --------------------------------------------------------------------------
# document
# --------------------------------------------------------------------------
def _authors(p):
    return [a.strip() for a in (p["meta"].get("authors") or "").split(",")
            if a.strip()]


def _fig_path(f, for_zip: bool) -> str:
    if not f.get("file"):
        return ""
    base = os.path.basename(f["file"])
    return f"figures/{base}" if for_zip else f["file"]


def document(p: dict, for_zip: bool = False) -> str:
    """The complete main.tex for the chosen journal template."""
    m = p["meta"]
    tpl = m.get("latex_template") or "revtex-aps"
    T = lambda s: to_tex(p, s)          # noqa: E731
    title = T(chosen_title(p) or "Untitled")
    authors = [T(a) for a in _authors(p)] or ["Author"]
    aff = T(m.get("affiliations", ""))
    abs_sec = section(p, "abstract")
    abstract = T(abs_sec["text"] if abs_sec and abs_sec["text"].strip()
                 else assembled_abstract(p))
    cited = any(cite_keys(t) for t in
                [abstract] + [x["text"] for x in p["sections"]])
    has_bib = bool(bib_text(p).strip()) and cited  # empty bibliography breaks

    body = []
    for s in p["sections"]:
        if s["key"] == "abstract":
            continue
        body.append(f"\\section{{{T(s['heading'])}}}\n\\label{{sec:{s['key']}}}"
                    f"\n\n{T(s['text'])}\n")
    figs = []
    placed = placed_figures(p) if is_latex(p) else set()
    for i, f in enumerate(p["figures"], 1):
        if i in placed:          # already placed in the text by the author
            continue
        path = _fig_path(f, for_zip)
        inc = (f"\\includegraphics[width=\\columnwidth]{{{path}}}" if path
               else "\\fbox{\\parbox{0.9\\columnwidth}{\\centering figure "
                    f"{i} placeholder}}}}")
        cap = T(f.get("title", ""))
        figs.append(f"\\begin{{figure}}[t]\n\\centering\n{inc}\n"
                    f"\\caption{{{cap}}}\n\\label{{fig:{i}}}\n\\end{{figure}}\n")
    main = "\n".join(body) + "\n" + "\n".join(figs)

    pkgs = ("\\usepackage[utf8]{inputenc}\n\\usepackage[T1]{fontenc}\n"
            "\\usepackage{graphicx}\n\\usepackage{amsmath,amssymb}\n"
            "\\usepackage{textcomp}\n\\usepackage{siunitx}\n")
    if tpl in ("revtex-aps", "revtex-aip"):
        opts = "aps,prb,reprint,superscriptaddress" if tpl == "revtex-aps" \
            else "aip,apl,reprint,amsmath,amssymb"
        head = "".join(f"\\author{{{a}}}\n" for a in authors)
        if aff:
            head += f"\\affiliation{{{aff}}}\n"
        return (f"\\documentclass[{opts}]{{revtex4-2}}\n{pkgs}\n"
                f"\\begin{{document}}\n\n\\title{{{title}}}\n{head}\n"
                f"\\begin{{abstract}}\n{abstract}\n\\end{{abstract}}\n\n"
                f"\\maketitle\n\n{main}\n"
                + ("\\bibliography{refs}\n" if has_bib else "") +
                "\n\\end{document}\n")
    if tpl == "ieee":
        thanks = f"\\thanks{{{aff}}}" if aff else ""
        return (f"\\documentclass[journal]{{IEEEtran}}\n{pkgs}\n"
                f"\\begin{{document}}\n\n\\title{{{title}}}\n"
                f"\\author{{{', '.join(authors)}{thanks}}}\n\\maketitle\n\n"
                f"\\begin{{abstract}}\n{abstract}\n\\end{{abstract}}\n\n{main}\n"
                + ("\\bibliographystyle{IEEEtran}\n\\bibliography{refs}\n"
                   if has_bib else "") + "\n\\end{document}\n")
    if tpl == "elsevier":
        head = "".join(f"\\author{{{a}}}\n" for a in authors)
        if aff:
            head += f"\\affiliation{{organization={{{aff}}}}}\n"
        return (f"\\documentclass[preprint,12pt]{{elsarticle}}\n{pkgs}\n"
                f"\\begin{{document}}\n\n\\begin{{frontmatter}}\n"
                f"\\title{{{title}}}\n{head}\n"
                f"\\begin{{abstract}}\n{abstract}\n\\end{{abstract}}\n"
                f"\\end{{frontmatter}}\n\n{main}\n"
                + ("\\bibliographystyle{elsarticle-num}\n\\bibliography{refs}\n"
                   if has_bib else "") + "\n\\end{document}\n")
    return (f"\\documentclass[10pt,twocolumn]{{article}}\n{pkgs}\n"
            f"\\title{{{title}}}\n\\author{{{', '.join(authors)}"
            + (f"\\\\ \\small {aff}" if aff else "") + "}\n\\date{}\n\n"
            f"\\begin{{document}}\n\\maketitle\n\n\\begin{{abstract}}\n"
            f"{abstract}\n\\end{{abstract}}\n\n{main}\n"
            + ("\\bibliographystyle{unsrt}\n\\bibliography{refs}\n"
               if has_bib else "") + "\n\\end{document}\n")


def overleaf_zip(p: dict, path: str) -> list[str]:
    """main.tex + refs.bib + figures/ in one zip for Overleaf's
    "New Project > Upload Project". Returns warnings (missing files)."""
    warnings = []
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("main.tex", document(p, for_zip=True))
        bib = bib_text(p)
        if bib.strip():
            z.writestr("refs.bib", bib)
        seen = set()
        for i, f in enumerate(p["figures"], 1):
            src = f.get("file", "")
            if not src:
                continue
            name = os.path.basename(src)
            if name in seen:
                continue
            seen.add(name)
            if os.path.exists(src):
                z.write(src, f"figures/{name}")
            else:
                warnings.append(f"Fig. {i}: file not found ({src})")
    Path(path).write_bytes(buf.getvalue())
    return warnings


# --------------------------------------------------------------------------
# checks (used by the Review stage)
# --------------------------------------------------------------------------
def problems(p: dict) -> list[tuple[str, str]]:
    """(level, message) pairs about the LaTeX of this paper."""
    if not is_latex(p):
        return []
    out = []
    keys = {e["key"] for e in bib_entries(p)}
    texts = [(s["heading"], s["text"]) for s in p["sections"]]
    texts.append(("Abstract (stage 5)", assembled_abstract(p)))
    used = set()
    for name, t in texts:
        clean = re.sub(r"(?<!\\)%.*", "", t)
        clean = clean.replace("\\$", "")
        if clean.count("$") % 2:
            out.append(("warn", f"{name}: odd number of $ (unclosed maths)."))
        if clean.count("{") != clean.count("}"):
            out.append(("warn", f"{name}: unbalanced {{ }} braces."))
        for k in cite_keys(clean):
            used.add(k)
            if keys and k not in keys:
                out.append(("warn", f"{name}: \\cite{{{k}}} is not in the .bib file."))
    if used and not keys:
        out.append(("warn", "The text cites references but no .bib file is "
                    "attached (Project page, LaTeX card)."))
    if keys and used:
        out.append(("ok", f"{len(used)} cited reference(s), all found in the .bib."
                    if not any("not in the .bib" in m for _, m in out) else
                    f"{len(used)} cited reference(s)."))
    return out
