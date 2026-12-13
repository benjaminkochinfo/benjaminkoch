"""Inside Desk - the Sunday weekly (from 13 Dec 2026).

One folder per issue:  insidedesk/content/weekly/<YYYY>-w<NN>/issue.yaml + one <slug>.md per piece.
build.py calls this module; it writes, per issue (dir = insidedesk/weekly/<YYYY>-w<NN>/):
  index.html          the permanent issue page (every piece in full, with charts and sources)
  <slug>.html         one page per piece (shareable, in feed + sitemap)
  magazine.html       the magazine ePaper (screen + print CSS, theme toggle)
  inside-desk-<key>.pdf, inside-desk-<key>-dark.pdf, cover.png   the full-text PDF (light, headless Chrome), its dark twin and the cover thumbnail
and, while any issue is published, the weekly front page (InsideDesk.html), plus weekly blocks for the
archive, the ePaper index, feed.xml and sitemap.xml. See insidedesk/WEEKLY.md and tools/README.md.

issue.yaml 'published' is the REAL release time (ISO 8601 with offset), stamped by 'weekly.py stamp <key>'
at release. 'PUBLISHED_AT' (the template value) or a future time keeps the issue unbuilt.
"""
import datetime as dt, glob, hashlib, html, html.parser, json, os, re, shutil, subprocess, tempfile
from urllib.parse import quote
import yaml, markdown

B = None   # the build module (set by build.py before use)
e = lambda s: html.escape(str(s if s is not None else ""), quote=True)
ROOM_ORDER = ["money", "map", "engine", "living"]
SECTION = {"long-read": "The Long Read", "one-chart": "The Week in One Chart", "podium-vs-print": "Podium vs Print"}
CLOSE_PARTS = [("sentence", "The week in one sentence"), ("habit", "One thing you can do this week"), ("went_right", "What went right this week"),
               ("euros", "In euros at home"), ("small_words", "Small words")]
TEMPLATE = "PUBLISHED_AT"

# ----------------------------------------------------------------- load
def _fm(path):
    t = open(path, encoding="utf-8").read()
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", t, re.S)
    return yaml.safe_load(m.group(1)), m.group(2).strip()

def issue_root():
    return os.path.join(B.CONTENT, "weekly")

def load_issues(now, quiet=False):
    out = []
    root = issue_root()
    if not os.path.isdir(root): return out
    for key in sorted(os.listdir(root)):
        yf = os.path.join(root, key, "issue.yaml")
        if not os.path.exists(yf): continue
        iss = yaml.safe_load(open(yf, encoding="utf-8"))
        if str(iss.get("published")) == TEMPLATE:
            if not quiet: print("  weekly", key, "not stamped yet (published: PUBLISHED_AT) - skipped")
            continue
        pub = dt.datetime.fromisoformat(str(iss["published"])).astimezone(B.TZ)
        if pub > now:
            if not quiet: print("  weekly", key, "not due until", pub.isoformat())
            continue
        d = f"insidedesk/weekly/{key}"
        iss.update(key=key, pub=pub, dir=d, path=d + "/index.html", mag=d + "/magazine.html", pdf=f"inside-desk-{key}.pdf", pdf_dark=f"inside-desk-{key}-dark.pdf",
                   cover=d + "/cover.png", cover_light=d + "/cover-light.png", og=f"insidedesk/og/weekly-{key}.png", url=B.BASE + d + "/", label=f"Week {iss['week']}")
        arts = []
        for slug in iss["pieces"]:
            fm, body = _fm(os.path.join(root, key, slug + ".md"))
            fm.update(slug=slug, body=body, path=f"{d}/{slug}.html", url=B.BASE + f"{d}/{slug}.html",
                      desk_name=B.DESKS[fm["desk"]][0], charts=fm.get("charts") or [])
            if fm.get("room"): fm["room_name"] = iss["rooms"][fm["room"]][0]
            arts.append(fm)
        iss["arts"] = arts
        out.append(iss)
    out.sort(key=lambda i: i["pub"], reverse=True)
    return out

def charts_used(issues):
    return {c for i in issues for a in i["arts"] for c in a["charts"]}

def by_section(iss, sec):
    return [a for a in iss["arts"] if a["section"] == sec]

def room_arts(iss, room):
    return [a for a in iss["arts"] if a.get("room") == room]

def stamp_txt(iss):
    p = iss["pub"]
    return f"{p:%A} {p.day} {p:%B %Y}, {p:%H:%M} {B.tzlabel(p)}"

def reading_paths(iss):
    lr = by_section(iss, "long-read"); oc = by_section(iss, "one-chart"); pv = by_section(iss, "podium-vs-print")
    m = lambda xs: sum(int(a.get("minutes") or 2) for a in xs)
    short = 3 + m(oc); mid = short + m(lr) + m(pv) + 2; full = 6 + m(iss["arts"])
    return short, mid, full

# ----------------------------------------------------------------- shared rendering
def refs(pid, s):
    def one(m):
        ns = re.findall(r"\d+", m.group(0))
        return '<sup class="ref">' + ",".join(f'<a href="#{pid}-s{n}" aria-label="Source {n}">{n}</a>' for n in ns) + "</sup>"
    return re.sub(r"\s?(?:\[\d+\])+", one, s)

def mag_figure(page, spec, svg, table):
    cid = spec["id"]
    lic = B.sources.LICENCES[spec["licence"]] + (" " + B.sources.LICENCES[spec["licence_extra"]] if spec.get("licence_extra") else "")
    rows = "".join("<tr>" + "".join((f"<th>{e(c)}</th>" if i == 0 else f"<td>{e(c)}</td>") for c in r) + "</tr>" for i, r in enumerate(table))
    return f'''<figure class="mplate" id="m-chart-{cid}"><div class="mplate-svg">{B.themeable(svg)}</div>
<figcaption><p class="mplate-src">Source: {e(spec["source_line"])}. {e(lic)} · <a href="{B.rel(page, f'insidedesk/data/{cid}.csv')}" download>Data (CSV)</a></p>
<p class="mplate-alt">{e(spec["alt"])}</p><details class="mplate-tbl"><summary>Values as a table</summary><table>{rows}</table></details></figcaption></figure>'''

def md(pid, text, page, rendered, mag=False):
    tokens = {}
    def sub(m):
        cid = m.group(1); tok = f"WCHARTTOKEN{len(tokens)}X"
        spec, svg, table = rendered[cid]
        tokens[tok] = mag_figure(page, spec, svg, table) if mag else B.figure_html(page, spec, svg, table)
        return "\n\n" + tok + "\n\n"
    text = re.sub(r"^\[\[chart:([a-z0-9\-]+)\]\]\s*$", sub, text, flags=re.M)
    out = refs(pid, markdown.markdown(text, extensions=["extra", "smarty"], output_format="html"))
    for tok, fig in tokens.items():
        out = out.replace(f"<p>{tok}</p>", fig).replace(tok, fig)
    return out

def src_list(pid, srcs, cls="w-src"):
    li = "".join(f'<li id="{pid}-s{s["n"]}"><a href="{e(s["url"])}" rel="noopener">{e(s["title"])}</a> - {e(s["publisher"])}, {e(s["date"])}.</li>' for s in srcs)
    return f'<ol class="{cls}">{li}</ol>'

def flat_src(srcs, cls="w-src-inline"):
    return '<span class="' + cls + '">' + " · ".join(f'<a href="{e(s["url"])}" rel="noopener">{e(s["publisher"])}</a>' for s in srcs) + "</span>"

def css_link(page):
    return f'<link rel="stylesheet" href="{B.rel(page, "insidedesk/assets/weekly.css")}">'

def pvp_box(a):
    p, q = a["podium"], a["print"]
    src = a["sources"][0]["url"] if a.get("sources") else "#"
    return f'''<section class="pvp" aria-label="Podium versus print">
  <div class="pvp-col pvp-podium"><div class="pvp-tag">Podium</div><blockquote><p>“{e(p["quote"])}”</p></blockquote>
    <p class="pvp-who"><a href="{e(src)}" rel="noopener">{e(p["who"])}</a>, {e(p["when"])}</p></div>
  <div class="pvp-vs" aria-hidden="true">vs</div>
  <div class="pvp-col pvp-print"><div class="pvp-tag">Print</div><p class="pvp-fig">{e(q["figure"])}</p><p class="pvp-line">{e(q["line"])}</p>
    <p class="pvp-who"><a href="{e(src)}" rel="noopener">The Commission's own release</a>, {e(p["when"])}</p></div>
</section>'''

def kick_of(a):
    if a["section"] == "room": return f'{e(a.get("room_name", ""))} · {e(a["kicker"])}'
    return e(SECTION.get(a["section"], a.get("kicker", "")))

def piece_block(page, iss, a, rendered, h="h2"):
    pid = a["slug"]
    pull = f'<p class="w-pull">“{e(a["pull"])}”</p>' if a.get("pull") else ""
    pv = pvp_box(a) if a["section"] == "podium-vs-print" else ""
    verdict = f'<p class="w-verdict"><b>Verdict</b> {e(a["verdict"])}</p>' if a.get("verdict") else ""
    return f'''<article class="w-piece w-{a["section"]}" id="{pid}">
  <div class="kicker">{kick_of(a)}</div>
  <{h} class="w-h"><a href="{B.rel(page, a["path"])}">{e(a["title"])}</a></{h}>
  <p class="deck">{e(a["dek"])}</p>
  <p class="byline"><span class="badge">{e(a["desk_name"])}</span><span>{e(B.AUTHOR)} / The Desk</span><span aria-hidden="true">·</span><span>{a["minutes"]} min read</span></p>
  {pv}{pull}
  <div class="prose">{md(pid, a["body"], page, rendered)}</div>
  {verdict}
  <details class="w-srcs"><summary>Sources for this piece ({len(a["sources"])})</summary>{src_list(pid, a["sources"])}</details>
  {B.share_row(a["url"], a["title"], "Share this piece")}
</article>'''

