#!/usr/bin/env python3
"""Inside Desk — post-build checks. Exit 1 on any problem.
Checks: internal links/assets resolve, feed + sitemap are well-formed XML, JSON-LD parses,
every article lists sources, every chart has SVG+CSV(+PNG), no unrendered shortcodes,
no references to the retired generator (q7c/),
and completeness: every edition, its pieces, closing section and chart CSVs are reachable from archive.html,
feed.xml, sitemap.xml and the edition page; the front page links the latest and the previous edition.
Weekly issues (content/weekly/): issue page, magazine, PDF, cover, piece pages, archive/ePaper index/feed/sitemap links,
no template placeholders, no draft markers; the front page links the latest weekly issue."""
import json, os, re, sys, xml.dom.minidom
from html.parser import HTMLParser
from urllib.parse import urlparse, unquote
import charts
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
problems = []
class P(HTMLParser):
    def __init__(s): super().__init__(); s.refs = []; s.ld = []; s._ld = False; s.ids = set()
    def handle_starttag(s, tag, a):
        a = dict(a)
        if "id" in a: s.ids.add(a["id"])
        for k in ("href", "src"):
            if k in a and a[k]: s.refs.append(a[k])
        s._ld = tag == "script" and a.get("type") == "application/ld+json"
    def handle_data(s, d):
        if s._ld: s.ld.append(d)
    def handle_endtag(s, tag): s._ld = False
pages = [os.path.join(ROOT, "InsideDesk.html")] + [os.path.join(dp, f) for dp, _, fs in os.walk(os.path.join(ROOT, "insidedesk")) for f in fs if f.endswith(".html")]
for p in pages:
    txt = open(p, encoding="utf-8").read(); rp = os.path.relpath(p, ROOT)
    if "[[chart:" in txt: problems.append(f"{rp}: unrendered chart shortcode")
    if "q7c/" in txt: problems.append(f"{rp}: still references q7c/")
    pr = P(); pr.feed(txt)
    for blob in pr.ld:
        try: json.loads(blob)
        except Exception as ex: problems.append(f"{rp}: bad JSON-LD {ex}")
    for r in pr.refs:
        u = urlparse(r)
        if u.scheme or r.startswith("//") or r.startswith("mailto:"): continue
        if r.startswith("#"):
            if r[1:] and r[1:] not in pr.ids: problems.append(f"{rp}: missing anchor {r}")
            continue
        path = unquote(u.path)
        target = os.path.join(ROOT, path.lstrip("/")) if path.startswith("/") else os.path.normpath(os.path.join(os.path.dirname(p), path))
        if path.startswith("/") and not (path.startswith("/insidedesk/") or path == "/InsideDesk.html"):
            continue  # site-wide pages owned by other parts of the repo (e.g. /imprint.html, /privacy.html)
        if not os.path.exists(target): problems.append(f"{rp}: broken link {r}")
    if re.search(r"insidedesk/20\d\d/\d\d/\d\d/", rp.replace(os.sep, "/")) and "evening" not in rp and "morning" not in rp and "sunday" not in rp:
        if 'id="s-h"' not in txt: problems.append(f"{rp}: article without sources")
for x in ("insidedesk/feed.xml", "insidedesk/sitemap.xml"):
    try: xml.dom.minidom.parse(os.path.join(ROOT, x))
    except Exception as ex: problems.append(f"{x}: invalid XML {ex}")
cd = os.path.join(ROOT, "insidedesk", "content", "charts")
# A chart must have SVG+PNG+CSV once any piece uses it (front matter or shortcode). Unused prepared specs may carry only a seed CSV.
# A prepared spec that no piece uses yet (see charts-ready.md) has no files and is fine.
_used = set()
for _dp, _dn, _fn in os.walk(os.path.join(ROOT, "insidedesk", "content")):
    for _f in _fn:
        if _f.endswith(".md"):
            _t = open(os.path.join(_dp, _f), encoding="utf-8").read()
            _used |= set(re.findall(r"\[\[chart:([a-z0-9\-]+)\]\]", _t))
            _m = re.match(r"^---\n(.*?)\n---\n", _t, re.S)
            if _m:
                _c = re.search(r"^charts:\s*\[([^\]]*)\]", _m.group(1), re.M)
                if _c: _used |= {x.strip().strip("'\"") for x in _c.group(1).split(",") if x.strip()}
