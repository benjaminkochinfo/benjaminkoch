# Inside Desk - publishing pipeline

Everything Inside Desk needs lives in `InsideDesk.html` (front page, generated) and `insidedesk/`.
Nothing here touches any other page of benjaminkoch.info. `q7c/` (the old text generator) is retired.

## The Sunday weekly (since 13 December 2026) - start here
Inside Desk is now **one issue a week, published on Sunday**. The daily morning/evening editions and their ePapers are
retired; every one of them stays in the archive at its own address and is still rebuilt (never rewritten) by the same build.
House guide for the issue itself (sections, word counts, quality bar): **insidedesk/WEEKLY.md**.

**Files.** One folder per issue: insidedesk/content/weekly/YYYY-wNN/issue.yaml plus one <slug>.md per piece
(front matter: title, dek, section [long-read | one-chart | podium-vs-print | room], room [money | map | engine | living],
kicker, desk, pull, charts, sources; Podium vs Print also podium/print/verdict). Body text uses [n] source numbers and
[[chart:<id>]] for a Desk Plate chart, exactly like the daily pieces. tools/weekly.py renders, per issue:
insidedesk/weekly/YYYY-wNN/ index.html (issue page, every piece in full), <slug>.html (one page per piece),
magazine.html (the magazine ePaper), inside-desk-YYYY-wNN.pdf (full text, A4, page-numbered contents) and cover.png;
plus insidedesk/og/weekly-YYYY-wNN.png. While at least one issue is published, InsideDesk.html is the weekly front page
(latest issue, reader note, Seven Numbers, Long Read, one chart, four rooms, weekly shelf, Ledger, daily archive).
archive.html and epaper/index.html list weekly issues on top; feed.xml and sitemap.xml carry the issue and every piece.

**Week NN, step by step** (Berlin time; run from the repo root in a clean copy of origin/main):
```bash
export PATH=/workspace/chs/bin:$PATH                 # build-only Chrome (PDF, PNG, OG)
python3 insidedesk/tools/weekly.py new 2026-w51      # scaffold content/weekly/2026-w51/issue.yaml (published: PUBLISHED_AT)
#  … write the pieces (<slug>.md) and fill issue.yaml; list every slug under pieces: in reading order …
#  new charts: one YAML per chart in content/charts/ (Desk Plate rules below), CSV in data/
python3 insidedesk/tools/weekly.py stamp 2026-w51    # writes the REAL release time (now, Berlin) into published:
python3 insidedesk/tools/build.py --fetch <new-chart-ids>   # or --offline when every chart CSV is already committed
python3 insidedesk/tools/validate.py && bash insidedesk/tools/check_paths.sh
git status --porcelain insidedesk/data insidedesk/charts insidedesk/epaper insidedesk/og   # restore anything published that changed:
git checkout -- <changed published CSV/SVG/PNG/ePaper files>                                 # (new files for this week stay)
git add InsideDesk.html insidedesk && git commit -m "Update" && git push origin HEAD:main   # one push, empty body
```
Then confirm by direct curl: /InsideDesk.html, /insidedesk/weekly/2026-w51/, /magazine.html, the PDF, and an old daily URL.

**Rules that bite.**
* Stamp only at release. published: PUBLISHED_AT (or a time in the future) keeps an issue completely unbuilt; the
  stamp is never edited afterwards and never backdated. The issue, its pages, the magazine, the PDF and the JSON-LD all
  show that one real time.
* The magazine and PDF are locked by insidedesk/weekly/YYYY-wNN/render.sha256: an unchanged issue keeps its published
  magazine, PDF and cover. A correction to a published issue changes the lock on purpose; log it on the method page.
* In a weekly build the "newest" charts (fetched online and given -paper variants) are the latest issue's charts;
  older daily charts are left as published. If a build still rewrites a published CSV "Retrieved" line, restore it with git checkout.
* --no-png rebuilds daily ePaper index.html files without the fit pass; never commit those (git checkout insidedesk/epaper/20*).
* validate.py checks weekly issues too: template placeholders, missing files, archive/ePaper index/feed/sitemap links,
  piece pages, chart CSV links, and the strings "Draft", "noindex", "PUBLISHED_AT" and "GitHub" in weekly pages.