# ----------------------------------------------------------------- issue sections
def pdf_link(page, iss, cls, label):
    """PDF link that follows the reader's theme: the light (paper) PDF keeps the original URL, the dark one is its -dark sibling.
    desk.js / the magazine's inline script swap the href with the theme; without JS the light PDF is linked."""
    light, dark = B.rel(page, iss["dir"] + "/" + iss["pdf"]), B.rel(page, iss["dir"] + "/" + iss["pdf_dark"])
    c = f' class="{cls}"' if cls else ""
    return f'<a{c} href="{light}" data-theme-asset data-paper="{light}" data-term="{dark}" download>{label}</a>'

def cover_imgs(page, iss, attrs, alt):
    """Two <img>: the dark cover (cover.png, the original file) and the light one (cover-light.png). CSS shows the one
    matching data-theme, which the inline head script sets before first paint, so there is no flash and the toggle swaps live."""
    dark, light = B.rel(page, iss["cover"]), B.rel(page, iss["cover_light"])
    return (f'<img class="cv-dark" src="{dark}" alt="{alt}"{attrs}>'
            f'<img class="cv-light" src="{light}" alt="" aria-hidden="true"{attrs}>')

def cover_block(page, iss, h="h1", front=False):
    short, mid, full = reading_paths(iss)
    to_issue = f'<a class="btn btn-amber" href="{B.rel(page, iss["path"])}">Read the issue</a> ' if front else ""
    return f'''<section class="w-cover" aria-labelledby="w-cover-h">
  <div class="w-cover-txt">
    <div class="kicker">{"This week's issue · " if front else "Inside Desk · "}{e(iss["label"])} · {e(iss["dates"])}</div>
    <{h} id="w-cover-h" class="w-title">{e(iss["title"])}</{h}>
    <p class="lede-sub">{e(iss["standfirst"])}</p>
    <p class="w-stamp">Published <time datetime="{iss["pub"].isoformat()}">{e(stamp_txt(iss))}</time> · {len(iss["arts"])} pieces · 11 desks · about {full} minutes in full</p>
    <p class="ep-actions">{to_issue}<a class="btn{"" if front else " btn-amber"}" href="{B.rel(page, iss["mag"])}">Open the magazine</a> {pdf_link(page, iss, "btn", "Download the PDF")}</p>
  </div>
  <a class="w-cover-img" href="{B.rel(page, iss["mag"])}">{cover_imgs(page, iss, ' width="420" height="594"', f"Cover of the Inside Desk magazine, {e(iss['label'])}, {e(iss['dates'])}")}</a>
</section>'''

def note_block(iss):
    n = iss.get("note")
    if not n: return ""
    body = "".join(f"<p>{e(p)}</p>" for p in str(n["text"]).split("\n\n"))
    return f'<aside class="w-note" id="note" aria-labelledby="w-note-h"><h2 id="w-note-h">{e(n["title"])}</h2>{body}<p class="w-sign">Dr. Benjamin Koch, for the Desk</p></aside>'

def paths_block(page, iss, prefix=""):
    short, mid, full = reading_paths(iss)
    lr = by_section(iss, "long-read")
    a = lambda x: f'{prefix}#{x}'
    return f'''<section class="w-paths" aria-labelledby="w-paths-h"><h2 id="w-paths-h" class="section-h">Three ways to read it</h2><div class="w-paths-g">
<a href="{a("seven")}"><b>{short} min</b><span>Seven Numbers, the Week in One Chart and the close.</span></a>
<a href="{a(lr[0]["slug"] if lr else "seven")}"><b>{mid} min</b><span>Add the Long Read and Podium vs Print.</span></a>
<a href="{a("rooms")}"><b>{full} min</b><span>The whole issue: eleven desks in four rooms.</span></a></div></section>'''

def seven_block(iss, hid="w-seven-h", sid="seven"):
    rows = "".join(f'<li><b>{e(x["n"])}</b><span>{e(x["text"])}</span><small>{flat_src(x["sources"])}</small></li>' for x in iss["seven"])
    return f'<section class="w-seven" id="{sid}" aria-labelledby="{hid}"><h2 id="{hid}" class="section-h">Seven Numbers</h2><ol class="w-seven-l">{rows}</ol></section>'

def exchange_block(iss):
    rows = "".join(f'<tr><td><i>{e(x["said"])}</i></td><td>{e(x["plain"])}</td><td>{e(x["who"])}<br>{flat_src(x["sources"])}</td></tr>' for x in iss["exchange"])
    return f'''<section class="w-block" id="exchange" aria-labelledby="w-ex-h"><div class="kicker">The Exchange Rate</div><h2 id="w-ex-h" class="w-h">Official phrases, at today's rate</h2>
<p class="deck">The quotes are real and sourced. The conversions are the desk's reading.</p>
<div class="tbl"><table class="w-table"><thead><tr><th scope="col">They said</th><th scope="col">In plain words</th><th scope="col">Who</th></tr></thead><tbody>{rows}</tbody></table></div></section>'''

def score_block(iss):
    rows = "".join(f'<tr><td class="w-mono">{e(x["when"])}</td><td>{e(x["said"])}</td><td>{e(x["happened"])}</td><td><b class="w-grade">{e(x["grade"])}</b><br><small>{e(x["note"])}</small><br>{flat_src(x["sources"])}</td></tr>' for x in iss["scorecard"])
    return f'''<section class="w-block" id="scorecard" aria-labelledby="w-sc-h"><div class="kicker">The Scorecard</div><h2 id="w-sc-h" class="w-h">What we said, what happened</h2>
<p class="deck">Grades: Right · Right, but cheap · Framed, not forecast · Wrong, fixed. We grade ourselves first.</p>
<div class="tbl"><table class="w-table"><thead><tr><th scope="col">When</th><th scope="col">We said</th><th scope="col">What happened</th><th scope="col">Grade</th></tr></thead><tbody>{rows}</tbody></table></div></section>'''

def foot_block(iss):
    f = iss["footnote"]
    return f'''<section class="w-block w-foot" id="footnote" aria-labelledby="w-ft-h"><div class="kicker">Footnote of the Week</div><h2 id="w-ft-h" class="w-h">One clause, a whole trend</h2>
<blockquote><p>“{e(f["quote"])}”</p></blockquote><p class="faint">{e(f["where"])} · {flat_src(f["sources"])}</p><p>{e(f["note"])}</p></section>'''

def quiz_block(iss):
    qs = "".join(f'''<li><p>{e(q["q"])}</p><p class="w-opts">{" · ".join(e(o) for o in q["options"])}</p><details><summary>Answer</summary><p><b>{e(q["answer"])}</b>. {e(q["note"])}</p></details></li>''' for q in iss["quiz"])
    return f'''<section class="w-block" id="quiz" aria-labelledby="w-qz-h"><div class="kicker">The Count Quiz</div><h2 id="w-qz-h" class="w-h">Five questions on the week</h2>
<p class="deck">Every answer is somewhere in this issue. No scores are kept, anywhere.</p><ol class="w-quiz">{qs}</ol></section>'''

def seq_block(iss):
    rows = "".join(f'<tr><td class="w-mono">{e(x["when"])}</td><td>{e(x["what"])}<br>{flat_src(x["sources"])}</td></tr>' for x in iss["sequence"])
    return f'''<section class="w-block" id="sequence" aria-labelledby="w-sq-h"><div class="kicker">The Sunday Sequence</div><h2 id="w-sq-h" class="w-h">Next week in dates</h2>
<p class="deck">What is scheduled, never what will happen. Polls are polls.</p><div class="tbl"><table class="w-table"><tbody>{rows}</tbody></table></div></section>'''

def close_block(iss):
    c = iss["closing"]
    para = lambda t: re.sub(r"\[(\d+)\]", lambda m: f'<sup class="ref"><a href="#wc-s{m.group(1)}">{m.group(1)}</a></sup>', e(t))
    cards = [f'<div class="cl-item cl-sentence"><h3>The week in one sentence</h3><p>{e(iss["sentence"])}</p></div>']
    for key, label in CLOSE_PARTS[1:]:
        p = c.get(key)
        if not p: continue
        head = f"<h3>{e(label)}</h3>" + (f'<p class="cl-term">{e(p["term"])}</p>' if p.get("term") else "")
        note = f'<p class="cl-note">{e(p["note"])}</p>' if p.get("note") else ""
        cards.append(f'<div class="cl-item cl-{key.replace("_", "-")}">{head}<p>{para(p["text"])}</p>{note}</div>')
    srcs = "".join(f'<li id="wc-s{x["n"]}"><a href="{e(x["url"])}" rel="noopener">{e(x["title"])}</a> - {e(x["publisher"])}, {e(x["date"])}</li>' for x in c["sources"])
    return f'''<section class="closing" id="close" aria-labelledby="w-cl-h">
  <div class="closing-head"><div class="kicker">End of issue</div><h2 id="w-cl-h" class="closing-title">Before you close the tab</h2></div>
  <p class="w-comment">{e(c["comment"])}</p>
  <div class="cl-grid">{"".join(cards)}</div>
  <div class="cl-foot"><h3 class="rail-h">Sources for this section</h3><ol class="cl-src">{srcs}</ol>
  <p class="faint">Commentary for information only. Not investment, legal, tax, medical or political advice. "Desk arithmetic" is our own calculation from the cited figures.</p></div>
</section>'''

def ordered(iss):
    out = [a for s in ("long-read", "one-chart", "podium-vs-print") for a in by_section(iss, s)]
    for r in ROOM_ORDER: out += room_arts(iss, r)
    return out

def contents_block(page, iss, link_pages=False):
    rows = []
    for a in ordered(iss):
        href = B.rel(page, a["path"]) if link_pages else f'#{a["slug"]}'
        k = SECTION.get(a["section"]) or f'{iss["rooms"][a["room"]][0]} · {a["kicker"]}'
        rows.append(f'<li><a href="{href}"><span class="k">{e(k)}</span><b>{e(a["title"])}</b><small>{e(a["desk_name"])} · {a["minutes"]} min</small></a></li>')
    return f'<ol class="w-toc">{"".join(rows)}</ol>'