_ready = []
import yaml as _chart_yaml
for f in os.listdir(cd):
    if not f.endswith(".yaml"): continue
    cid = f[:-5]
    files = [(ext, d) for ext, d in ((".svg", "charts"), (".png", "charts"), (".csv", "data"))]
    have = [os.path.exists(os.path.join(ROOT, "insidedesk", d, cid + ext)) for ext, d in files]
    try:
        _spec = _chart_yaml.safe_load(open(os.path.join(cd, f), encoding="utf-8"))
    except Exception as ex:
        problems.append(f"chart {cid}: YAML unreadable ({ex})")
        _spec = None
    if _spec:
        problems.extend(charts.headline_problems(_spec))
        problems.extend(charts.source_line_problems(_spec))
    if cid not in _used: _ready.append(cid); continue   # prepared spec (may carry a seed CSV), not used by any piece yet
    for (ext, d), ok in zip(files, have):
        if not ok: problems.append(f"chart {cid}: missing {d}/{cid}{ext}")
# ---- ePaper layout: the render step leaves render.clip in an issue folder when a page overflows; never release that
_epd = os.path.join(ROOT, "insidedesk", "epaper")
for _dp, _dn, _fn in os.walk(_epd):
    if "render.clip" in _fn:
        problems.append(f"{os.path.relpath(_dp, ROOT)}: ePaper content clipped ({open(os.path.join(_dp, 'render.clip'), encoding='utf-8').read().strip()})")
# ---- completeness: every edition and every piece is reachable from archive, feed and sitemap
import datetime as _dt, yaml
BASE = "https://benjaminkoch.info/"
SLOT_SLUG = {"am": "morning", "pm": "evening", "sun": "sunday"}
def _fm(path):
    m = re.match(r"^---\n(.*?)\n---\n", open(path, encoding="utf-8").read(), re.S)
    return yaml.safe_load(m.group(1)) if m else {}
def _hrefs(rel_page):
    pr = P(); pr.feed(open(os.path.join(ROOT, rel_page), encoding="utf-8").read())
    out = set()
    for r in pr.refs:
        u = urlparse(r)
        if u.scheme: continue
        out.add(os.path.relpath(os.path.normpath(os.path.join(os.path.dirname(os.path.join(ROOT, rel_page)), unquote(u.path))), ROOT).replace(os.sep, "/") + ("#" + u.fragment if u.fragment else ""))
    return out
arch = _hrefs("insidedesk/archive.html")
feed_txt = open(os.path.join(ROOT, "insidedesk/feed.xml"), encoding="utf-8").read()
feed_links = set(re.findall(r"<link>([^<]+)</link>", feed_txt))
smap = set(re.findall(r"<loc>([^<]+)</loc>", open(os.path.join(ROOT, "insidedesk/sitemap.xml"), encoding="utf-8").read()))
for loc in smap | {l for l in feed_links if l.startswith(BASE + "insidedesk/")}:
    lp = loc[len(BASE):] + ("index.html" if loc.endswith("/") else "")
    if not os.path.exists(os.path.join(ROOT, lp)): problems.append(f"feed/sitemap URL has no page: {loc}")
