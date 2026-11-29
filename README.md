# create-pdf

> Write a document as HTML/CSS, print it with headless Chrome: a paginated PDF
> with automatic numbering, a real table of contents, running heads, page
> numbers and PDF bookmarks — in one of several layout profiles, with a theme
> on top.

This is a ZCode/agent skill: the repo is the skill folder. It complements
`pptx-to-handout` — that one designs fixed A4 pages from a slide deck, this one
typesets text that paginates itself (reports, proposals, papers, manuals,
one-pagers).

## Features

- **Layout profiles** — `report` (cover, contents, chapters opening a new page,
  running heads) and `sheet` (one-pager: no cover, no contents, no furniture).
  Paper size, margins and type scale live in `profiles/<name>/profile.json`, so
  a new format does not touch the engine.
- **Themes** — `institutional`, `academic`, `minimal`. A theme is a `:root`
  block of tokens; the document's own `theme.css` loads last and wins.
- **Auto numbering** — chapters `1`, sections `1.1`, subsections `1.1.1`;
  figures `图 1`, tables `表 1`. You never type a number, and the TOC reuses the
  same values, so numbering cannot drift.
- **Real TOC page numbers** — the build prints a draft, locates every heading by
  (text, font size), then reprints with the numbers filled in.
- **Running heads + footers + bookmarks** — stamped after printing with PyMuPDF,
  because Chrome does not implement `@page` margin boxes or `target-counter()`.
- **Print-grade CSS** — widow/orphan control, `break-inside: avoid` on figures
  and callouts, repeating table headers, booktabs rules, KaTeX math, inline SVG.
- **QA gate** — profile-aware: page size, body size, the document-wide shrink
  trap, leftover TOC placeholders, headings stranded at page feet, near-empty
  pages, Type3 fonts, and one PNG per page for review.

## Quick start

Requirements: Python 3.9+, Node 16+, Chrome or Edge, `pip install pymupdf`.

```bash
git clone https://github.com/atqiyu/create-pdf.git
cp -r create-pdf ~/.agents/skills/        # or .zcode/skills/

SKILL=~/.agents/skills/create-pdf
python $SKILL/scripts/scaffold.py my-doc --title "项目名称"          # report
python $SKILL/scripts/scaffold.py my-sheet --profile sheet --title "姓名"

python $SKILL/scripts/build.py --dir my-doc --out my-doc/out/doc.pdf \
    --profile report --theme institutional --title "项目名称" --author "作者/单位"
python $SKILL/scripts/qa_check.py --pdf my-doc/out/doc.pdf --dpi 150
```

`--profile` defaults to `report`, `--theme` to the profile's own tokens
(`institutional` is the same palette).

## Layout

```
create-pdf/
├── SKILL.md                  workflow, profiles, quality bar, limitations
├── references/
│   ├── components.md         every component with copy-paste snippets
│   ├── profiles.md           profile.json fields, how to add a format, theme tokens
│   └── pitfalls.md           13 traps: the 0.8× shrink, missing stamps, Type3…
├── scripts/
│   ├── build.py              profile + theme assembly, two-pass build, stamp
│   ├── math.js               server-side KaTeX pre-render
│   ├── qa_check.py           profile-aware checks + page renders
│   └── scaffold.py           new document skeleton (report or sheet)
├── profiles/
│   ├── report/               profile.json + profile.css
│   └── sheet/
└── assets/
    ├── base.css              tokens + reset + components (engine level)
    ├── themes/               institutional, academic, minimal
    └── katex/                local KaTeX + woff2 (offline)
```

## Authoring in one paragraph

One file per chapter in `parts/`, plain semantic HTML: `<h1>` opens a chapter
(a new page in `report`), `<h2>`/`<h3>` are sections, `<figure class="figure">`
and `<figure class="table-wrap">` hold figures and tables, `.callout` marks an
aside. Math goes in `$…$`. Restyle via `theme.css`; never hand-number anything.

For flowing documents Chrome's paged-media support is good but not complete —
see `references/pitfalls.md` before fighting the layout.

MIT licensed.