def issue_ld(iss):
    return {"@context": "https://schema.org", "@type": "PublicationIssue", "issueNumber": str(iss["week"]), "name": f'Inside Desk, {iss["label"]}, {iss["dates"]}',
            "headline": iss["title"], "description": iss["standfirst"], "datePublished": iss["pub"].isoformat(), "url": iss["url"], "inLanguage": "en-GB",
            "isAccessibleForFree": True, "image": [B.BASE + iss["og"]],
            "isPartOf": {"@type": "Periodical", "name": "Inside Desk", "url": B.BASE + B.HOME},
            "publisher": {"@type": "NewsMediaOrganization", "name": "Inside Desk", "url": B.BASE + B.HOME},
            "encoding": [{"@type": "MediaObject", "name": "Light (paper) PDF", "encodingFormat": "application/pdf", "contentUrl": iss["url"] + iss["pdf"]},
                         {"@type": "MediaObject", "name": "Dark PDF", "encodingFormat": "application/pdf", "contentUrl": iss["url"] + iss["pdf_dark"]}],
            "hasPart": [{"@type": "NewsArticle", "headline": a["title"], "url": a["url"], "datePublished": iss["pub"].isoformat()} for a in iss["arts"]]}

def issue_page(iss, rendered, issues):
    page = iss["path"]
    lead = [a for s in ("long-read", "one-chart", "podium-vs-print") for a in by_section(iss, s)]
    rooms = []
    for r in ROOM_ORDER:
        name, sub, _ = iss["rooms"][r]
        rooms.append(f'<section class="w-room" id="room-{r}" aria-labelledby="room-{r}-h"><div class="w-band"><h2 id="room-{r}-h">{e(name)}</h2><span>{e(sub)}</span></div>'
                     + "".join(piece_block(page, iss, a, rendered, "h3") for a in room_arts(iss, r)) + "</section>")
    older = [x for x in issues if x["pub"] < iss["pub"]]
    nav = '<nav class="ed-nav" aria-label="Issues">' + (f'<a href="{B.rel(page, older[0]["path"])}">← Previous issue: {e(older[0]["label"])}</a> · ' if older else "") + f'<a href="{B.rel(page, "insidedesk/archive.html")}">Archive: every issue and every daily edition</a></nav>'
    inner = f'''<main id="main" class="wrap w-issue">
{cover_block(page, iss)}
{B.share_row(iss["url"], iss["title"], "Share this issue")}
{note_block(iss)}
<div class="w-intro">{paths_block(page, iss)}<section class="w-contents" aria-labelledby="w-ct-h"><h2 id="w-ct-h" class="section-h">In this issue</h2>{contents_block(page, iss)}</section></div>
{seven_block(iss)}
{"".join(piece_block(page, iss, a, rendered) for a in lead)}
{exchange_block(iss)}
<div id="rooms" class="w-rooms">{"".join(rooms)}</div>
{score_block(iss)}{foot_block(iss)}{quiz_block(iss)}{seq_block(iss)}
{close_block(iss)}
<p class="notice">Commentary for information only. Not investment, legal, tax, medical or political advice. Not an offer or solicitation. Analysis may be incomplete or wrong. Charts show published public data, not a trading feed. Nothing here is investment advice.</p>
{B.support_ask(page)}
{B.share_row(iss["url"], iss["title"], "Pass it on")}
{nav}
</main>
'''
    t = f'{iss["title"]} - Inside Desk, {iss["label"]}'
    return (B.head(page, t, iss["standfirst"], iss["url"], iss["og"], "article", issue_ld(iss),
                   extra=f'<meta property="article:published_time" content="{iss["pub"].isoformat()}">' + css_link(page))
            + B.masthead(page, "home") + inner + B.footer(page))

def piece_page(iss, a, rendered):
    page = a["path"]; pid = a["slug"]
    ld = {"@context": "https://schema.org", "@type": "NewsArticle", "headline": a["title"], "description": a["dek"],
          "datePublished": iss["pub"].isoformat(), "dateModified": iss["pub"].isoformat(), "inLanguage": "en-GB", "isAccessibleForFree": True,
          "mainEntityOfPage": a["url"], "image": [B.BASE + iss["og"]], "articleSection": a["desk_name"], "author": {"@type": "Person", "name": B.AUTHOR},
          "publisher": {"@type": "NewsMediaOrganization", "name": "Inside Desk", "url": B.BASE + B.HOME, "logo": {"@type": "ImageObject", "url": B.BASE + "insidedesk/assets/icon-512.png"}},
          "isPartOf": {"@type": "PublicationIssue", "issueNumber": str(iss["week"]), "url": iss["url"]}, "citation": [s["url"] for s in a["sources"]]}
    more = "".join(f'<li><a href="{B.rel(page, x["path"])}"><span class="k">{kick_of(x)}</span><b>{e(x["title"])}</b></a></li>' for x in ordered(iss) if x is not a)
    pull = f'<p class="w-pull">“{e(a["pull"])}”</p>' if a.get("pull") else ""
    pv = pvp_box(a) if a["section"] == "podium-vs-print" else ""
    verdict = f'<p class="w-verdict"><b>Verdict</b> {e(a["verdict"])}</p>' if a.get("verdict") else ""
    srcs = "".join(f'<li id="{pid}-s{s["n"]}"><a href="{e(s["url"])}" rel="noopener">{e(s["title"])}</a> - {e(s["publisher"])}, {e(s["date"])}.</li>' for s in a["sources"])
    body = f'''<main id="main" class="wrap article-wrap">
<article class="article" data-article data-id="{e(a["path"])}" data-title="{e(a["title"])}" data-url="{e(B.rel(page, a["path"]))}" data-dek="{e(a["dek"])}">
  <p class="crumbs"><a href="{B.rel(page, iss["path"])}">{e(iss["label"])} · {e(iss["dates"])}</a></p>
  <div class="kicker">{kick_of(a)}</div>
  <h1 class="headline">{e(a["title"])}</h1>
  <p class="deck">{e(a["dek"])}</p>
  <p class="byline"><span class="badge">{e(a["desk_name"])}</span><span>{e(B.AUTHOR)} / The Desk</span><span aria-hidden="true">·</span>
    <time datetime="{iss["pub"].isoformat()}">{e(stamp_txt(iss))}</time><span aria-hidden="true">·</span><span>{a["minutes"]} min read</span></p>
  {B.share_row(a["url"], a["title"])}
  {pv}{pull}
  <div class="prose">{md(pid, a["body"], page, rendered)}</div>
  {verdict}
  <section class="sources" aria-labelledby="s-h"><h2 id="s-h">Sources</h2><ol>{srcs}</ol>
    <p class="faint">Every figure in this piece traces to a source above or to the desk's own arithmetic on those sources, marked as such. Quotations are short and attributed. Spot an error? <a href="mailto:insidedesk@benjaminkoch.info?subject={e(quote('Correction: ' + a['title']))}">Write to the desk</a>; corrections are logged on the <a href="{B.rel(page, 'insidedesk/method.html')}#corrections">method page</a>.</p></section>
  <p class="notice">Commentary for information only. Not investment, legal, tax, medical or political advice. Not an offer or solicitation. Analysis may be incomplete or wrong.</p>
  <p class="w-inissue">This piece appears in <a href="{B.rel(page, iss["path"])}">Inside Desk, {e(iss["label"])}</a> · <a href="{B.rel(page, iss["mag"])}">the magazine</a> · {pdf_link(page, iss, "", "PDF")}</p>
  {B.support_ask(page)}
  <div class="tools">{B.share_row(a["url"], a["title"], "Pass it on")}<button class="btn btn-s" type="button" data-save>Save for later</button><button class="btn btn-s" type="button" data-print>Print</button></div>
</article>
<aside class="more" aria-labelledby="more-h"><h2 id="more-h" class="section-h">Also in {e(iss["label"])}</h2><ul class="more-list">{more}</ul></aside>
</main>
'''
    return (B.head(page, a["title"] + " - Inside Desk", a["dek"], a["url"], iss["og"], "article", ld,
                   extra=f'<meta property="article:published_time" content="{iss["pub"].isoformat()}"><meta property="article:section" content="{e(a["desk_name"])}">' + css_link(page))
            + B.masthead(page, "home") + body + B.footer(page))

# ----------------------------------------------------------------- front page (InsideDesk.html while weekly issues exist)
def card(page, iss, a, big=False):
    return f'''<article class="card{" w-card-big" if big else ""}"><div class="kicker">{kick_of(a)}</div>
<h3 class="card-h"><a href="{B.rel(page, a["path"])}">{e(a["title"])}</a></h3><p class="deck">{e(a["dek"])}</p>
{f'<p class="w-pull w-pull-s">“{e(a["pull"])}”</p>' if a.get("pull") and big else ""}
<p class="meta"><span>{e(a["desk_name"])}</span> · <span>{a["minutes"]} min</span> · <a href="{B.rel(page, a["path"])}">Read the piece →</a></p></article>'''

def shelf(page, issues, swap=False):
    rows = "".join(f'''<li><a class="w-shelf-c" href="{B.rel(page, i["path"])}">{cover_imgs(page, i, ' width="120" height="170" loading="lazy"', "") if swap else f'<img src="{B.rel(page, i["cover"])}" alt="" width="120" height="170" loading="lazy">'}</a><div><span class="ar-slot">{e(i["label"])} · {e(i["dates"])}</span>
<a class="ar-title" href="{B.rel(page, i["path"])}">{e(i["title"])}</a><span class="ar-n">Published <time datetime="{i["pub"].isoformat()}">{e(stamp_txt(i))}</time> · {len(i["arts"])} pieces · <a href="{B.rel(page, i["mag"])}">Magazine</a> · {pdf_link(page, i, "", "PDF")}</span></div></li>''' for i in issues)
    return f'<ol class="w-shelf">{rows}</ol>'