# Text that new_edition.py scaffolds and a writer must replace. Matched exactly (after trimming), so real copy that
# merely shares a word never trips it.
_ED_PLACEHOLDERS = {
    ("title",): "EDITION HEADLINE",
    ("standfirst",): "One or two sentences: what the day did.",
    ("closing", "habit", "text"): "One small, calm, practical habit for the week.",
    ("closing", "went_right", "text"): "One sourced piece of genuinely good news from data [1].",
    ("closing", "sentence"): "The day in one line a non-expert could repeat at dinner.",
    ("closing", "euros", "text"): "Only when the news touches prices: what it means for a household's month, from sourced figures [1].",
    ("closing", "small_words", "term"): "A term used in this edition",
    ("closing", "small_words", "text"): "Two or three plain sentences.",
}
_PIECE_PLACEHOLDERS = {"title": "Headline", "dek": "One-sentence dek in the desk voice."}

def _placeholder_problems(name, ed):
    out = []
    for path, ph in _ED_PLACEHOLDERS.items():
        v = ed
        for k in path:
            v = v.get(k) if isinstance(v, dict) else None
        if isinstance(v, str) and (v.strip() == ph or (ph == "EDITION HEADLINE" and ph in v)):
            out.append(f"{name}: edition.yaml {'.'.join(path)} is still the template placeholder ({ph!r})")
    pieces = [(s, os.path.join(ed_root, name, s + ".md")) for s in ed.get("articles") or []]
    pieces += [(f"epaper/{x}", os.path.join(ed_root, name, "epaper", x + ".md")) for x in ((ed.get("epaper") or {}).get("extras") or [])]
    for slug, mf in pieces:
        if not os.path.exists(mf): continue
        fm = _fm(mf)
        for k, ph in _PIECE_PLACEHOLDERS.items():
            if str(fm.get(k) or "").strip() == ph:
                out.append(f"{name}: {slug}.md {k} is still the template placeholder ({ph!r})")
    return out

