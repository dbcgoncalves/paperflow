# PaperFlow

A desktop app that takes a manuscript from the first idea to submission,
following A. K. Sugiyama's *Easy and Lazy Technical Writing* method
(IEEE SPS Distinguished Lecture): **logic design → slides → paper**.

The interface follows macOS conventions: a sidebar like System Settings with a
progress ring for each stage, grouped rounded cards, capsule buttons, pop-up
menus, segmented controls and scrollbars that only appear when needed. On a
Mac it uses the system font (SF Pro) and the native list and scrollbar style.

## Run it

Requires Python 3.10+ with Tkinter (included in the python.org installers; the Python built into macOS is too old).

```bash
python run_paperflow.py      # opens the Library
# In the Library: "Add the Worked Example" shows a fully worked paper
```

Optional, for Word and PowerPoint export:

```bash
pip install python-docx python-pptx
```

On macOS with Homebrew Python, Tkinter comes from `brew install python-tk`.
On Debian/Ubuntu: `sudo apt install python3-tk`.

## The stages (left sidebar)

| # | Stage | What you do |
|---|-------|-------------|
| – | Project | Journal, limits, target date, status. Progress of every stage. |
| 1 | 3-Point Analysis | Value / Trick / Problem as short noun phrases; D = Value + "no", E without "no"; check sheet with automatic hints; paired antonyms; **snapshots** for the spiral iteration. |
| 2 | Logical Structure | Forward (Expectation, Cause, Effect, Reality) and backward (Value, Trick, antiEffect, Problem) triangles, drawn as a live diagram (exportable as .eps). |
| 3 | Title & Conventional Work | Title F = Value + conjunction + Trick (or variant G); topic sentence "This paper proposes …"; the single most relevant prior work. |
| 4 | Slide First | 10-slide plan with roles; **Next to prepare** walks the order (conclusion → trick details → trick → problem → most relevant work → evaluation → background); each slide maps to a paper section; export to .pptx (all fonts ≥ 24 pt). |
| 5 | Abstract | Four pieces: topic sentence, Trick + verb + Effect, ≤ 2 sentences of details, one evaluation sentence with numbers and a comparison. Live word count against the limit. |
| 6 | Introduction | Built backwards: most relevant work → research history (V/T/P per paragraph) → paragraph 1 (applications) → last paragraph (topic sentence + section roadmap). Assembles into the manuscript. |
| 7 | Grow Slides into Paper | Section editor; the slides mapped to each section sit beside it, and **Insert scaffold** turns a slide's message into the paragraph's topic sentence and its bullets into `[notes]` to expand. |
| 8 | Figures | Table-or-graph decision, chart-type recommendation, the figure's message, drafted in-text description, figure check sheet, and a Matplotlib style file sized for the final print width. |
| 9 | Terminology | One word per concept; lists forbidden synonyms and finds them in the manuscript. |
| 10 | Review | Automatic checks (missing pieces, abstract opening with the problem, no numbers in the evaluation, figures never cited, Value missing from the title/conclusion, word limits, forbidden synonyms…), reviewer's-eye checklist, and a feedback log for co-authors. |
| 11 | Submission | Journal checklist, highlights and cover letter drafted from the logic design, exports (.docx, .tex, .md, .pptx, logic-design report). |

The "Draft" / "Compose" buttons fill in templates built from the logic
design. They are there to keep the wording of the Value, Trick and Problem
the same everywhere in the paper. Edit what they produce before you use it.

## Updates

Install once with `git clone` (see below). Every time PaperFlow opens, it
checks GitHub in the background; when there is a newer version, the
Library shows a banner with **Update and Restart**. Help > Check for
Updates does the same on demand. Updates only replace the program files:
your papers are in the library folder and are never touched.

```bash
cd ~/Documents
git clone https://github.com/dbcgoncalves/paperflow.git PaperFlow
cd PaperFlow
python3.15 run_paperflow.py
```

## Desktop shortcut

In the Library choose **Help > Create Desktop Shortcut**, or run once:

```bash
python3.15 run_paperflow.py --make-shortcut
```

On a Mac this puts **PaperFlow.app** (with the PaperFlow icon) on the
Desktop and in your Applications folder, so it also appears in Spotlight
and Launchpad and can be dragged to the Dock. On Windows it creates a
desktop shortcut. The shortcut starts the program folder you installed
with git, so it keeps working after every update.