def front_page(issues, eds, rendered, se):
    page = B.HOME; iss = issues[0]
    lr = by_section(iss, "long-read"); oc = by_section(iss, "one-chart"); pv = by_section(iss, "podium-vs-print")
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "NewsMediaOrganization", "@id": B.BASE + B.HOME + "#org", "name": "Inside Desk", "url": B.BASE + B.HOME,
         "logo": B.BASE + "insidedesk/assets/icon-512.png", "founder": {"@type": "Person", "name": B.AUTHOR},
         "email": B.PUBLISHER["email"], "publishingPrinciples": B.BASE + "insidedesk/method.html"},
        {"@type": "WebSite", "name": "Inside Desk", "url": B.BASE + B.HOME, "inLanguage": "en-GB", "publisher": {"@id": B.BASE + B.HOME + "#org"}},
        issue_ld(iss)]}
    lead_html = ""
    if lr:
        a = lr[0]
        paras = [p for p in re.split(r"\n\s*\n", a["body"]) if p.strip() and not p.startswith("[[chart:") and not p.startswith("#")][:2]
        ex = "".join(f"<p>{e(B.strip_refs(re.sub(r'[*]', '', p)))}</p>" for p in paras)
        lead_html = f'''<article class="card lead w-lead"><div class="kicker">The Long Read</div>
<h2 class="headline"><a href="{B.rel(page, a["path"])}">{e(a["title"])}</a></h2><p class="deck">{e(a["dek"])}</p>
<div class="prose lead-ex">{ex}</div><p class="w-pull">“{e(a["pull"])}”</p>
<p class="meta"><span>{a["minutes"]} min</span> · <a href="{B.rel(page, a["path"])}">Read the Long Read →</a></p></article>'''
    chart_html = ""
    if oc:
        a = oc[0]
        fig = B.figure_html(page, *rendered[a["charts"][0]]) if a["charts"] else ""
        chart_html = f'''<section class="w-onechart" aria-labelledby="w-oc-h"><div class="kicker">The Week in One Chart</div><h2 id="w-oc-h" class="w-h"><a href="{B.rel(page, a["path"])}">{e(a["title"])}</a></h2><p class="deck">{e(a["dek"])}</p>{fig}<p class="meta"><a href="{B.rel(page, a["path"])}">Read the chart note →</a></p></section>'''
    pv_html = card(page, iss, pv[0], True) if pv else ""
    rooms = []
    for r in ROOM_ORDER:
        name, sub, _ = iss["rooms"][r]
        rooms.append(f'<section class="w-room-f" aria-labelledby="fr-{r}"><div class="w-band"><h3 id="fr-{r}">{e(name)}</h3><span>{e(sub)}</span></div><div class="grid">{"".join(card(page, iss, a) for a in room_arts(iss, r))}</div></section>')
    daily = ""
    if eds:
        prev_link = f' · <a href="{B.rel(page, eds[1]["path"])}">Previous: {e(eds[1]["slot_name"])}, {e(B.short_day(eds[1]["d"]))}</a>' if len(eds) > 1 else ""
        daily = f'''<section class="archive-teaser" aria-labelledby="ar-h"><h2 id="ar-h" class="section-h">The daily archive</h2>
<p class="faint">Every morning, evening and Sunday edition from the daily years stays at its own address, with every piece, chart and closing section.</p>
<div class="ar-recent">{"".join(B.edition_row(page, x, False, True) for x in eds[:4])}</div>
<p class="archive-links"><a href="{B.rel(page, eds[0]["path"])}">Last daily edition: {e(eds[0]["slot_name"])}, {e(B.short_day(eds[0]["d"]))}</a>{prev_link} · <a href="{B.rel(page, "insidedesk/archive.html")}">Every edition, day by day →</a> · <a href="{B.rel(page, "insidedesk/epaper/index.html")}">ePaper archive</a> · <a href="{B.rel(page, "insidedesk/feed.xml")}">RSS</a></p></section>'''
    theses = "".join(f'<div class="thesis"><h3>{e(t)}</h3><p>{e(d)}</p></div>' for t, d in B.INSIGHTS[:4])
    close = f'''<section class="w-close-f" aria-labelledby="w-cf-h"><div class="kicker">Before you close the tab</div><h2 id="w-cf-h" class="w-h">The week in one sentence</h2><p class="w-comment">{e(iss["sentence"])}</p>
<p class="meta"><a href="{B.rel(page, iss["path"])}#close">The whole close: one thing to do, what went right, in euros at home, small words →</a></p></section>'''
    inner = f'''<main id="main" class="wrap w-front">
{cover_block(page, iss, "h1", True)}
{B.share_row(iss["url"], iss["title"], "Share this issue")}
{note_block(iss)}
{seven_block(iss)}
<div class="layout"><div class="stack">{lead_html}</div><aside class="side">{pv_html}
<div class="rail"><h2 class="rail-h">In this issue</h2>{contents_block(page, iss, True)}</div></aside></div>
{chart_html}
<section id="rooms" class="w-rooms-f" aria-labelledby="w-rooms-h"><h2 id="w-rooms-h" class="section-h">The four rooms: eleven desks, one week</h2>{"".join(rooms)}</section>
{close}
{B.support_ask(page)}
<section class="w-issues" aria-labelledby="w-is-h"><h2 id="w-is-h" class="section-h">Weekly issues</h2>{shelf(page, issues, swap=True)}<p class="faint">Inside Desk is published every Sunday. Every issue stays at its own address, with its magazine and PDF.</p></section>
{B.ledger_module(page, se)}
{daily}
<section class="theses" aria-labelledby="th-h"><h2 id="th-h" class="section-h">What this desk actually believes</h2><div class="thesis-grid">{theses}</div><p><a href="{B.rel(page, "insidedesk/method.html")}">All standing theses and the method →</a></p></section>
</main>
'''
    return (B.head(page, "Inside Desk - The week, counted", B.DESCRIPTION, B.BASE + B.HOME, iss["og"], "website", ld, extra=css_link(page))
            + B.masthead(page, "home") + inner + B.footer(page))

# ----------------------------------------------------------------- archive / ePaper index / feed / sitemap hooks
def archive_block(page, issues):
    if not issues: return ""
    return f'<section class="w-issues" aria-labelledby="w-ar-h"><h2 id="w-ar-h" class="section-h">Weekly issues</h2>{shelf(page, issues)}</section><h2 class="section-h">Daily editions, day by day</h2>'

def epaper_block(page, issues):
    if not issues: return ""
    return f'<section class="w-issues" aria-labelledby="w-ep-h"><h2 id="w-ep-h" class="section-h">The weekly magazine</h2>{shelf(page, issues)}<p class="faint">Every Sunday issue as a magazine, with the full text of every piece and a PDF to keep. The daily ePapers stay below.</p></section>'

def feed_items(issues, rendered):
    from email.utils import format_datetime
    out = []
    for iss in issues:
        for a in ordered(iss):
            body = re.sub(r'<figure class="plate".*?</figure>', "", md(a["slug"], a["body"], a["path"], rendered), flags=re.S)
            imgs = "".join(f'<p><img src="{B.BASE}insidedesk/charts/{c}.png" alt="{e(rendered[c][0]["alt"])}" width="960"></p>' for c in a["charts"])
            srcs = "".join(f'<li><a href="{e(s["url"])}">{e(s["title"])}</a> - {e(s["publisher"])}</li>' for s in a["sources"])
            content = f"<p><em>{e(a['dek'])}</em></p>{imgs}{body}<h3>Sources</h3><ol>{srcs}</ol><p>Commentary for information only. Not advice.</p>"
            out.append(f'''  <item>
    <title>{e(a["title"])}</title>
    <link>{a["url"]}</link>
    <guid isPermaLink="true">{a["url"]}</guid>
    <pubDate>{format_datetime(iss["pub"])}</pubDate>
    <category>{e(a["desk_name"])}</category>
    <dc:creator>{e(B.AUTHOR)}</dc:creator>
    <description>{e(a["dek"])}</description>
    <content:encoded><![CDATA[{content.replace("]]>", "]]&gt;")}]]></content:encoded>
  </item>''')
        size = os.path.getsize(os.path.join(B.ROOT, iss["dir"], iss["pdf"])) if os.path.exists(os.path.join(B.ROOT, iss["dir"], iss["pdf"])) else 0
        out.insert(len(out) - len(iss["arts"]), f'''  <item>
    <title>{e(f'Inside Desk, {iss["label"]} ({iss["dates"]}): {iss["title"]}')}</title>
    <link>{iss["url"]}</link>
    <guid isPermaLink="true">{iss["url"]}</guid>
    <pubDate>{format_datetime(iss["pub"])}</pubDate>
    <category>Weekly issue</category>
    <dc:creator>{e(B.AUTHOR)}</dc:creator>
    <description>{e(iss["standfirst"])}</description>
    <enclosure url="{iss["url"]}{iss["pdf"]}" length="{size}" type="application/pdf"/>
  </item>''')
    return out

def sitemap_urls(issues):
    urls = []
    for iss in issues:
        urls += [(iss["dir"] + "/", iss["pub"]), (iss["mag"], iss["pub"])] + [(a["path"], iss["pub"]) for a in iss["arts"]]
    return urls

# ----------------------------------------------------------------- magazine + PDF
MAG_BOOT = '<script>(function(){var d=document.documentElement,t=null;try{var L=localStorage,s=L.getItem("id.theme"),o=L.getItem("it.theme");if(s==="paper"||s==="terminal")t=s;else if(o==="paper"){t="paper";L.setItem("id.theme","paper")}if(o)L.removeItem("it.theme")}catch(e){}if(!t)t=window.matchMedia&&matchMedia("(prefers-color-scheme: light)").matches?"paper":"terminal";d.dataset.theme=t})();\n' \
    'function idSys(){try{return matchMedia("(prefers-color-scheme: light)").matches?"paper":"terminal"}catch(e){return"terminal"}}\n' \
    'function idPdf(t){var a=document.querySelectorAll("[data-theme-asset]");for(var i=0;i<a.length;i++){var h=t==="paper"?a[i].getAttribute("data-paper"):a[i].getAttribute("data-term");if(h)a[i].setAttribute("href",h)}}\n' \
    'function idSet(t,save){document.documentElement.dataset.theme=t;idPdf(t);if(save){try{if(t===idSys())localStorage.removeItem("id.theme");else localStorage.setItem("id.theme",t)}catch(e){}}}\n' \
    'function idTheme(){idSet(document.documentElement.dataset.theme==="paper"?"terminal":"paper",true)}\n' \
    'document.addEventListener("DOMContentLoaded",function(){idPdf(document.documentElement.dataset.theme);try{var mq=matchMedia("(prefers-color-scheme: light)"),f=function(){var s=null;try{s=localStorage.getItem("id.theme")}catch(e){}if(s!=="paper"&&s!=="terminal")idSet(idSys(),false)};mq.addEventListener?mq.addEventListener("change",f):mq.addListener(f)}catch(e){}});' \
    + '<'+'/script>'