ed_root = os.path.join(ROOT, "insidedesk", "content", "editions")
known_ed_pages, n_eds = set(), 0
editions = sorted(os.listdir(ed_root)) if os.path.isdir(ed_root) else []
latest, due_eds = None, []
for name in editions:
    yf = os.path.join(ed_root, name, "edition.yaml")
    if not os.path.exists(yf): problems.append(f"edition folder {name}: no edition.yaml"); continue
    ed = yaml.safe_load(open(yf, encoding="utf-8")); n_eds += 1
    # ---- template placeholders from new_edition.py must never ship (17 Nov 2026: "EDITION HEADLINE" went live)
    problems.extend(_placeholder_problems(name, ed))
    d = _dt.date.fromisoformat(str(ed["date"]))
    ep = f"insidedesk/{d:%Y/%m/%d}/{SLOT_SLUG[ed['slot']]}.html"; known_ed_pages.add(ep)
    _now = _dt.datetime.now(_dt.timezone.utc)
    _due = _dt.datetime.fromisoformat(str(ed["published"])) <= _now
    if _due: due_eds.append(name)
    if _due and (latest is None or str(ed["published"]) > str(latest[1])): latest = (ep, ed["published"])
    if not _due:   # morning concept: website edition not due yet
        known_ed_pages.add(ep); continue
    if not os.path.exists(os.path.join(ROOT, ep)): problems.append(f"{name}: edition page {ep} missing"); continue
    if ep not in arch: problems.append(f"{name}: edition page not linked from archive.html")
    if BASE + ep not in smap: problems.append(f"{name}: edition page not in sitemap")
    ed_links = _hrefs(ep)
    if ed.get("closing"):
        if 'id="cl-h"' not in open(os.path.join(ROOT, ep), encoding="utf-8").read(): problems.append(f"{name}: closing section missing from edition page")
        if ep + "#cl-h" not in arch: problems.append(f"{name}: closing section not linked from archive.html")
    for slug in ed["articles"]:
        mf = os.path.join(ed_root, name, slug + ".md")
        if not os.path.exists(mf): problems.append(f"{name}: article file {slug}.md missing"); continue
        ap = f"insidedesk/{d:%Y/%m/%d}/{slug}.html"
        if not os.path.exists(os.path.join(ROOT, ap)): problems.append(f"{name}: article page {ap} missing"); continue
        if ap not in arch: problems.append(f"{ap}: not in archive.html")
        if ap not in ed_links: problems.append(f"{ap}: not linked from its edition page")
        if BASE + ap not in feed_links: problems.append(f"{ap}: not in feed.xml")
        if BASE + ap not in smap: problems.append(f"{ap}: not in sitemap.xml")
        for c in _fm(mf).get("charts") or []:
            if f"insidedesk/data/{c}.csv" not in ed_links: problems.append(f"{ep}: no CSV link for chart {c}")
    for f in os.listdir(os.path.join(ed_root, name)):
        if f.endswith(".md") and f[:-3] not in ed["articles"]: problems.append(f"{name}: {f} exists but is not listed in edition.yaml")
    # ---- ePaper: every issue reachable from the ePaper archive and the main archive, in feed + sitemap, assets present
    epb = ed.get("epaper")
    xdir = os.path.join(ed_root, name, "epaper")
    listed = set((epb or {}).get("extras") or [])
    if os.path.isdir(xdir):
        for f in os.listdir(xdir):
            if f.endswith(".md") and f[:-3] not in listed: problems.append(f"{name}: epaper/{f} exists but is not listed under epaper.extras")
    if epb:
        for x in listed:
            xf = os.path.join(xdir, x + ".md")
            if not os.path.exists(xf): problems.append(f"{name}: ePaper extra {x}.md missing"); continue
            fm = _fm(xf)
            if "PUBLISHED_AT" in str(fm.get("published")) or not fm.get("published"): problems.append(f"{name}: ePaper extra {x} has no real published time")
            if not fm.get("sources"): problems.append(f"{name}: ePaper extra {x} has no sources")
            if "DRAFT:" in open(xf, encoding="utf-8").read() or str(fm.get("published")) == "DRAFT": problems.append(f"{name}: ePaper extra {x} is still a draft")
        if _dt.datetime.fromisoformat(str(epb.get("available") or ed["published"])) <= _dt.datetime.now(_dt.timezone.utc):
            idir = f"insidedesk/epaper/{d:%Y/%m/%d}/{SLOT_SLUG[ed['slot']]}"
            ih = os.path.join(ROOT, idir, "index.html")
            if not os.path.exists(ih): problems.append(f"{name}: ePaper issue {idir}/index.html missing"); continue
            itxt = open(ih, encoding="utf-8").read()
            itxt = re.sub(r'<ol class="ra-src">.*?</ol>', '', itxt, flags=re.S)  # source titles may legitimately say "PREVIEW"
            for bad in ("noindex", "Preview placeholder", "ph-k", "PREVIEW", "PUBLISHED_AT"):
                if bad in itxt: problems.append(f"{idir}: contains '{bad}'")
            try: ej = json.load(open(os.path.join(ROOT, idir, "edition.json"), encoding="utf-8"))
            except Exception as ex: problems.append(f"{idir}: edition.json unreadable ({ex})"); continue
            pdf = os.path.join(ROOT, idir, ej["pdf"])
            if not os.path.exists(pdf) or open(pdf, "rb").read(5) != b"%PDF-": problems.append(f"{idir}: PDF {ej['pdf']} missing or not a PDF")
            for pg in ej["pages"]:
                if not os.path.exists(os.path.join(ROOT, idir, "thumbs", f"p{pg['n']:02d}.png")): problems.append(f"{idir}: thumbnail p{pg['n']:02d}.png missing")
            for x in listed:
                if x not in ej["articles"]: problems.append(f"{idir}: extra {x} not in the issue")
            for slug in ed["articles"]:
                if slug not in ej["articles"]: problems.append(f"{idir}: edition piece {slug} not in the issue")
            if idir + "/index.html" not in _hrefs("insidedesk/epaper/index.html"): problems.append(f"{idir}: not linked from the ePaper archive")
            if idir + "/index.html" not in arch: problems.append(f"{idir}: not linked from archive.html")
            if idir + "/" + ej["pdf"] not in arch: problems.append(f"{idir}: PDF not linked from archive.html")
            if BASE + idir + "/" not in smap: problems.append(f"{idir}: not in sitemap.xml")
            if BASE + idir + "/" not in feed_links: problems.append(f"{idir}: not in feed.xml")
