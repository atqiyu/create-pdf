# Profiles and themes

The document is assembled from four layers, in this order:

```
assets/base.css                 tokens + reset + components   (engine)
profiles/<name>/profile.css     page furniture, heading sizes (profile)
assets/themes/<name>.css        colour, font, leading         (theme)
<dir>/theme.css                 per-document overrides        (wins)
```

Only the first is edited when the engine changes; only the second when a new
document format is added; the last two are leaves.

## What a profile owns

`profile.json` is the machine-readable half — build.py and qa_check.py both read
it, so a profile can change paper size without touching Python:

| Key | Meaning |
|---|---|
| `page.width_mm`, `page.height_mm` | paper size; injected as `@page { size: … }` |
| `page.margin_top_mm`, `page.margin_side_mm`, `page.margin_bottom_mm` | page margins; also where build.py puts the running head/footer |
| `type.body_pt`, `type.h1_pt`, `type.h2_pt`, `type.h3_pt` | type scale; injected as `--body-pt` / `--h*-pt`, measured by QA |
| `toc` | default for "does this format have a contents page" |
| `stamp` | default for rendering running heads/footers |
| `empty_page_min_chars` | QA's near-empty threshold for this format |

`profile.css` is the visual half: cover, contents, chapter opener, heading
spacing, density. It must not restate colours — those belong to a theme — and it
must not hard-code millimetres that already exist in `profile.json`.

## The shipped profiles

**report** — cover, contents, chapters that open a new page, running heads.
Margins 24/21/22 mm, scale 21/15.5/11.5 pt. This is the default and the shape
most 报告 / 方案 / 论文 want.

**sheet** — one-pager. No cover, no contents, no running head/footer, no forced
page breaks; section numbers are hidden, the title and each `h2` carry a rule.
Margins 20/20/18 mm, scale 17/13/11.5 pt.

Choose by shape, not taste. A document with three chapters is a report even if
the user says "简单一点"; a résumé is a sheet even if the user says "正式一点".

## Adding a profile

1. `cp -r profiles/report profiles/<name>` and change `profile.json`.
2. In `profile.css`, redefine only what differs: cover/contents presence,
   heading margins and rules, density, page breaks.
3. Set `toc` / `stamp` defaults in the JSON if the format is not chaptered.
4. Build the test document with `--profile <name>`, run `qa_check.py`, then read
   the page PNGs. QA measures against the new scale automatically.

Keep the type scale distinct: h3 within 0.7 pt of the body size makes the
split-heading check unreliable, because a body line looks like a heading.

## Theme contract

A theme file is a `:root` block and nothing else. Tokens:

| Token | Default | Affects |
|---|---|---|
| `--accent` | `#0f4c81` | rules, numbers, links, callout bars, table captions |
| `--ink` | `#14181f` | headings, bold text |
| `--text` | `#2c313a` | body copy, lead |
| `--sub` | `#4a5568` | cover subtitle, blockquote |
| `--muted` | `#6b7484` | captions, meta, secondary numbers |
| `--faint` | `#d7dee8` | hairlines, dotted rules |
| `--rule` | `#dde3ec` | table cell rules |
| `--surface` | `#f4f7fb` | callout background |
| `--surface-2` | `#f6f8fa` | code background |
| `--font-sans` | Microsoft YaHei stack | everything except code/math |
| `--font-mono` | Cascadia / Consolas | code |
| `--leading` | `1.95` | body line-height |

Changing `--leading` or the font family changes pagination, so a theme is not
purely cosmetic — that is fine, but re-run QA after switching.

Warning/note callouts keep fixed amber and green: they are semantic, not brand.

Three themes ship: `institutional` (blue, default), `academic` (crimson, wider
leading), `minimal` (monochrome). Resist adding more: every extra theme is
another chance for the agent to pick the wrong one.