def mag_html(iss, rendered, pages=None, fit=None, viewer=0):
    """fit: per-sheet leading factors from _fit() (print only); viewer: page count, adds the left-to-right page viewer (screen only)."""
    page = iss["mag"]; pages = pages or {}; fit = fit or {}
    pg = lambda k: str(pages.get(k) or "··")
    R = lambda p: B.rel(page, p)
    arts = ordered(iss)
    short, mid, full = reading_paths(iss)
    lr = by_section(iss, "long-read"); oc = by_section(iss, "one-chart"); pv = by_section(iss, "podium-vs-print")
    top = f"WEEK {iss['week']} · {iss['dates'].upper()} · PUBLISHED {iss['pub']:%d %b %Y, %H:%M} {B.tzlabel(iss['pub'])}".replace('"', "")
    o = [f'''<!doctype html><html lang="en-GB" data-theme="terminal"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Inside Desk magazine · {e(iss["label"])} · {e(iss["title"])}</title><meta name="description" content="{e(iss["standfirst"])}">
<link rel="canonical" href="{e(B.BASE + page)}"><meta property="og:title" content="{e(iss["title"])}"><meta property="og:image" content="{e(B.BASE + iss["og"])}"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{R("insidedesk/assets/favicon.svg")}" type="image/svg+xml">
{MAG_BOOT}
<link rel="stylesheet" href="{R("insidedesk/assets/weekly-mag.css")}"><style>@page :left{{@top-right{{content:"{top}"}}}}@page :right{{@top-left{{content:"{top}"}}}}{"".join(f"#{k}{{--k:{v}}}" for k, v in sorted(fit.items()))}</style></head><body>
<div class="topbar"><a class="nm" href="{R(B.HOME)}">Inside Desk</a><span class="mt">Magazine · {e(iss["label"])} · {e(iss["dates"])} · published {e(stamp_txt(iss))}</span>
<a class="b" href="#contents">Contents</a><a class="b" href="{R(iss["path"])}">Website</a>{pdf_link(page, iss, "b", "PDF")}
<button class="theme-btn" type="button" onclick="idTheme()" aria-label="Switch between the dark terminal and the light paper theme"><span class="t-paper">Paper</span><span class="t-term">Terminal</span></button></div>''']
    if viewer: o.append(viewer_block(page, iss, viewer))
    lines = [(a["slug"], SECTION[a["section"]], a) for a in (lr + oc + pv)]
    o.append(f'''<section class="sheet cover"><div class="mast"><div class="logo">Inside Desk<i></i></div><div class="tl">The week, counted.<small>The Sunday magazine · Always free</small></div></div>
<div class="meta"><span>{e(iss["label"])} · {e(iss["dates"])}</span><span>Published {e(stamp_txt(iss))}</span></div>
<h1>{e(iss["title"])}</h1><p class="sf">{e(iss["standfirst"])}</p><div class="lines">''')
    for k, lab, a in lines:
        o.append(f'<div><span class="pg">{e(lab).upper()} · P. {pg(k)}</span><b>{e(a["title"])}</b>{e(a["pull"])}</div>')
    o.append('</div><div class="ladder">' + "".join(f'<div><b>{e(x["n"])}</b><span>{e(x["text"])}</span></div>' for x in iss["seven"])
             + '<div><b>11</b><span>desks in four rooms, every piece in full inside</span></div></div></section>')
    # contents
    o.append(f'<section class="sheet" id="contents"><div class="toc"><div><div class="kick">{e(iss["label"])} · Contents</div><h2>In this issue</h2><ol>')
    toc = []   # in page order once the page numbers are known, so the contents read front to back like a paper's
    for a in arts:
        s = SECTION.get(a["section"]) or f'{iss["rooms"][a["room"]][0]} · {a["kicker"]}'
        toc.append((pages.get(a["slug"]) or 0, f'<li><span class="p">{pg(a["slug"])}</span><span><span class="s">{e(s)}</span><br><a class="t" href="#{a["slug"]}">{e(a["title"])}</a></span></li>'))
    for k, s, t in (("exchange", "The Exchange Rate", "Official phrases, at today's rate"), ("scorecard", "The Scorecard", "What we said, what happened"),
                    ("footnote", "Footnote of the Week", "One clause, a whole trend"), ("sequence", "The Sunday Sequence", "Next week in dates"), ("close", "Before you close the tab", "The weekly close")):
        toc.append((pages.get(k) or 0, f'<li><span class="p">{pg(k)}</span><span><span class="s">{e(s)}</span><br><a class="t" href="#{k}">{e(t)}</a></span></li>'))
    o.extend(h for _, h in (sorted(toc, key=lambda x: x[0]) if all(p for p, _ in toc) else toc))
    note = iss.get("note")
    o.append(f'''</ol></div><div>{f'<div class="kick">To our readers</div><p class="note"><b>{e(note["title"])}.</b> {e(str(note["text"]).split(chr(10)+chr(10))[0])}</p>' if note else ""}
<div class="kick">How to read it</div><div class="paths3"><div><b>{short} MINUTES</b> · Seven Numbers (below), the Week in One Chart (p. {pg(oc[0]["slug"]) if oc else "··"}) and the close (p. {pg("close")})</div>
<div><b>{mid} MINUTES</b> · Add the Long Read (p. {pg(lr[0]["slug"]) if lr else "··"}) and Podium vs Print (p. {pg(pv[0]["slug"]) if pv else "··"})</div><div><b>{full} MINUTES</b> · The whole issue, all eleven desks</div></div>
<div class="kick">Seven Numbers</div><table class="t"><tr><th>Number</th><th>What it counted</th></tr>''')
    for x in iss["seven"]:
        o.append(f'<tr><td class="n">{e(x["n"])}</td><td>{e(x["text"])}<br><span class="inv">{" · ".join(e(s["publisher"]) for s in x["sources"])}</span></td></tr>')
    o.append("</table></div></div></section>")
    seen = set()
    def article(a):
        pid = "m-" + a["slug"]
        band = ""
        if a.get("room") and a["room"] not in seen:
            seen.add(a["room"]); name, sub, _ = iss["rooms"][a["room"]]
            band = f'<div class="band"><b>{e(name)}</b><i>{e(sub)}</i></div>'
        body = md(pid, a["body"], page, rendered, mag=True)
        if a.get("pull"):
            ps = [m.end() for m in re.finditer(r"</p>", body)]
            if len(ps) > 3:
                at = ps[max(1, len(ps) * 2 // 5)]
                body = body[:at] + f'<blockquote class="pq">{e(a["pull"])}</blockquote>' + body[at:]
        pvb = ""
        if a["section"] == "podium-vs-print":
            p, q = a["podium"], a["print"]
            pvb = f'<div class="mpvp"><div><b>Podium</b><p>“{e(p["quote"])}”</p><small>{e(p["who"])}, {e(p["when"])}</small></div><div><b>Print</b><p class="fig">{e(q["figure"])}</p><p>{e(q["line"])}</p></div></div>'
        verdict = f'<p class="mverdict"><b>Verdict</b> {e(a["verdict"])}</p>' if a.get("verdict") else ""
        srcs = "".join(f'<li id="{pid}-s{s["n"]}">{e(s["publisher"])}, “{e(s["title"])}”, {e(s["date"])}. <a href="{e(s["url"])}">{e(s["url"])}</a></li>' for s in a["sources"])
        kick = f'{SECTION[a["section"]]} · {a["desk_name"]}' if a["section"] in SECTION else f'{a.get("room_name", "")} · {a["kicker"]}'
        return (f'<article class="sheet art" id="{a["slug"]}"><header class="ahead">{band}<div class="kick">{e(kick)}</div><h1>{e(a["title"])}</h1><p class="dek">{e(a["dek"])}</p>'
                f'<div class="by">Inside Desk · {e(iss["label"])} · {a["minutes"]} min read</div>{pvb}</header><div class="body">{body}{verdict}</div>'
                f'<div class="srcs"><h4>Sources</h4><ol>{srcs}</ol></div></article>')
    for a in lr + oc + pv: o.append(article(a))
    o.append(f'<section class="sheet flow" id="exchange"><div class="shead"><div class="kick">The Exchange Rate</div><h2 class="page-h">Official phrases, at today\'s rate</h2><p class="lede">The quotes are real and sourced. The conversions are the desk\'s reading.</p></div><table class="t"><tr><th>They said</th><th>In plain words</th><th>Who</th></tr>'
             + "".join(f'<tr><td><i>{e(x["said"])}</i></td><td>{e(x["plain"])}</td><td>{e(x["who"])}<br><span class="inv">{" · ".join(e(s["publisher"]) + ", " + e(s["date"]) for s in x["sources"])}</span></td></tr>' for x in iss["exchange"]) + "</table></section>")
    for r in ROOM_ORDER:
        for a in room_arts(iss, r): o.append(article(a))
    def srcblock(srcs):
        uniq = []
        for s in srcs:
            if s["url"] not in [u["url"] for u in uniq]: uniq.append(s)
        return '<div class="srcs"><h4>Sources</h4><ol>' + "".join(f'<li>{e(s["publisher"])}, “{e(s["title"])}”, {e(s["date"])}. <a href="{e(s["url"])}">{e(s["url"])}</a></li>' for s in uniq) + "</ol></div>"
    o.append('<section class="sheet" id="scorecard"><div class="shead"><div class="kick">The Scorecard</div><h2 class="page-h">What we said, what happened</h2><p class="lede">Grades: Right · Right, but cheap · Framed, not forecast · Wrong, fixed. We grade ourselves first.</p></div><table class="t"><tr><th>When</th><th>We said</th><th>What happened</th><th>Grade</th></tr>'
             + "".join(f'<tr><td class="grade">{e(x["when"])}</td><td>{e(x["said"])}</td><td>{e(x["happened"])}</td><td><span class="grade">{e(x["grade"])}</span><br><span class="inv">{e(x["note"])}</span></td></tr>' for x in iss["scorecard"])
             + "</table>" + srcblock([s for x in iss["scorecard"] for s in x["sources"]]) + "</section>")
    f = iss["footnote"]
    o.append(f'<section class="sheet flow foot" id="footnote"><div class="shead"><div class="kick">Footnote of the Week</div><h2 class="page-h">One clause, a whole trend</h2></div><blockquote>“{e(f["quote"])}”</blockquote><p class="lede" style="margin-top:12px">{e(f["where"])}.</p><p class="note">{e(f["note"])}</p>{srcblock(f["sources"])}</section>')
    o.append('<section class="sheet" id="sequence"><div class="two"><div><div class="shead"><div class="kick">The Sunday Sequence</div><h2 class="page-h">Next week in dates</h2><p class="lede">What is scheduled, never what will happen. Polls are polls.</p></div><table class="t">'
             + "".join(f'<tr><td class="grade" style="white-space:nowrap">{e(x["when"])}</td><td>{e(x["what"])}</td></tr>' for x in iss["sequence"]) + "</table>"
             + srcblock([s for x in iss["sequence"] for s in x["sources"]])
             + '</div><div class="quizp" id="quiz"><div class="shead"><div class="kick">The Count Quiz</div><h2 class="page-h">Five questions on the week</h2><p class="lede">Every answer is somewhere in this issue.</p></div><ol>'
             + "".join(f'<li>{e(q["q"])}<div class="o">' + " · ".join(f"({chr(97 + i)}) {e(x)}" for i, x in enumerate(q["options"])) + "</div></li>" for q in iss["quiz"])
             + '</ol><div class="ans">Answers: ' + " · ".join(f'{i + 1}. {e(q["answer"])}' for i, q in enumerate(iss["quiz"])) + "</div></div></div></section>")
    c = iss["closing"]
    para = lambda t: re.sub(r"\[(\d+)\]", lambda m: f"<sup>{m.group(1)}</sup>", e(t))
    o.append(f'<section class="sheet closing" id="close"><div class="shead"><div class="band"><b>Before you close the tab</b><i>The weekly close</i></div></div><p class="comment">{e(c["comment"])}</p><div class="c5">'
             f'<div class="wide"><h4>The week in one sentence</h4><p>{e(iss["sentence"])}</p></div>'
             f'<div><h4>One thing you can do this week</h4><p>{para(c["habit"]["text"])} <i>{e(c["habit"].get("note", ""))}</i></p></div>'
             f'<div><h4>What went right this week</h4><p>{para(c["went_right"]["text"])}</p></div>'
             f'<div><h4>In euros at home</h4><p>{para(c["euros"]["text"])} <i>{e(c["euros"].get("note", ""))}</i></p></div>'
             f'<div><h4>Small words · {e(c["small_words"]["term"])}</h4><p>{para(c["small_words"]["text"])}</p></div></div>'
             '<div class="srcs"><h4>Sources for the close</h4><ol>' + "".join(f'<li>{e(s["publisher"])}, “{e(s["title"])}”, {e(s["date"])}. <a href="{e(s["url"])}">{e(s["url"])}</a></li>' for s in c["sources"]) + "</ol></div></section>")
    o.append(f'''<section class="sheet flow colo" id="colo"><div class="shead"><div class="kick">About this issue</div><h2 class="page-h">Method, licences and the small print</h2></div>
<h3>How we count</h3><p>Every figure carries a source number that points to the list at the end of its article. Our own sums are labelled desk arithmetic. Expectations are reported as polls, with who was asked; nothing here is a forecast of ours. Nothing here is investment advice. Commentary for information only; not investment, legal, tax, medical or political advice.</p>
<h3>Charts</h3><p>Every chart is drawn by Inside Desk from openly licensed or public-domain data; the source and licence sit under each chart, and the data can be downloaded as CSV from the website edition. On screen, charts follow your terminal or paper theme.</p>
<h3>Published</h3><p>{e(iss["label"])}, {e(iss["dates"])}. Published {e(stamp_txt(iss))}. Web edition: {e(iss["url"])}</p>
<h3>Free, for good</h3><p>Inside Desk has no paywall, no ads and no trackers. It is funded by readers who choose to support it: {e(B.BASE)}insidedesk/support.html. Imprint: {e(B.BASE)}insidedesk/imprint.html · Terms: {e(B.BASE)}insidedesk/legal.html · Privacy: {e(B.BASE)}privacy.html</p></section>''')
    o.append("</body></html>")
    return "".join(o)

def viewer_block(page, iss, n):
    """The printed edition page by page, left to right like a newspaper (screen only; hidden in print).
    Wide screens: the cover alone, then spreads 2-3, 4-5 ... (even pages left, odd pages right). Phones: one page at a time.
    Page images come from both PDFs (pages/pNN.jpg light, pNN-dark.jpg dark) and follow the reader's theme."""
    R = lambda p: B.rel(page, p)
    figs = "".join(f'<figure class="ev-pg" data-p="{i}"{"" if i == 1 else " hidden"}><img class="ev-l" src="{R(iss["cover_light"] if i == 1 else iss["dir"] + f"/pages/p{i:02d}.jpg")}" width="827" height="1169" loading="lazy" alt="Page {i} of the printed edition">'
                   f'<img class="ev-d" src="{R(iss["dir"] + f"/pages/p{i:02d}-dark.jpg")}" width="827" height="1169" loading="lazy" alt="Page {i} of the printed edition"></figure>' for i in range(1, n + 1))
    opts = "".join(f'<option value="{i}">Page {i}</option>' for i in range(1, n + 1))
    js = ('(function(){var v=document.getElementById("paper");if(!v)return;var n=+v.getAttribute("data-n"),ps=v.querySelectorAll(".ev-pg"),at=v.querySelector(".ev-at"),go=v.querySelector(".ev-go"),S=[],i=0;'
          'function wide(){return window.matchMedia&&matchMedia("(min-width: 900px)").matches}'
          'function spreads(){var s=[],p;if(!wide()){for(p=1;p<=n;p++)s.push([p]);return s}s.push([1]);for(p=2;p<=n;p+=2)s.push(p+1<=n?[p,p+1]:[p]);return s}'
          'function find(p){for(var k=0;k<S.length;k++)if(S[k].indexOf(p)>=0)return k;return 0}'
          'function warm(k){if(k<0||k>=S.length)return;for(var j=0;j<S[k].length;j++){var im=ps[S[k][j]-1].querySelectorAll("img");for(var q=0;q<im.length;q++)im[q].loading="eager"}}'
          'function show(k,keep){S=spreads();i=Math.max(0,Math.min(S.length-1,k));var on=S[i];for(var j=0;j<ps.length;j++){var x=on.indexOf(j+1);ps[j].hidden=x<0;ps[j].className="ev-pg"+(on.length==2?(x==0?" ev-v":" ev-r"):" ev-1")}'
          'at.textContent=(on.length==2?"Pages "+on[0]+"-"+on[1]:"Page "+on[0])+" of "+n;go.value=on[0];warm(i+1);warm(i-1);if(!keep)try{history.replaceState(null,"","#p"+on[0])}catch(e){}}'
          'function turn(d){show(i+d)}'
          'v.querySelector(".ev-prev").onclick=function(){turn(-1)};v.querySelector(".ev-next").onclick=function(){turn(1)};go.onchange=function(){S=spreads();show(find(+go.value))};'
          'v.querySelector(".ev-stage").addEventListener("click",function(ev){if(ev.target.closest("a"))return;var r=this.getBoundingClientRect();turn(ev.clientX<r.left+r.width/2?-1:1)});'
          'document.addEventListener("keydown",function(ev){var t=ev.target.tagName;if(t==="INPUT"||t==="SELECT"||t==="TEXTAREA")return;if(ev.key==="ArrowLeft"){turn(-1)}else if(ev.key==="ArrowRight"){turn(1)}});'
          'var x0=null,y0=0;v.addEventListener("touchstart",function(ev){x0=ev.touches[0].clientX;y0=ev.touches[0].clientY},{passive:true});'
          'v.addEventListener("touchend",function(ev){if(x0===null)return;var dx=ev.changedTouches[0].clientX-x0,dy=ev.changedTouches[0].clientY-y0;x0=null;if(Math.abs(dx)>40&&Math.abs(dx)>Math.abs(dy))turn(dx<0?1:-1)},{passive:true});'
          'var t0;window.addEventListener("resize",function(){clearTimeout(t0);t0=setTimeout(function(){var c=S[i]?S[i][0]:1;S=spreads();show(find(c),true)},120)});'
          'var h=/^#p(\\d+)$/.exec(location.hash);S=spreads();show(h?find(+h[1]):0,true)})();')
    return (f'<section class="ev" id="paper" data-n="{n}" aria-label="The printed edition, page by page"><div class="ev-bar">'
            f'<button class="ev-prev" type="button" aria-label="Previous page">&#8249;</button><span class="ev-at" aria-live="polite">Page 1 of {n}</span>'
            f'<select class="ev-go" aria-label="Go to page">{opts}</select><button class="ev-next" type="button" aria-label="Next page">&#8250;</button>'
            f'<a class="ev-txt" href="#contents">Text edition</a></div><div class="ev-stage">{figs}</div>'
            f'<p class="ev-hint">Turn the page with the arrows, the arrow keys or a swipe. Every piece follows below in full as the text edition.</p></section>'
            f'<script>{js}' + '<' + '/script>')

FIT_STEPS = (0.95, 1.0, 1.06, 1.12)    # leading factors tried per sheet: tighter first (saves a page), then feathered (fills a page)

def _ink_gaps(pdf):
    """Per page, the share (%) of the type block left empty at the bottom (no ink above the page background)."""
    work = tempfile.mkdtemp(prefix="wkg-")
    try:
        subprocess.run(["pdftoppm", "-r", "20", "-gray", pdf, os.path.join(work, "g")], check=True)
        out = []
        for f in sorted(glob.glob(os.path.join(work, "g-*.pgm"))):
            raw = open(f, "rb").read()
            m = re.match(rb"P5\s+(\d+)\s+(\d+)\s+(\d+)\s", raw)
            w, h = int(m.group(1)), int(m.group(2)); px = raw[m.end():]
            bg = px[3 * w + w // 2]; top, bot = int(h * .06), int(h * .93); last = top
            for y in range(bot, top, -1):
                row = px[y * w + int(w * .06): y * w + int(w * .94)]
                if any(abs(c - bg) > 20 for c in row): last = y; break
            out.append(round(100 * (bot - last) / (bot - top)))
        return out
    finally:
        shutil.rmtree(work, ignore_errors=True)

def _sheet_order(iss):
    lr = by_section(iss, "long-read"); oc = by_section(iss, "one-chart"); pv = by_section(iss, "podium-vs-print")
    return (["contents"] + [a["slug"] for a in lr + oc + pv] + ["exchange"] + [a["slug"] for r in ROOM_ORDER for a in room_arts(iss, r)]
            + ["scorecard", "footnote", "sequence", "close", "colo"])

def _fit(iss, rendered, mag, pages):
    """Vertical justification, the way a newspaper sets a page: where a page ends more than 12% empty because the next
    headline (with the start of its story) did not fit, the sheet that ends on that page is set a little tighter (so the
    next story moves up) or a little looser (so it fills its page). Every trial is printed and kept only if it closes the
    gap without opening a new one or adding a page. Content is never cut or changed."""
    work = tempfile.mkdtemp(prefix="wkf-"); tmp = os.path.join(work, "fit.pdf"); order = _sheet_order(iss)
    def trial(f):
        B.write(iss["mag"], mag_html(iss, rendered, pages, f)); _print_pdf(mag, tmp)
        st, n = _find_pages(tmp, iss); st["contents"] = 2
        return _ink_gaps(tmp), st, n
    try:
        fit = {}; gaps, st, n = trial(fit); tries = 1; done = set()
        if gaps[n - 1] > 25:   # a mostly empty last page: try the whole issue a touch tighter, one page shorter
            f = {k: FIT_STEPS[0] for k in order}; g2, s2, n2 = trial(f); tries += 1
            if n2 < n: fit, gaps, st, n = f, g2, s2, n2
        while tries < 16:
            bad = [p for p in range(1, n - 1) if gaps[p] > 12 and p not in done]
            if not bad: break
            p = bad[0]; done.add(p)
            cand = [k for k in order if (st.get(k) or 99) <= p + 1]
            if not cand: continue
            k = cand[-1]
            opts = [{k: s} for s in FIT_STEPS if fit.get(k) != s] + [{c: v for c in cand[-m:]} for v in (FIT_STEPS[0], FIT_STEPS[2]) for m in (2, 3) if len(cand) >= m]
            best = None
            for o in opts:
                f = dict(fit); f.update(o)
                g2, s2, n2 = trial(f); s2["contents"] = 2; tries += 1
                if os.environ.get("WK_FIT_DEBUG"): print("    fit try p.", p + 1, o, n2, g2)
                if n2 <= n and g2[p] <= gaps[p] - 3 and all(g2[q] <= max(12, gaps[q]) for q in range(1, min(p, n2))) and (best is None or g2[p] < best[1][p]):
                    best = (f, g2, s2, n2)
                    if g2[p] <= 12: break
            if best: fit, gaps, st, n = best
        if gaps[n - 1] > 25:   # the last page: feather the back sections that share it
            tail = [k for k in order if (st.get(k) or 0) == n] or order[-1:]
            for step in FIT_STEPS[2:]:
                f = dict(fit); f.update({k: step for k in tail})
                g2, s2, n2 = trial(f); tries += 1
                if n2 == n and g2[n - 1] < gaps[n - 1]: fit, gaps = f, g2
        print("  weekly", iss["key"], f"fitted in {tries} prints:", fit or "no adjustments", "| empty bottoms %:", gaps)
        return fit
    finally:
        shutil.rmtree(work, ignore_errors=True)

class _Heads(html.parser.HTMLParser):
    """Each headline group (.ahead / .shead) with its heading text and the first words that follow it."""
    def __init__(self):
        super().__init__(); self.stack = []; self.cur = None; self.out = []; self.want = None; self.inh = 0
    def handle_starttag(self, tag, attrs):
        c = dict(attrs).get("class") or ""
        if tag in ("script", "style", "th"): self.stack.append((tag, "skip")); return
        if self.cur is None and c.split()[:1] and c.split()[0] in ("ahead", "shead"):
            self.cur = {"head": "", "band": "", "after": ""}; self.stack.append((tag, "group")); return
        self.stack.append((tag, "h" if self.cur is not None and tag in ("h1", "h2") else "b" if self.cur is not None and tag == "b" else ""))
    def handle_endtag(self, tag):
        while self.stack:
            t, k = self.stack.pop()
            if k == "group":
                if not self.cur["head"].strip(): self.cur["head"] = self.cur["band"]
                self.want = self.cur; self.out.append(self.cur); self.cur = None
            if t == tag: break
    def handle_data(self, d):
        if any(k == "skip" for _, k in self.stack): return
        if self.cur is not None and any(k == "h" for _, k in self.stack): self.cur["head"] += d
        elif self.cur is not None and any(k == "b" for _, k in self.stack): self.cur["band"] += d
        elif self.cur is None and self.want is not None and d.strip():
            self.want["after"] += d
            if len(re.sub(r"[\W_]+", "", self.want["after"])) > 40: self.want = None

def _stranded(pdf, mag):
    """Headlines never stranded: each heading must sit on the same page as the first words of what follows it."""
    p = _Heads(); p.feed(open(mag, encoding="utf-8").read())
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout).group(1))
    pg = [re.sub(r"[\W_]+", "", subprocess.run(["pdftotext", "-f", str(i), "-l", str(i), pdf, "-"], capture_output=True, text=True).stdout).lower() for i in range(1, n + 1)]
    bad = []
    for g in p.out:
        h = re.sub(r"[\W_]+", "", html.unescape(g["head"])).lower()[:36]; a = re.sub(r"[\W_]+", "", html.unescape(g["after"])).lower()[2:24]
        if not h or not a: continue
        a2 = re.sub(r"[\W_]+", "", html.unescape(g["after"])).lower()[:12]
        hp = [i for i in range(2, n) if h in pg[i]]
        if not hp or not (a in pg[hp[0]] or a2 in pg[hp[0]]):
            ap = [i + 1 for i in range(2, n) if a in pg[i] or a2 in pg[i]]
            bad.append(f'{g["head"].strip()[:50]} (head p.{hp[0] + 1 if hp else "?"}, text p.{ap[:3] or "?"})')
    return bad, len(p.out)

def _page_images(pdf, d, suffix):
    pgd = os.path.join(d, "pages"); os.makedirs(pgd, exist_ok=True)
    for f in glob.glob(os.path.join(pgd, f"p[0-9][0-9]{suffix}.jpg")): os.unlink(f)
    work = tempfile.mkdtemp(prefix="wki-")
    try:
        subprocess.run(["pdftoppm", "-r", "100", "-jpeg", "-jpegopt", "quality=74,progressive=y", pdf, os.path.join(work, "p")], check=True)
        for f in glob.glob(os.path.join(work, "p-*.jpg")):
            shutil.move(f, os.path.join(pgd, f"p{int(re.search(r'-(\d+)[.]jpg$', f).group(1)):02d}{suffix}.jpg"))
    finally:
        shutil.rmtree(work, ignore_errors=True)

def _chrome():
    return shutil.which("google-chrome") or shutil.which("chromium") or shutil.which("chromium-browser")

def _print_pdf(html_path, pdf_path):
    chrome = _chrome()
    if not chrome: raise SystemExit("  ! weekly: no Chrome for the PDF (export PATH=/workspace/chs/bin:$PATH)")
    work = tempfile.mkdtemp(prefix="wk-")
    try:
        B.proc.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--allow-file-access-from-files", f"--user-data-dir={os.path.join(work, 'profile')}",
                    "--virtual-time-budget=8000", "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}", "file://" + html_path], timeout=240)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    if not os.path.exists(pdf_path): raise SystemExit("  ! weekly: Chrome wrote no PDF for " + html_path)