# rendered edition pages that have no source folder (would silently drop out of the archive)
for dp, _, fs in os.walk(os.path.join(ROOT, "insidedesk")):
    for f in fs:
        rp = os.path.relpath(os.path.join(dp, f), ROOT).replace(os.sep, "/")
        if re.fullmatch(r"insidedesk/20\d\d/\d\d/\d\d/(morning|evening|sunday)\.html", rp) and rp not in known_ed_pages:
            problems.append(f"{rp}: edition page without an edition folder")
for dp, _, fs in os.walk(os.path.join(ROOT, "insidedesk", "epaper")):
    rp = os.path.relpath(dp, ROOT).replace(os.sep, "/")
    if re.fullmatch(r"insidedesk/epaper/20\d\d/\d\d/\d\d/(morning|evening|sunday)", rp):
        y, mo, dd, sl = rp.split("/")[2:]
        key = f"{y}-{mo}-{dd}-" + {"morning": "am", "evening": "pm", "sunday": "sun"}[sl]
        if not os.path.exists(os.path.join(ed_root, key, "edition.yaml")): problems.append(f"{rp}: ePaper issue without an edition folder")
        elif not yaml.safe_load(open(os.path.join(ed_root, key, "edition.yaml"))).get("epaper"): problems.append(f"{rp}: ePaper issue but edition has no epaper block")
sw = os.path.join(ROOT, "insidedesk", "epaper", "sw.js")
if os.path.isdir(os.path.join(ROOT, "insidedesk", "epaper")):
    if not os.path.exists(sw): problems.append("insidedesk/epaper/sw.js missing")
    for p_ in pages:
        t_ = open(p_, encoding="utf-8").read()
        if "serviceWorker.register" in t_ and "/epaper/" not in p_.replace(os.sep, "/"): problems.append(f"{os.path.relpath(p_, ROOT)}: registers a service worker outside insidedesk/epaper/")
    if "insidedesk/epaper/index.html" not in _hrefs("InsideDesk.html"): problems.append("front page does not link the ePaper")
if latest and latest[0] not in _hrefs("InsideDesk.html"): problems.append("front page does not link the latest edition's permanent page")
# with more than one edition, the front page must also link the previous one
if len(due_eds) > 1:
    pubs = sorted(((str(yaml.safe_load(open(os.path.join(ed_root, n, "edition.yaml")))["published"]), n) for n in due_eds), reverse=True)
    pn = pubs[1][1]; pe = yaml.safe_load(open(os.path.join(ed_root, pn, "edition.yaml")))
    pp = f"insidedesk/{_dt.date.fromisoformat(str(pe['date'])):%Y/%m/%d}/{SLOT_SLUG[pe['slot']]}.html"
    if pp not in _hrefs("InsideDesk.html"): problems.append("front page does not link the previous edition")
ser = os.path.join(ROOT, "insidedesk", "content", "ledger", "series.yaml")
if os.path.exists(ser):
    se = yaml.safe_load(open(ser, encoding="utf-8"))
    if se["path"] not in arch: problems.append("ledger series page not linked from archive.html")
    for key in se["pieces"]:
        fm = _fm(os.path.join(os.path.dirname(ser), key + ".md"))
        d = _dt.date.fromisoformat(str(fm["event_date"]))
        ap = f"insidedesk/{d:%Y/%m/%d}/{fm['slug']}.html"
        for label, ok in (("archive.html", ap in arch), ("feed.xml", BASE + ap in feed_links), ("sitemap.xml", BASE + ap in smap), ("page", os.path.exists(os.path.join(ROOT, ap)))):
            if not ok: problems.append(f"ledger {ap}: missing from {label}")
