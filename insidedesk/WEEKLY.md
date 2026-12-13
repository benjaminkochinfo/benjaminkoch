# Inside Desk weekly - house guide

*The week, counted.* One issue every Sunday. Free, no ads, no trackers. Every piece complete on the website, in the
magazine and in the PDF; nothing needs a link to finish. Pipeline and commands: tools/README.md ("The Sunday weekly").

## The voice
Calm, stubbornly constructive, contrarian against hype, pro-institutions and the dull machinery. British spelling.
Speak to "you". Humour that keeps credibility: wit about mechanisms and numbers, never about victims or people's looks,
never cheap. Plain words for ordinary readers; explain every term once.

## The quality bar (every piece)
1. **A thesis**, not a recap: one sentence the reader could disagree with. Bold it or put it under "The thesis".
2. **So what**: what it changes for money, policy, a household, or the next week.
3. **Second-order consequence**: what happens next along the chain (supply chain, budget, voting rule, insurer…).
4. **The overlooked number**: the figure the coverage skipped, with its source.
5. **A cross-desk connection**: the line between this desk and another (rates → AI financing → Seoul chips; Brent cargo → German heating oil).
6. **One quotable line** (front matter pull): aphoristic, short, ours. It must survive being read aloud at dinner.
7. **Facts**: every figure and quote traces to a source listed under the piece (fetched or already cited by the desk).
   Our own sums say "(desk arithmetic)". Polls are polls, with who was asked. No forecasts presented as fact; say
   "projection", "poll median", "scheduled". Finance pieces end with "Nothing here is investment advice."
8. **Tighten**: cut throat-clearing, adverbs and the second example. Short paragraphs, bold run-in labels.

## The issue, in order (with target lengths)
| Section | What it is | Words |
|---|---|---|
| Cover | Headline built from the week's counts; standfirst of two sentences; published time (real) | 40-60 |
| Note to readers | Only when something about the publication changes | 80-150 |
| Seven Numbers | Seven sourced figures that tell the week, one line each | 7 × 15 |
| The Long Read | The week's one big argument across desks; one chart; sections with run-in heads; "So what" | 1,000-1,300 |
| The Week in One Chart | One Desk Plate chart that carries a story by itself, plus a short reading of it | 300-450 |
| Podium vs Print | A quote against the document's own small print; thesis; verdict (Print/Podium, on points or clearly) | 450-650 |
| The Exchange Rate | Five official phrases "converted" into plain words; the quote is real, the conversion ours | 5 rows |
| The Four Rooms | Money Room (markets, money) · Map Room (geo-economics, security, politics) · Engine Room (tech, energy, climate) · Living Room (health, the Annex, the Ordinary Ledger). One piece per desk, all eleven desks covered across the issue | 300-480 each |
| The Scorecard | Our earlier calls graded: Right · Right, but cheap · Framed, not forecast · Wrong, fixed | 2-4 rows |
| Footnote of the Week | One clause from a document that says more than its headline | 60-90 |
| The Count Quiz | Five questions answered somewhere in the issue | 5 |
| The Sunday Sequence | Next week in dates: scheduled events only | 6-10 rows |
| Before you close the tab | Closing comment (plain, positive, optimistic), then: The week in one sentence · One thing you can do this week · What went right this week · In euros at home · Small words | 250-350 |

## Desk rules that still apply
* All eleven desks every issue. Energy rotates across oil, gas and LNG, renewables, nuclear, grids and storage, OPEC and
  geopolitics, companies, policy, markets and technology; German day-ahead power only when it is genuinely the story.
  Climate & Weather and Health & Care rotate topics; no returning to the same few stories.
* Charts: Desk Plate only (content/charts/<id>.yaml; headline at most 60 characters; source and licence line; CSV;
  openly licensed or public-domain data only; no Bloomberg or Yahoo data or links). At least one chart per issue,
  usually two to four, only where the data carries the story. Charts follow the reader's paper/terminal theme.
* Share buttons only (X intent links included). We never post anywhere.
* Never mention the hosting platform on public pages. Imprint, terms and privacy links stay complete.
* Never backdate: the published time is stamped at release (tools/weekly.py stamp).

## Writing workflow
1. Monday to Saturday, keep a list of the week's primary sources (statistics offices, central banks, agencies, parliaments).
2. Saturday/Sunday: pick the Long Read argument first; then the chart; then Podium vs Print; then one piece per desk.
3. Write each piece against the quality bar above; put the quotable line in pull.
4. Fill issue.yaml (cover, Seven Numbers, Exchange Rate, Scorecard, Footnote, Quiz, Sequence, close), each item with sources.
5. Build offline, read the issue page, the magazine and the PDF (pdftoppm), fix, then stamp, build, validate, release.

## House rules added 13-14 December 2026
* **Plain hyphens only.** No em dash and no en dash anywhere in an issue: write " - " where a dash separated clauses and "-"
  in ranges and scores (12-0, 58-50, 7-13 December). This covers pieces, issue.yaml, source titles, chart text and captions.
  validate.py fails on any em or en dash in content/weekly/<key>/ or in a generated weekly page.
* **Light and dark.** The site follows the reader's device theme and the magazine ships as two PDFs: the light one at the
  original name and a "-dark" twin. weekly.py builds both; nothing to do per issue except to check that validate.py passes
  (it requires both PDFs). New charts keep their -paper variants as before.

* **Newspaper layout (14 Dec 2026).** The magazine prints like a real paper, read left to right: verso/recto pages with
  mirrored running heads and folios (left page number bottom-left, right page number bottom-right), dense justified
  three-column text with column rules, and stories that run on without page breaks. weekly.py fits each issue
  automatically (vertical justification: a sheet is set slightly tighter or looser until no page ends more than ~12% empty;
  content is never cut). A headline, its standfirst and byline always sit directly above the start of their story; the build
  fails if any headline is stranded in either PDF. On screen, magazine.html opens with the printed edition page by page:
  the cover alone, then spreads 2-3, 4-5 ... on wide screens, single pages on phones (arrows, arrow keys, swipe), in the
  reader's theme; the full text edition follows below. Nothing to do by hand: just build and look at the PDF.