def _dark_pdf(mag, pdf_dark, dcss):
    """The dark twin of the print PDF: the same magazine page, printed with the terminal palette (tools/weekly-pdf-dark.css).
    A PDF cannot switch theme, so the site links the light PDF (original URL) or this one, matching the reader's theme."""
    src = open(mag, encoding="utf-8").read()
    assert '<html lang="en-GB" data-theme="terminal">' in src and "</head>" in src
    tmp = os.path.join(os.path.dirname(mag), "_dark-print.html")
    try:
        open(tmp, "w", encoding="utf-8").write(src.replace('<html lang="en-GB" data-theme="terminal">', '<html lang="en-GB" data-theme="terminal" data-pdf="dark">', 1).replace("</head>", "<style>" + dcss + "</style></head>", 1))
        _print_pdf(tmp, pdf_dark)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def _light_cover(iss, mag):
    """cover-light.png: page 1 of the magazine printed with the cover in the light paper palette (tools/weekly-cover-light.css)."""
    out = os.path.join(B.ROOT, iss["cover_light"])
    lcss = open(os.path.join(B.DESK, "tools", "weekly-cover-light.css"), encoding="utf-8").read()
    src = open(mag, encoding="utf-8").read()
    tmp_html = os.path.join(os.path.dirname(mag), "_light-cover.html")
    tmp_pdf = os.path.join(tempfile.mkdtemp(prefix="wkl-"), "cover.pdf")
    try:
        open(tmp_html, "w", encoding="utf-8").write(src.replace("</head>", "<style>" + lcss + "</style></head>", 1))
        _print_pdf(tmp_html, tmp_pdf)
        subprocess.run(["pdftoppm", "-f", "1", "-l", "1", "-png", "-singlefile", "-scale-to", "1188", tmp_pdf, out[:-4]], check=True)
    finally:
        if os.path.exists(tmp_html): os.unlink(tmp_html)
        shutil.rmtree(os.path.dirname(tmp_pdf), ignore_errors=True)