# Light (paper) SVG/PNG are required for charts in the latest due edition, so the
# theme toggle has a file to switch to. Older plates keep their published dark files.
if latest:
    for name in due_eds:
        _ed = yaml.safe_load(open(os.path.join(ed_root, name, "edition.yaml"), encoding="utf-8"))
        if str(_ed["published"]) != str(latest[1]):
            continue
        for _slug in _ed["articles"]:
            for _c in (_fm(os.path.join(ed_root, name, _slug + ".md")).get("charts") or []):
                for _suffix in ("-paper.svg", "-paper.png"):
                    if not os.path.exists(os.path.join(ROOT, "insidedesk", "charts", _c + _suffix)):
                        problems.append(f"chart {_c}: missing charts/{_c}{_suffix} (light/paper variant for the latest edition)")
        break

# ---- weekly issues (Sunday weekly since 13 Dec 2026; tools/weekly.py): complete, reachable, never a draft or a template
import weekly as _wk
_wroot = os.path.join(ROOT, "insidedesk", "content", "weekly")
_front = _hrefs("InsideDesk.html")
_ep_idx = _hrefs("insidedesk/epaper/index.html") if os.path.exists(os.path.join(ROOT, "insidedesk/epaper/index.html")) else set()
_w_due = []
for _k in (sorted(os.listdir(_wroot)) if os.path.isdir(_wroot) else []):
    _yf = os.path.join(_wroot, _k, "issue.yaml")
    if not os.path.exists(_yf): problems.append(f"weekly folder {_k}: no issue.yaml"); continue
    _w = yaml.safe_load(open(_yf, encoding="utf-8"))
    for _path, _ph in _wk.PLACEHOLDERS.items():
        _v = _w
        for _p in _path: _v = _v.get(_p) if isinstance(_v, dict) else None
        if isinstance(_v, str) and _v.strip() == _ph: problems.append(f"weekly {_k}: issue.yaml {'.'.join(_path)} is still the template placeholder")
    for _f in os.listdir(os.path.join(_wroot, _k)):
        if _f.endswith(".md") and _f[:-3] not in (_w.get("pieces") or []): problems.append(f"weekly {_k}: {_f} exists but is not listed under pieces")
    if str(_w.get("published")) == _wk.TEMPLATE: continue
    if _dt.datetime.fromisoformat(str(_w["published"])) > _dt.datetime.now(_dt.timezone.utc): continue
    _w_due.append((str(_dt.datetime.fromisoformat(str(_w["published"])).astimezone(_dt.timezone.utc)), _k))
    _d = f"insidedesk/weekly/{_k}"
    for _f in ("index.html", "magazine.html", "cover.png", "cover-light.png", f"inside-desk-{_k}.pdf", f"inside-desk-{_k}-dark.pdf"):
        if not os.path.exists(os.path.join(ROOT, _d, _f)): problems.append(f"weekly {_k}: {_d}/{_f} missing")
    for _pn in (f"inside-desk-{_k}.pdf", f"inside-desk-{_k}-dark.pdf"):   # light (original URL) and dark twin
        _pdf = os.path.join(ROOT, _d, _pn)
        if os.path.exists(_pdf) and open(_pdf, "rb").read(5) != b"%PDF-": problems.append(f"weekly {_k}: {_pn} is not a PDF")
    # the left-to-right page viewer (14 Dec 2026): one light and one dark image per PDF page, and the viewer on the magazine
    _mp = os.path.join(ROOT, _d, "magazine.html"); _lp = os.path.join(ROOT, _d, f"inside-desk-{_k}.pdf")
    if os.path.exists(_mp) and os.path.exists(_lp):
        _np = len(re.findall(rb"/Type\s*/Page[^s]", open(_lp, "rb").read()))
        _mag = open(_mp, encoding="utf-8").read()
        if 'id="paper"' not in _mag or f'data-n="{_np}"' not in _mag: problems.append(f"weekly {_k}: magazine.html has no page viewer for its {_np} PDF pages")
        for _i in range(1, _np + 1):
            for _sx in ("", "-dark"):
                if not os.path.exists(os.path.join(ROOT, _d, "pages", f"p{_i:02d}{_sx}.jpg")): problems.append(f"weekly {_k}: pages/p{_i:02d}{_sx}.jpg missing")
    # house rule (13 Dec 2026): plain hyphens only, no em or en dashes in weekly text (content files and generated pages)
    _dash = re.compile("[\u2014\u2013]")
    for _cf in sorted(os.listdir(os.path.join(_wroot, _k))) if os.path.isdir(os.path.join(_wroot, _k)) else []:
        if _dash.search(open(os.path.join(_wroot, _k, _cf), encoding="utf-8").read()): problems.append(f"weekly {_k}: content/{_cf} contains an em or en dash (use a plain hyphen)")
    _ipg = f"{_d}/index.html"
    if _ipg not in arch: problems.append(f"weekly {_k}: issue page not linked from archive.html")
    if _ipg not in _ep_idx: problems.append(f"weekly {_k}: issue not linked from the ePaper index")
    if BASE + _d + "/" not in smap: problems.append(f"weekly {_k}: issue page not in sitemap.xml")
    if BASE + _d + "/" not in feed_links: problems.append(f"weekly {_k}: issue not in feed.xml")
    _ilinks = _hrefs(_ipg) if os.path.exists(os.path.join(ROOT, _ipg)) else set()
    for _p in _w.get("pieces") or []:
        _mf = os.path.join(_wroot, _k, _p + ".md")
        if not os.path.exists(_mf): problems.append(f"weekly {_k}: piece {_p}.md missing"); continue
        _pm = _fm(_mf)
        if not _pm.get("sources"): problems.append(f"weekly {_k}: piece {_p} has no sources")
        _pp = f"{_d}/{_p}.html"
        if not os.path.exists(os.path.join(ROOT, _pp)): problems.append(f"weekly {_k}: piece page {_pp} missing"); continue
        if _pp not in _ilinks: problems.append(f"weekly {_k}: {_pp} not linked from the issue page")
        if BASE + _pp not in smap: problems.append(f"weekly {_k}: {_pp} not in sitemap.xml")
        if BASE + _pp not in feed_links: problems.append(f"weekly {_k}: {_pp} not in feed.xml")
        for _c in _pm.get("charts") or []:
            if f"insidedesk/data/{_c}.csv" not in _ilinks: problems.append(f"weekly {_k}: no CSV link for chart {_c} on the issue page")
    for _dp2, _dn2, _fn2 in os.walk(os.path.join(ROOT, _d)):
        for _f in _fn2:
            if _f.endswith(".html"):
                _t = open(os.path.join(_dp2, _f), encoding="utf-8").read()
                _vis = re.sub(r"<(script|style)\b.*?<" + "/\\1>", "", _t, flags=re.S)
                if _dash.search(_vis): problems.append(f"weekly {_k}: {_f} contains an em or en dash (use a plain hyphen)")
                for _bad in ("Draft · not published", "Draft, not published", "DRAFT", "noindex", "PUBLISHED_AT", "GitHub"):
                    if _bad in _t: problems.append(f"weekly {_k}: {_f} contains '{_bad}'")
if _w_due:
    _lk = max(_w_due)[1]
    if f"insidedesk/weekly/{_lk}/index.html" not in _front: problems.append(f"front page does not link the latest weekly issue {_lk}")

print("\n".join(problems) if problems else f"✓ validate ok — {len(pages)} pages checked · {n_eds} edition(s) complete in archive, feed and sitemap · ePaper checked" + (f" · {len(_ready)} chart spec(s) prepared, not used yet: {', '.join(sorted(_ready))}" if _ready else ""))
sys.exit(1 if problems else 0)