* Theme (14 Dec 2026): every page follows the device (prefers-color-scheme) before first paint (inline head script) and
  live while no choice is stored. The reader's explicit choice lives in localStorage "id.theme" (paper | terminal) and is
  stored only when it differs from the device setting (a click back to the device setting returns to automatic). The old
  key "it.theme" is migrated once: "paper" becomes an explicit choice, "terminal" is dropped (it was the old default).
  The ePaper viewer pages (data-theme dark | paper) read and write the same key via a MutationObserver in their head
  script; epaper.js is untouched so published ePaper renders stay locked (render_assets normalises the head script when
  hashing). Charts: inline plates follow data-theme through the --pl-* variables; SVG/PNG download links carry
  data-theme-asset (term/paper) and are swapped by desk.js (and by the magazine's inline script).
* Two PDFs per weekly issue (a PDF cannot switch theme): inside-desk-<key>.pdf is the light (paper) PDF and keeps the
  original URL; inside-desk-<key>-dark.pdf is its dark twin, printed from a throw-away copy of magazine.html with
  tools/weekly-pdf-dark.css (html[data-pdf="dark"]). weekly.py render_magazine writes both, fails if the page counts
  differ, and both are covered by the render.sha256 lock. PDF links on the site use pdf_link(): href = light PDF,
  data-paper = light, data-term = dark, swapped with the theme. The feed enclosure and the first JSON-LD encoding stay the
  light PDF. Daily ePaper PDFs are not duplicated (published, locked).
* Typography (13 Dec 2026): plain hyphens only - no em dash and no en dash in weekly issue text, chrome pages or the
  front page. Use " - " where a dash separated clauses and "-" in ranges and scores (12-0, 7-13 December). validate.py
  fails on a dash in content/weekly/<key>/ and in every generated weekly page; build.write() also normalises the front
  page, archive, ledger, shelf, ePaper index and the site pages. Old daily article pages keep their published text.
* The daily-edition sections below still describe how the archived editions were made and are still built.

## One command
```bash
insidedesk/tools/publish.sh            # fetch data → charts (SVG+PNG+CSV) → pages → feed → sitemap → validate → path guard
insidedesk/tools/publish.sh --offline  # rebuild from committed CSVs, no network
insidedesk/tools/publish.sh --no-png   # skip PNG/OG images (no Chrome needed)
insidedesk/tools/serve.sh 8765         # preview at http://127.0.0.1:8765/InsideDesk.html
```
Requirements: Python 3.11+, `pip install pyyaml markdown`, Google Chrome/Chromium for PNG and OG images.

## Writing an edition
**House rule: every edition covers all eleven desks.** Markets & Macro · Geo-economics · Politics & Institutions ·
Psychology & Behaviour · Energy & Industry · Money, FX & Committees · Ordinary & Inherited Life · Tech & Compute ·
Health & Care · Security & Order · Climate & Weather. Shape: **one lead + ten desk notes** (a note may use the `podium-vs-print` or
`annex` format instead of `note`).
* **Desk mix (owner, 26 Oct 2026):** Climate & Weather and Health & Care must rotate topics. Do not keep returning to
  the same few stories (for example Ebola, or Rhine/Kaub water levels). Prefer a wider mix of *current* and
  *forward-looking* pieces: for Climate, harvests, heat/cold snaps, storms, insurance and reinsurance costs, drought
  and flood elsewhere, air quality, seasonal outlooks, energy-weather links, COP/adaptation policy; for Health,
  vaccines and seroprevalence, hospital capacity, drug shortages, occupational health, mental-health data, new
  approvals or guidelines, and non-outbreak infectious disease when it is genuinely news. A Rhine or outbreak piece
  is fine when it is the day's real story; it must not be the default.
* Lead: 600-900 words, the day's main argument, a chart if one carries it.
* **Charts (house rule): every edition carries at least one chart, usually 2-3**, on the pieces where data carries the
  story (never decoration). Pick from `/workspace/insidedesk/charts-ready.md` or the existing dated specs
  (`*-21oct` style), or create a new open-data spec. Prefer a **new dated id** (`rates-fed-ecb-21oct`) over refreshing
  a shared one, because refreshing a shared id redraws every published page that uses it.
  Chart headlines (`title` in the spec) are at most 60 characters and must fit on one line (see
  "Chart headlines" under Charts below). `validate.py` fails the build if a new title would be truncated.
* Notes: 3-6 short paragraphs each. A quiet desk still gets a brief note: brief is fine, empty is not.
* Rotating depth: the lead desk rotates (the scaffold picks one by date and slot; override with a third argument),
  so each desk leads about once a week (eleven desks, two weekday slots). Give one or two notes extra depth per edition, preferably
  desks that ran brief last time.
* Every note: real news or data from the last day or two, checked at the source, cited; `watch` and `comment` filled.
* `build.py` stops with an error if an edition is missing a desk.
* A note added after the edition went out gets its own real `published:` time in its front matter. Never backdate.
* **Closing section** (`closing:` in `edition.yaml`, rendered after the desk notes): plain, warm, optimistic but
  grounded. (a) *One thing you can do this week*: one small calm habit, marked "not advice". (b) *What went right*:
  one sourced piece of good news from data. (c) *The day in one sentence*: repeatable at dinner. (d) *In euros at
  home*: only when the news touches prices; sourced figures, with the calculation labelled desk arithmetic.
  (e) *Small words*: one term from the edition, explained plainly. Its own `sources` and real `published` time.
  No mailbag.

1. `python3 insidedesk/tools/new_edition.py 2026-10-19 am [lead-desk]` creates `insidedesk/content/editions/2026-10-19-am/`
   with `edition.yaml` (including the closing template), a lead and ten note templates, one per desk.
2. Edit `edition.yaml` (title, standfirst, article order: first = lead) and one Markdown file per piece.
   Front matter: `title, dek, desk, format (lead | note | podium-vs-print | sunday | annex), charts, sources, watch, comment`.
   `podium-vs-print` pieces also take `podium: {who, when, quote, url}` and `print: {who, when, figure, line, url}`.
3. Cite with `[1]`, `[2]` (numbers from `sources`). Put a chart on its own line: `[[chart:<id>]]`.
4. Run `publish.sh`, read every page in the preview, then commit **only** the paths the guard lists.

Publication time: `published` in `edition.yaml` (ISO with offset). CET/CEST labels are derived from the
Europe/Berlin tz database, so they are always correct for the date.

## Chart data refresh
An online `publish.sh` fetches only the charts used by the newest edition (plus any chart without a CSV). A chart
shared with older pieces will update there too, so after any fetch check that each refreshed chart's `alt` text still
describes the latest value. `--fetch id1,id2` narrows the fetch; `--fetch-all` refreshes everything.

## Archive and permanence (house rule)
* Every morning, evening and Sunday edition keeps its permanent page `insidedesk/YYYY/MM/DD/{morning|evening|sunday}.html`
  after a newer edition takes the front page. Never delete or rename an edition folder; corrections go into the same
  folder (added notes carry their own real `published:` time).
* An edition page is the complete edition on its own: lead, every desk note, the closing section, and a
  "Charts and data" list linking each chart's SVG, PNG and CSV. It links to the previous and next edition.
* `archive.html` is a timeline grouped by month (with a month jump bar). Under each edition it lists every piece, the
  closing section (`#cl-h`) and the charts and data (`#data-h`). If it grows too long, split it by year
  (`archive/2027.html`) and keep month grouping; do not drop entries.
* The front page links the current edition's permanent page and the previous edition.
* `validate.py` fails the build if an edition folder, edition page, article, closing section or chart CSV is
  missing from the archive, the feed, the sitemap or its edition page, if a feed or sitemap URL has no page, if an
  edition page has no source folder, or if any internal link or anchor is broken. Never commit past a failure.

## Charts (house style "Desk Plate")
* One YAML per chart in `insidedesk/content/charts/`. Kinds: `line` (time series, optional `step`, `panel`,
  `derive: brent - wti`, `annotations`) and `hbar` (a few figures; `derived: true` bars are hatched = desk arithmetic).
* Sources (`tools/sources.py`): `fred` (only public-domain originators such as EIA, Treasury, Fed H.15),
  `ecb`, `eurostat`, `worldbank`, `static` (reported figures, with attribution). Each spec names a `licence` key; the
  licence text is printed under the chart and written into the CSV header.
* Output: `insidedesk/charts/<id>.svg` and `<id>.png` (2×) are the dark (terminal) plate; `<id>-paper.svg` and
  `<id>-paper.png` are the light (paper) plate, written for charts in the latest edition. In articles the SVG is
  inlined with CSS variables so it follows the reader's theme live; download links switch to the matching file.
  Each plate has a written description, a values table and CSV/SVG/PNG links.
* **Chart headlines** (13 Nov 2026). The `title` is the headline on the Desk Plate, drawn as one line of
  Newsreader SemiBold 30px on a 960px plate (32px left inset, 28px right padding: 900px of usable width).
  Longer titles used to clip mid-word (for example "a working week that more than ha"). Write a short
  headline that still carries the chart's key message:
  - At most **60 characters**.
  - Must fit on one line: at most **900px** at 30px Newsreader SemiBold. `validate.py` measures this and
    fails the build if a new title would be truncated or is over the character budget.
  - Prefer the key figures and the movement. Put extra context in the `subtitle` or the `alt` text, not
    in the title.
  - The renderer wraps a too-long title or subtitle as a last-resort safety net so nothing is ever
    clipped, and shifts the plot down; a title that needs wrapping still fails validation - shorten it.
  - Charts published before this rule whose titles exceed the budget are grandfathered in the
    validator (`HEADLINE_GRANDFATHERED` in `charts.py`). Do not copy their titles.
* **Source line vs the wordmark** (13 Nov 2026). The plate footer draws `source_line` in 11px
  JetBrains Mono after the word "SOURCE", on the same baseline as the INSIDE DESK wordmark.
  A long source used to run into the wordmark. The renderer now truncates with an ellipsis so
  the source stops 8px short of the amber square at x=w−140 (780px budget on a 960px plate);
  `validate.py` checks that the fitted line stays inside that budget. The full source stays in
  the figcaption and the CSV. Prefer a source_line that already fits, but a long one will not
  fail the build - it will be ellipsised.
* Rules: a chart only where it carries the argument; no projections drawn as data; no Yahoo/Bloomberg/index-vendor
  data or anything whose terms forbid redistribution; never restyle per article - change `charts.py` once.
* Quantity: at least one chart per edition, usually 2-3 (see "Writing an edition"). The coordinator or a writer may add
  new open-data specs at any time: new dated id, `source_line`, `licence`, `alt` written against the latest value.
* More sources: `smard` (Bundesnetzagentur day-ahead power etc., CC BY 4.0), FRED `ECBDFR` with licence `fred-ecb`
  (the ECB Data Portal API is unreachable from the box, so prefer this for the ECB deposit rate), `static` with
  licence `meteofrance` (Météo-France open data, Licence Ouverte 2.0). AGSI+ gas storage needs an API key (none set up).
* Fetch failures never stop a build: if a source cannot be reached, `build.py` prints `! WARNING: fetch failed …` and
  draws the chart from the last saved CSV. Only a brand-new chart without any CSV stops the build. After a warning, check
  that the chart's `alt` text still matches the data it shows.

## ePaper

Built by `build.py` (module `epaper.py`, assets in `tools/epaper/`) for every edition whose `edition.yaml` ends with an
`epaper:` block. It starts with Sunday 18 October 2026; earlier editions have no ePaper.

- Output: `insidedesk/epaper/YYYY/MM/DD/<morning|evening|sunday>/` with `index.html` (all pages server-rendered, works
  without JS), `edition.json` (search, chart data, updates), `thumbs/pNN.png` and `inside-desk-YYYY-MM-DD-<slot>.pdf`.
  `insidedesk/epaper/index.html` shows the latest issue and the ePaper archive. Shared: `epaper/assets/`, `epaper/sw.js`
  (service worker, scope `insidedesk/epaper/` only, caches an issue for offline reading once opened), `manifest.webmanifest`.
- Content: the website edition (lead + one note per desk + closing) plus ePaper-only extras in
  `content/editions/<key>/epaper/*.md` (`kind: second | short | brief`), listed under `epaper.extras`. Aim for 3-4 pieces
  per desk. Each extra carries its own real `published:` time and is shown as "ePaper extra, added hh:mm". No
  placeholders: a desk with nothing fresh gets fewer pieces, never padding. `validate.py` refuses drafts.
- Layout is measured, not guessed: the build renders each issue in headless Chrome, shortens the on-page part of an
  over-long piece ("Continue in reading view"; the full text is always in the reading view) or gives a desk a
  continuation page, then renders thumbnails and the PDF. Unchanged issues are not re-rendered (`render.sha256`).
  Needs `node` (20+) and Chrome on the box; `--no-png` skips this step (validate will then report the missing assets).
- Chrome housekeeping (`tools/proc.py`): every headless Chrome of a build keeps its profile and temp files in one
  per-run dir (`$TMPDIR/insidedesk-build-<pid>-*`, exported as `INSIDEDESK_RUN_TMP` and `TMPDIR`). On exit, also on
  error, Ctrl-C or SIGTERM, the build kills any Chrome left from the run and removes that dir.
- Chrome binary: the box's system Google Chrome hangs in headless mode (since ~23 Oct 2026). Builds must use the
  Chrome-for-Testing copy via `PATH=/workspace/chs/bin:$PATH`. `build.py` also prepends that directory itself when
  the shim is present, so a forgotten export cannot fall back to the hanging binary.
- Chart PNG / OG cost: `chart_png` skips when `insidedesk/charts/<id>.png.sha256` still matches the SVG; OG images are
  only re-shot for the newest edition (or when the file is missing). A full release should stay near ~3 minutes.
  Published ePapers stay locked via `fit.sha256` (unchanged issues are not re-measured or re-rendered).
- Detached releases on this box: source `/workspace/insidedesk-release-helper.sh` (heartbeat while waiting, `ensure`
  relaunch if a waiter is frozen after a VM fork, curl `--max-time` on the live check). The 18:25 / 06:25 safety net
  must call `ensure` if the log has no `start` line by two minutes past the slot - a `sleep`ing waiter survives a
  failed writing run, but a VM fork freezes it until wall-clock resumes.
- Charts in the ePaper are interactive: line charts (hover/tap, series toggles, ranges) and, since 21 Oct 2026, bar
  charts (`hbar`, hover/tap/arrow keys; drawn by `epaper/assets/epaper-bars.js`, loaded only by issues that have one).
- Sunday "The week in data": from 25 Oct 2026 the spread is picked automatically: the Sunday pieces' own line charts,
  then line charts used by that week's editions (newest first), topped up from `SPREAD_FALLBACK` in `epaper.py`.
  Sunday 18 Oct keeps its original fixed spread (`DATA_SPREAD`), so the published issue does not change.
- Links: header nav "ePaper", front-page module, "Read this edition as ePaper" on edition pages, archive rows, feed
  items (with the PDF as enclosure) and sitemap entries.

### Schedule (Berlin time)

| Issue | ePaper | Website | Updates |
|---|---|---|---|
| Morning | 06:30 | 08:30 (same pieces) | none |
| Evening | 18:30 | 18:30 | until 22:30, each with its real time (17:30 until 19 Nov 2026) |
| Sunday Magazine | 10:00 | 10:00 | none |

Morning: set `epaper.available` to 06:30 and `published` to 08:30. Between the two, the build leaves the website
edition out (it is not due yet) and publishes the ePaper only; the archive marks it "ePaper only until 08:30".
Rebuild and release again after 08:30 so the website edition appears. Saturday is closed.

### Routine

    python3 insidedesk/tools/new_edition.py 2026-10-19 am            # edition + 2 draft extras per desk
    python3 insidedesk/tools/update_epaper.py add-extra 2026-10-19-am energy second the-slug   # optional 4th piece
    # write every piece; delete an extra you cannot source (and its line under epaper.extras)
    python3 insidedesk/tools/update_epaper.py stamp 2026-10-19-am    # real time on every extra, at release
    python3 insidedesk/tools/build.py && python3 insidedesk/tools/validate.py

Evening updates (until 22:30 Berlin; the tool refuses later and has no way to pass a time):

    python3 insidedesk/tools/update_epaper.py update 2026-10-19-pm "Energy: OPEC+ statement added" --piece the-slug
    python3 insidedesk/tools/build.py && python3 insidedesk/tools/validate.py   # then release

The toolbar then shows "Updated hh:mm", the Latest page (page 3 of every evening issue) lists each update, and an
open evening issue checks for updates every five minutes until 22:30 and offers to load them.

## Guard
`insidedesk/tools/check_paths.sh` fails if any changed path is outside `InsideDesk.html`, `q7c/`, `insidedesk/`.
Modes: git (working tree + index + untracked + commits since `BASE`, default `origin/main`), `--tree DIR`, `--stdin`.
`build.py` also refuses to write anywhere else.

Suggested CI (owner adds it; `.github/` is outside the Inside Desk paths, so it needs explicit approval):
```yaml
on: pull_request
jobs:
  guard:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 0 }
      - run: BASE=origin/${{ github.base_ref }} insidedesk/tools/check_paths.sh
```

## SEO notes
* `insidedesk/sitemap.xml` lists only `/insidedesk/` URLs (a sitemap may only list URLs under its own folder).
  Submit it and the front page `InsideDesk.html` in Google Search Console. A root `robots.txt` line is prepared in
  `insidedesk/robots-snippet.txt` but not created, because a root file affects every site on the domain.
* RSS: `insidedesk/feed.xml` (full text, chart PNGs, sources).
* Theme-following covers (14 Dec 2026): each weekly issue has cover.png (dark, unchanged) and cover-light.png (the cover
  in the light paper palette, rendered by weekly.py from a throw-away copy of magazine.html with tools/weekly-cover-light.css).
  The front page and the issue page carry both images (img.cv-dark / img.cv-light); desk.css shows the one matching data-theme,
  which is set before first paint, so the toggle swaps live without a flash. The archive and the ePaper index keep the dark cover only.
  The magazine cover on screen follows the theme through screen-only rules at the end of weekly-mag.css (between the
  screen-cover markers, left out of the render lock); print and both PDFs keep the dark cover. validate.py requires cover-light.png.

* Newspaper layout (14 Dec 2026). Print CSS: the "newspaper print layout" block in assets/weekly-mag.css (@page :left/:right
  with mirrored margins and margin boxes; the issue line goes to the inner top box via the inline style in mag_html) and the
  matching :left/:right colours in tools/weekly-pdf-dark.css (margins must stay identical, or the PDFs differ in page count).
  Headline groups are wrapped (.ahead on articles, with the Podium vs Print box inside; .shead on back sections) and kept with
  the start of their story by break-inside:avoid plus a padding/negative-margin reserve. render_magazine now runs:
  pass 1 (page numbers) -> _fit() (prints trial PDFs and sets per-sheet leading factors --k from FIT_STEPS so no page ends
  more than 12% empty; WK_FIT_DEBUG=1 prints every trial) -> numbered pass -> final light PDF -> magazine.html with the page
  viewer (viewer_block, screen only, CSS between "screen-only:start/end" markers, which the render lock ignores) -> dark PDF
  -> _stranded() on both PDFs (build fails if a heading is not on the same page as the first words after it) -> warning for
  pages over 15% empty -> _page_images(): pages/pNN.jpg and pNN-dark.jpg at 100 dpi (page 1 light uses cover-light.png).
  validate.py requires the viewer and one light and one dark image per PDF page. Chrome cannot set per-page section names in
  the running heads (no string-set/running() support), so the heads carry the brand and the issue line.