def _find_pages(pdf, iss):
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout).group(1))
    txt = []
    for p in range(1, n + 1):
        t = subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), pdf, "-"], capture_output=True, text=True).stdout
        txt.append(re.sub(r"[\W_]+", "", t).lower())
    keys = {a["slug"]: a["title"] for a in iss["arts"]}
    keys.update({"exchange": "Official phrases, at today", "scorecard": "What we said, what happened", "footnote": "One clause, a whole trend", "sequence": "Next week in dates", "close": "The weekly close", "colo": "Method, licences and the small print"})
    out = {}
    for k, t in keys.items():
        needle = re.sub(r"[\W_]+", "", t).lower()[:24]
        out[k] = next((p + 1 for p in range(2, n) if needle in txt[p]), None)
    return out, n

def render_magazine(iss, rendered, no_png=False):
    """Two passes: print once to find page numbers, then print the numbered magazine. Locked by render.sha256:
    an unchanged issue keeps its magazine, PDF and cover exactly as published."""
    d = os.path.join(B.ROOT, iss["dir"]); os.makedirs(d, exist_ok=True)
    mag = os.path.join(B.ROOT, iss["mag"]); pdf = os.path.join(d, iss["pdf"]); lock = os.path.join(d, "render.sha256"); cover = os.path.join(B.ROOT, iss["cover"])
    first = mag_html(iss, rendered)
    css = open(os.path.join(B.DESK, "assets", "weekly-mag.css"), encoding="utf-8").read()
    css = re.sub(r"\n*/[*] screen-(?:cover|only):start.*?screen-(?:cover|only):end [*]/", "", css, flags=re.S)   # screen-only rules never invalidate a published render
    dcss = open(os.path.join(B.DESK, "tools", "weekly-pdf-dark.css"), encoding="utf-8").read()
    pdf_dark = os.path.join(d, iss["pdf_dark"])
    key = hashlib.sha256((first + css + dcss).encode()).hexdigest()
    if os.path.exists(lock) and open(lock).read().strip() == key and all(os.path.exists(x) for x in (mag, pdf, pdf_dark, cover, os.path.join(d, "pages", "p01.jpg"), os.path.join(d, "pages", "p01-dark.jpg"))):
        print("  weekly", iss["key"], "magazine + PDF locked (unchanged)")
        if not os.path.exists(os.path.join(B.ROOT, iss["cover_light"])) and not no_png:
            _light_cover(iss, mag); print("  weekly", iss["key"], "light cover rendered")
        return
    if no_png:
        if not os.path.exists(mag): B.write(iss["mag"], first)
        print("  weekly", iss["key"], "--no-png: magazine/PDF not rendered"); return
    B.write(iss["mag"], first)
    tmp = os.path.join(tempfile.mkdtemp(prefix="wkp-"), "pass1.pdf")
    _print_pdf(mag, tmp)
    pages, n1 = _find_pages(tmp, iss)
    missing = [k for k, v in pages.items() if not v]
    if missing: print("  ! weekly: no page found for", missing)
    fit = _fit(iss, rendered, mag, pages)
    B.write(iss["mag"], mag_html(iss, rendered, pages, fit)); _print_pdf(mag, tmp)
    pages, n1 = _find_pages(tmp, iss)                      # page numbers after fitting
    B.write(iss["mag"], mag_html(iss, rendered, pages, fit))
    _print_pdf(mag, pdf)
    pages2, n2 = _find_pages(pdf, iss)
    if pages2 != pages: print("  ! weekly: page numbers shifted in pass 2:", {k: (pages.get(k), v) for k, v in pages2.items() if pages.get(k) != v})
    B.write(iss["mag"], mag_html(iss, rendered, pages, fit, viewer=n2))   # the page viewer is screen-only: print output is unchanged
    _dark_pdf(mag, pdf_dark, dcss)
    n3 = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", pdf_dark], capture_output=True, text=True).stdout).group(1))
    if n3 != n2: raise SystemExit(f"  ! weekly: dark PDF has {n3} pages, light PDF {n2}")
    for f, lab in ((pdf, "light"), (pdf_dark, "dark")):
        bad, ng = _stranded(f, mag)
        if bad: raise SystemExit(f"  ! weekly: {lab} PDF strands a headline away from its story: " + "; ".join(bad))
    print("  weekly", iss["key"], f"headline check: {ng} heads, none stranded (light + dark)")
    gaps = _ink_gaps(pdf)
    loose = [i + 1 for i, g in enumerate(gaps[1:-1], 1) if g > 15]
    if loose: print("  ! weekly: pages ending more than 15% empty:", {p: gaps[p - 1] for p in loose})
    _page_images(pdf, d, ""); _page_images(pdf_dark, d, "-dark")
    subprocess.run(["pdftoppm", "-f", "1", "-l", "1", "-png", "-singlefile", "-scale-to", "1188", pdf, cover[:-4]], check=True)
    _light_cover(iss, mag)
    open(lock, "w").write(key + "\n")
    print("  weekly", iss["key"], f"magazine + PDF rendered: {n2} pages, {os.path.getsize(pdf) // 1024} KB")