On a Mac the shortcut carries its own copy of Python's app engine, so
PaperFlow runs as its own application: its name and icon in the Dock and in
Cmd+Tab, and window tools such as DockDoor can preview, close and minimise
its windows. Start PaperFlow from the shortcut (starting it from Terminal
shows it as "Python"). Shortcuts made by older versions are rebuilt
automatically on the next start.

## Show on iPhone

**Show on iPhone** (Library header, or File menu) serves a page of your
papers that the iPhone opens in Safari while PaperFlow is running: the
paper list with progress, and per paper its status and stages, the logical
structure, the slide plan, the manuscript (with maths, citations and
figures), the figures and the review findings. It refreshes by itself when
you edit on the computer, and follows the iPhone's dark mode.

You can also edit from the phone: tap any row with a **›** to change it.
That covers the project details (status, journal, target date, title,
authors, notes, archive), the whole 3-Point Analysis (its own tab: Value,
Trick, Problem, their kinds, D and E, the check sheet with its hints, and
snapshots), the logic boxes and the
title, the slides (edit, add, reorder, delete, status), the text of every
manuscript section and the four abstract pieces, figure titles, messages
and descriptions, and the review and submission checklists. **New Paper**
on the phone's home page starts a paper. Changes are saved in the same
files on the computer:

- If the paper is open on the computer, the change goes into that window
  at once and is saved, so the window can never save an older version
  over it.
- If the same text was changed on the computer while you were typing on
  the phone, nothing is overwritten: the phone shows both versions and you
  choose (or merge them by hand).
- Every save keeps the previous version in the library's `.backups` folder.

Things that need files or long lists (figure files, the bibliography,
terminology, the check sheets for figures) stay on the computer.

1. Turn it **On** and scan the QR code with the iPhone camera.
2. In Safari: Share > **Add to Home Screen**. It then opens like an app.
3. If macOS asks whether to accept incoming connections, click Allow.

It works on the same Wi-Fi as the computer. To use it from anywhere,
install **Tailscale** (free) on the computer and the iPhone; the window then
also shows a Tailscale address. Every address has a private key, anything
else gets "not found", and **New private link** cuts off every phone that
had the old one. Untick **Allow changes from the iPhone** to make the page
view only again. Option: turn it on automatically when PaperFlow opens.

### When the Mac is off: the iPhone copy in iCloud Drive

The live page needs the computer on. So PaperFlow also keeps a read-only
copy of all your papers in **iCloud Drive > PaperFlow on iPhone >
PaperFlow.html**, rewritten a few seconds after any change and when you
quit. On the iPhone open it from the **Files** app (tap a paper, then a
part: Status, 3-Point, Logic, Slides, Paper, Figures, Review). It works with
the Mac off, and offline once iCloud has downloaded it (long-press >
*Keep Downloaded*). Figures and formulas are inside the file; nothing can be
changed from it. Turn it off with **File > Keep iPhone Copy in iCloud
Drive**; **File > Show iPhone Copy in Finder** opens the folder.

## The Method (guide)