def render_og(iss, rendered, no_png=False):
    og = os.path.join(B.ROOT, iss["og"])
    if no_png or os.path.exists(og): return
    oc = by_section(iss, "one-chart")
    svg = rendered[oc[0]["charts"][0]][1] if oc and oc[0]["charts"] else None
    B.chrome_shot(B.og_card(iss["title"], f'Inside Desk · {iss["label"]} · {iss["dates"]}', iss["standfirst"][:150].rsplit(" ", 1)[0] + "…", svg), og, 1200, 630)

def write_all(issues, rendered, no_png=False):
    for iss in issues:
        render_magazine(iss, rendered, no_png)
        render_og(iss, rendered, no_png)
        B.write(iss["path"], issue_page(iss, rendered, issues))
        for a in iss["arts"]:
            B.write(a["path"], piece_page(iss, a, rendered))
        print("  weekly", iss["dir"], f'{len(iss["arts"])} pieces')

# ----------------------------------------------------------------- CLI: new / stamp
SKELETON = """year: {year}
week: {week}
dates: "DATES (e.g. 14-20 December 2026)"
published: PUBLISHED_AT
title: ISSUE HEADLINE
standfirst: "Two sentences: what the week did, and what is inside."
sentence: "The week in one line a non-expert could repeat at dinner."
pieces: []
seven: []
rooms:
  money: [Money Room, "Markets, money and the committees", [markets, money]]
  map: [Map Room, "Geo-economics, security and politics", [geoecon, security, politics]]
  engine: [Engine Room, "Tech, energy and climate", [tech, energy, climate]]
  living: [Living Room, "Health, the Annex and the Ordinary Ledger", [health, psych, ordinary]]
exchange: []
scorecard: []
footnote: {{quote: "", where: "", note: "", sources: []}}
quiz: []
sequence: []
closing:
  comment: "Closing comment: plain, positive, optimistic."
  habit: {{text: "One small, calm, practical habit for the week.", note: "A habit, not advice."}}
  went_right: {{text: "One sourced piece of genuinely good news from data [1]."}}
  euros: {{text: "What the week means for a household's month, from sourced figures [2]."}}
  small_words: {{term: "A term used in this issue", text: "Two or three plain sentences."}}
  sources: []
"""
PLACEHOLDERS = {("title",): "ISSUE HEADLINE", ("standfirst",): "Two sentences: what the week did, and what is inside.",
                ("sentence",): "The week in one line a non-expert could repeat at dinner.", ("dates",): "DATES (e.g. 14-20 December 2026)",
                ("closing", "comment"): "Closing comment: plain, positive, optimistic.",
                ("closing", "habit", "text"): "One small, calm, practical habit for the week.",
                ("closing", "went_right", "text"): "One sourced piece of genuinely good news from data [1].",
                ("closing", "euros", "text"): "What the week means for a household's month, from sourced figures [2].",
                ("closing", "small_words", "term"): "A term used in this issue", ("closing", "small_words", "text"): "Two or three plain sentences."}

def cli(argv):
    import sys
    here = os.path.dirname(os.path.abspath(__file__)); root = os.path.join(here, "..", "content", "weekly")
    tz = __import__("zoneinfo").ZoneInfo("Europe/Berlin")
    if len(argv) >= 2 and argv[0] == "new":
        key = argv[1]; m = re.fullmatch(r"(\d{4})-w(\d{2})", key)
        if not m: raise SystemExit("usage: weekly.py new YYYY-wNN")
        d = os.path.join(root, key)
        if os.path.exists(d): raise SystemExit(f"{d} exists")
        os.makedirs(d); open(os.path.join(d, "issue.yaml"), "w", encoding="utf-8").write(SKELETON.format(year=m.group(1), week=int(m.group(2))))
        print("created", d, " - write the pieces (see insidedesk/WEEKLY.md), then stamp at release")
    elif len(argv) >= 2 and argv[0] == "stamp":
        yf = os.path.join(root, argv[1], "issue.yaml"); t = open(yf, encoding="utf-8").read()
        now = dt.datetime.now(tz).replace(second=0, microsecond=0).isoformat()
        if not re.search(r"^published: PUBLISHED_AT$", t, re.M): raise SystemExit("issue already stamped; a published time is never changed")
        open(yf, "w", encoding="utf-8").write(re.sub(r"^published: PUBLISHED_AT$", f"published: '{now}'", t, flags=re.M))
        print("stamped", argv[1], now)
    else:
        print("usage: weekly.py new YYYY-wNN | weekly.py stamp YYYY-wNN")

if __name__ == "__main__":
    import sys; cli(sys.argv[1:])