**The Method** in the Library sidebar (also Help > The Method, and "Read
more in The Method" in every stage's Mentor box) is a complete guide to the
writing method PaperFlow follows, by Akihiko K. Sugiyama (Damas.cus
Corporation and Tokyo Metropolitan University), from his IEEE Signal
Processing Society Distinguished Lecture "Easy and Lazy Technical Writing:
Solid logic to invoke an Aha-Experience". Ten chapters: overview, 3-Point
Analysis, logical structure, the worked blue-LED example, title and topic
sentence, Slide First, abstract, introduction, figures and a summary, with
diagrams, tables and check sheets. Each chapter has a "Do it in PaperFlow"
link to the matching stage. The guide is a summary in our own words; the
original lecture is the reference.

## LaTeX and Overleaf

On the Project page of each paper (card "LaTeX & Overleaf"):

- **Text is: Plain text / LaTeX.** In LaTeX mode you write maths, units,
  citations and references directly (`$\mu_0 H$`, `\SI{200}{Oe}`,
  `\cite{key}`, `Fig.~\ref{fig:1}`); the editor colours commands, maths,
  citations and comments. Plain "Fig. 3" is turned into `\ref{fig:3}` in
  both modes. Word and Markdown exports show a readable version.
- **Journal template:** APS and AIP (REVTeX 4.2), IEEE (IEEEtran),
  Elsevier (elsarticle), or a generic article.
- **Bibliography:** choose a `.bib` file or paste it from Overleaf. Then the
  References tab in "Grow Slides into Paper" inserts `\cite{}` (several at
  once with Cmd-click), and stage 3 can fill the most relevant prior work
  from a `.bib` entry. The Review stage flags unclosed `$`, unbalanced
  braces and citations missing from the `.bib`.
- **Export for Overleaf (.zip):** `main.tex` + `refs.bib` + `figures/`. In
  Overleaf: New Project > Upload Project, choose the zip.

## Preview

See the paper as it will look while you write, in plain-text and LaTeX
mode:

- In **Grow Slides into Paper**, switch the editor between **Write**,
  **Split** (editor and preview side by side) and **Preview**. The preview
  jumps to the section you are editing and updates as you type.
- **Preview** (top right of the writing stages, View menu or
  Cmd/Ctrl+Shift+P) opens the whole manuscript in its own window, e.g. on a
  second screen. It updates when you edit any stage (abstract,
  introduction, figures, ...).

The preview uses the chosen journal style (APS/AIP "FIG. 1." with Roman
section numbers, IEEE, Elsevier, article): title, authors, abstract,
sections, equations, figures with their images, captions, numbered
citations and the reference list from your `.bib`. In LaTeX mode, maths is
rendered and `\cite`/`\ref` are numbered as LaTeX would; anything that would
not resolve shows a red `??`. Figure images show for PNG/JPG (PDF figures
show a placeholder). Maths rendering uses matplotlib, installed
automatically with the update; without it, maths is shown as text.
Line breaks and page layout are LaTeX's job in Overleaf: the preview is for
content, order and numbering.

## Small windows (half screen, Split View)

Windows can be made as small as 480 x 380, for example tiled to half the
screen. Below about 900 pixels wide, the sidebar folds into a thin strip
with a menu button (☰) that shows it over the page and hides it again
after you pick a stage. Pages that don't fit the height scroll. In the
Library, the search box moves under the title and the Quick Look panel
narrows, then hides when the paper cards would not fit beside it.

At any size, panels share the width by the proportions you last dragged
them to, so none is pushed off the right edge. Table columns shrink with
their panel, field titles wrap, and rows of buttons wrap onto another line
instead of being cut off.

### Hiding the sidebar

Click **‹** at the top right of the sidebar (or **View > Hide or Show
Sidebar**, Ctrl-Cmd-S) to fold it into a thin strip and give the page the
whole width. Click **☰** in the strip to bring it back. PaperFlow
remembers your choice for the Library and for paper windows.

## Library: many papers at once

PaperFlow opens on the **Library**, which lists every paper you have
started. Each paper is a card showing its status, journal, progress ring,
deadline and when it was last edited.

- **Filters** in the sidebar: All Papers, In Progress, Submitted (submitted,
  under review, revision), Accepted, Archived. Archived papers are hidden
  from "All Papers" but are never deleted.
- **Search** by title, journal, authors, Value or Trick.
- **Quick Look** (right panel): select a card to see its Value, Trick,
  Problem, abstract and dates without opening it.
- **Open several papers at the same time**: each opens in its own window.
  Switch with the Window menu, or go back with "‹ Library" (Ctrl/Cmd+L).
- **Duplicate** a paper to start a new one from an old logic design,
  **Archive** finished ones, **Trash** moves a file to the library's
  `.Trash` folder (restorable).
- **Import from another paper**: the Terminology stage can copy the
  glossary of any other paper in the library.

## Files

Papers are saved **automatically** (1.5 s after you stop typing) as
`*.paper.json` files in the library folder, by default
`~/Documents/PaperFlow Library`. Change it with "Change…" in the Library
sidebar (e.g. to iCloud Drive or OneDrive to sync and back up). The previous
version of each file is kept in the hidden `.backups` folder. "Import
Paper File…" copies a `.paper.json` from anywhere into the library.

## Credits

The writing method is © Akihiko K. Sugiyama. This tool puts his method into
software and summarises it in its own words. Read the original lecture.
