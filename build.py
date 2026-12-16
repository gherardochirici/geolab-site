"""Generatore del sito geoLAB: legge i file Markdown in content/ e scrive il sito statico in docs/.

Uso: python build.py
Nessuna dipendenza esterna (solo libreria standard).

Cartelle di content/: projects, research, publications, news, courses, pages, people (+ about.md).
Un file con `format: html` nell'intestazione ha il corpo già in HTML (contenuti importati da WordPress).
"""
import datetime
import html
import json
import os
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "tools"))
from langcheck import italian_ratio  # noqa: E402  (il sito è solo in inglese)
from ogimage import DEFAULT as OG_DEFAULT, SITE_URL, og_image  # noqa: E402  (anteprima dei link condivisi)
CONTENT = ROOT / "content"
STATIC = ROOT / "static"
OUT = ROOT / "docs"  # cartella servita da GitHub Pages

SITE = {
    "name": "geoLAB",
    "tagline": "Laboratory of Forest Geomatics",
    "affiliation": "Department of Agriculture, Food, Environment and Forestry (DAGRI), University of Florence",
    "facebook": "https://www.facebook.com/geolab.unifi.it",
    "instagram": "https://www.instagram.com/geolabforest/",
    "linkedin": "https://www.linkedin.com/company/geolabforest/",
    "address": "via San Bonaventura 13, 50145 Florence, Italy",
}

# Sezioni con pagina elenco: cartella -> (titolo, ordine nel menu)
SECTIONS = {
    "projects": "Projects",
    "research": "Research",
    "publications": "Publications",
    "news": "News",
    "courses": "Courses",
}
HOME_LIST = ("news", "publications")  # elenchi mostrati nella home, con questo numero di voci
HOME_COUNT = 6

# Decorazioni natalizie: si accendono da sole dal 1 dicembre al 6 gennaio (il sito si ricostruisce 3 volte al giorno,
# quindi a gennaio spariscono senza interventi). Per provarle fuori stagione: variabile XMAS=1 (o XMAS=0 per spegnerle).
def xmas_on(today=None):
    forced = os.environ.get("XMAS", "").strip()
    if forced in ("0", "1"):
        return forced == "1"
    d = today or datetime.date.today()
    return d.month == 12 or (d.month == 1 and d.day <= 6)


def xmas_year(today=None):
    d = today or datetime.date.today()
    return d.year + 1 if d.month == 12 else d.year


# Neve leggera: un canvas fisso e trasparente, senza interazione; non parte se il browser chiede meno animazioni,
# si ferma quando la scheda non e' visibile e usa meno fiocchi sugli schermi piccoli. I fiocchi si posano sul bordo
# alto di riquadri, immagini e piè di pagina (SURF) e formano piccoli cumuli (max 7 px) che non coprono il testo.
XMAS_SNOW = """<canvas id="snow" aria-hidden="true"></canvas>
<script>
(function () {
  if (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches) { return; }
  var SURF = ".tile-art, .hero img, .live-card, .foot", CAP = 7, STEP = 2;
  var KERN = [0.2, 0.45, 0.8, 0.45, 0.2];
  var c = document.getElementById("snow"), g = c.getContext("2d"), w = 0, h = 0, flakes = [], run = true, surfaces = [];
  function size() {
    w = c.width = window.innerWidth; h = c.height = window.innerHeight;
    var n = Math.max(14, Math.min(52, Math.round(w / 30)));
    while (flakes.length < n) { flakes.push(make(true)); }
    flakes.length = n;
    scan();
  }
  function make(any) {
    return { x: Math.random() * w, y: any ? Math.random() * h : -8, r: 0.75 + Math.random() * 2.0,
             v: 0.35 + Math.random() * 0.9, d: Math.random() * 6.28, a: 0.32 + Math.random() * 0.47 };
  }
  function scan() {
    var els = document.querySelectorAll(SURF), out = [], i, j, r, n, old;
    for (i = 0; i < els.length; i++) {
      r = els[i].getBoundingClientRect();
      if (r.width < 40 || r.height < 20) { continue; }
      n = Math.ceil(r.width / STEP); old = null;
      for (j = 0; j < surfaces.length; j++) { if (surfaces[j].el === els[i] && surfaces[j].n === n) { old = surfaces[j]; break; } }
      out.push({ el: els[i], x: r.left + window.pageXOffset, y: r.top + window.pageYOffset, w: r.width, n: n,
                 pile: old ? old.pile : new Float32Array(n) });
    }
    surfaces = out;
  }
  function land(f, px, py, sy) {
    for (var i = 0; i < surfaces.length; i++) {
      var s = surfaces[i];
      if (px < s.x || px > s.x + s.w) { continue; }
      var k = Math.floor((px - s.x) / STEP), top = s.y - s.pile[k];
      if (py >= top && py - f.v < top + 1) {
        if (s.pile[k] < CAP) {
          for (var q = -2; q <= 2; q++) {
            if (k + q >= 0 && k + q < s.n && s.pile[k + q] < CAP) { s.pile[k + q] += KERN[q + 2]; }
          }
        }
        return true;
      }
    }
    return false;
  }
  function draw(sy) {
    g.globalAlpha = 1; g.fillStyle = "#d3e4f4"; g.strokeStyle = "#fff"; g.lineWidth = 1.3; g.lineJoin = "round";
    for (var i = 0; i < surfaces.length; i++) {
      var s = surfaces[i], y0 = s.y - sy;
      if (y0 < -20 || y0 > h + 20) { continue; }
      g.beginPath(); g.moveTo(s.x, y0 + 1);
      for (var k = 0; k < s.n; k++) { g.lineTo(s.x + k * STEP, y0 - s.pile[k]); }
      g.lineTo(s.x + s.w, y0 + 1); g.fill();
      g.beginPath(); g.moveTo(s.x, y0 - s.pile[0]);
      for (k = 1; k < s.n; k++) { g.lineTo(s.x + k * STEP, y0 - s.pile[k]); }
      g.stroke();
    }
  }
  function tick() {
    if (run) {
      g.clearRect(0, 0, w, h);
      var sy = window.pageYOffset, sx = window.pageXOffset;
      for (var i = 0; i < flakes.length; i++) {
        var f = flakes[i];
        f.y += f.v; f.d += 0.012; f.x += Math.sin(f.d) * 0.4;
        if (f.y > h + 8 || (f.r < 2.4 && land(f, f.x + sx, f.y + sy, sy))) { flakes[i] = make(false); continue; }
        g.globalAlpha = f.a; g.beginPath(); g.arc(f.x, f.y, f.r, 0, 6.2832); g.fill();
      }
      draw(sy);
    }
    window.requestAnimationFrame(tick);
  }
  document.addEventListener("visibilitychange", function () { run = !document.hidden; });
  window.addEventListener("resize", size);
  window.addEventListener("load", function () { setTimeout(scan, 400); });
  setInterval(scan, 2000);
  g.fillStyle = "#fff";
  size(); tick();
})();
</script>
"""
SITE_BASE = os.environ.get("SITE_BASE", "").rstrip("/")  # es. /geolab-site; vuoto se il sito sta alla radice del dominio
ARCHIVE_BEFORE = "2025-01-01"  # le news precedenti vanno nella pagina "News archive"

missing_media = set()


def parse(path):
    """Restituisce (metadati, corpo) di un file Markdown con intestazione `chiave: valore` tra due righe ---."""
    text = path.read_text(encoding="utf-8")
    meta = {}
    if text.startswith("---"):
        _, head, body = text.split("---", 2)
        for line in head.strip().splitlines():
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    else:
        body = text
    return meta, body.strip()


def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", r'<img src="\2" alt="\1" loading="lazy">', text)
    text = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", text)
    return text


def markdown(body):
    out = []
    for block in re.split(r"\n\s*\n", body):
        block = block.strip()
        if not block:
            continue
        lines = block.splitlines()
        if block.startswith("## "):
            out.append(f"<h2>{inline(block[3:])}</h2>")
        elif block.startswith("# "):
            out.append(f"<h1>{inline(block[2:])}</h1>")
        elif all(line.startswith("- ") for line in lines):
            items = "".join(f"<li>{inline(line[2:])}</li>" for line in lines)
            out.append(f"<ul>{items}</ul>")
        elif block.startswith("!["):
            out.append(f"<figure>{inline(block)}</figure>")
        else:
            out.append(f"<p>{inline(' '.join(lines))}</p>")
    return "\n".join(out)


def exists(src):
    """Il file citato c'è? Le immagini della libreria vivono in docs/media (non si cancellano a ogni build)."""
    rel = src.lstrip("/")
    return (OUT / rel).exists() or (STATIC / rel).exists()


def render_body(meta, body):
    if meta.get("format") == "html":
        for src in re.findall(r'src="(/media/[^"]+)"', body):
            if not exists(src):
                missing_media.add(src)
        return body
    return markdown(body)


def snippet(body, limit=200):
    """Primo paragrafo di testo semplice (senza Markdown né HTML), per la descrizione della pagina."""
    for block in re.split(r"\n\s*\n", body):
        block = block.strip()
        if not block or block.startswith(("#", "!", "-", "<")):
            continue
        text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", block)
        text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
        text = re.sub(r"[*_`]", "", " ".join(text.split()))
        return text if len(text) <= limit else text[: text.rfind(" ", 0, limit)].rstrip(",;:. ") + "..."
    return ""


def page(title, body, description="", nav_extra="", path="/", image=OG_DEFAULT, noindex=False):
    robots = '<meta name="robots" content="noindex,nofollow,noarchive">\n' if noindex else ""
    desc = f'<meta name="description" content="{html.escape(description)}">' if description else ""
    # Anteprima dei link condivisi (Facebook, LinkedIn, messaggi): indirizzi assoluti sul dominio pubblico.
    og = (
        f'<meta property="og:site_name" content="{SITE["name"]}, {SITE["tagline"]}">\n'
        f'<meta property="og:type" content="{"website" if path == "/" else "article"}">\n'
        f'<meta property="og:title" content="{html.escape(title)}">\n'
        + (f'<meta property="og:description" content="{html.escape(description)}">\n' if description else "")
        + f'<meta property="og:url" content="{SITE_URL}{path}">\n'
        f'<meta property="og:image" content="{SITE_URL}{image}">\n'
        '<meta name="twitter:card" content="summary_large_image">'
    )
    nav = "".join(f'<a href="/{key}/">{label}</a>' for key, label in SECTIONS.items())
    xmas = xmas_on() and not path.startswith("/live/")   # niente neve sopra le pagine LIVE (mappe e dashboard)
    xmas_class = ' class="xmas"' if xmas else ""
    xmas_snow = XMAS_SNOW if xmas else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
{robots}{desc}
{og}
<link rel="icon" type="image/png" href="/img/logo/favicon-64.png">
<link rel="stylesheet" href="/css/site.css">
</head>
<body{xmas_class}>
{xmas_snow}<header class="top">
  <a class="brand" href="/"><img src="/img/logo/geolab-logo.png" alt="{SITE['name']}"><span class="brand-tag">{SITE['tagline']}</span></a>
  <nav aria-label="Main">
    {nav}
    <a href="/pages/people/">People</a>
    <a href="/live/"{' aria-current="page"' if path.startswith("/live/") else ""}>LIVE</a>
    <a href="/#contact">Contact</a>
  </nav>
</header>
<main>
{body}
</main>
<footer class="foot" id="contact">
  <img class="foot-logo" src="/img/logo/geolab-logo-full.png" alt="{SITE['name']}, {SITE['tagline']}">
  <div>
    <a class="foot-unifi" href="https://www.unifi.it/"><img src="/img/logo/unifi-logo-white.png" alt="University of Florence (Università degli Studi Firenze)"></a>
    <strong>{SITE['name']}, {SITE['tagline']}</strong><br>
    {SITE['affiliation']}<br>
    {SITE['address']}
  </div>
  <div>
    <a href="{SITE['facebook']}">Facebook</a><br>
    <a href="{SITE['instagram']}">Instagram</a><br>
    <a href="{SITE['linkedin']}">LinkedIn</a>
  </div>
  {nav_extra}
</footer>
</body>
</html>
"""


def funding_box(meta):
    text = meta.get("funding", "")
    if not text:
        return ""
    emblem = '<img class="emblem" src="/img/EU_emblem_funded.png" alt="Funded by the European Union">' if meta.get("emblem") == "yes" else ""
    todo = " todo" if "[DA COMPLETARE" in text else ""
    return f'<aside class="funding{todo}">{emblem}<p>{html.escape(text)}</p></aside>'


excluded_italian = []
suspect_italian = []


def load(folder):
    items = []
    for path in sorted((CONTENT / folder).glob("*.md")):
        meta, body = parse(path)
        # Il sito è solo in inglese: `lang: it` nell'intestazione toglie il contenuto dal sito (finché non è tradotto).
        if meta.get("lang") == "it":
            excluded_italian.append(path.name)
            continue
        if italian_ratio(meta.get("title", "") + " " + body) >= 0.5:
            suspect_italian.append(f"{folder}/{path.name}")
        meta["slug"] = path.stem
        meta["folder"] = folder
        meta.setdefault("date", path.stem[:10] if re.match(r"\d{4}-\d{2}-\d{2}", path.stem) else "")
        meta.setdefault("year", meta["date"][:4])
        items.append((meta, body))
    return items


def write(rel, content):
    # Con un dominio proprio il sito sta alla radice (SITE_BASE vuoto); su gherardochirici.github.io/geolab-site serve il prefisso.
    if SITE_BASE:
        content = re.sub(r'(href|src)="/(?!/)', rf'\1="{SITE_BASE}/', content)
    target = OUT / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def tile(meta):
    image = meta.get("logo") or meta.get("image")
    if image and image.startswith("/media/") and not exists(image):
        image = ""
    art = f'<img src="{image}" alt="" loading="lazy">' if image else f'<span class="tile-text">{html.escape(meta["title"])}</span>'
    return (
        f'<a class="tile" href="/{meta["folder"]}/{meta["slug"]}/">'
        f'<span class="tile-art">{art}</span>'
        f'<span class="tile-title">{html.escape(meta["title"])}</span>'
        f'<span class="tile-year">{meta.get("year", "")}</span></a>\n'
    )


def load_citations():
    """Numero di citazioni per DOI (.private/citations.json, scritto da tools/fetch_citations.py); vuoto se manca."""
    try:
        return json.loads((ROOT / ".private" / "citations.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


CITATIONS = load_citations()
def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def citation_series(meta):
    """Dati bibliometrici di un articolo (OpenAlex, .private/citations.json): voce, anni, valori, anno corrente; None se mancano."""
    entry = CITATIONS.get(meta.get("doi", "").lower())
    if not entry or not entry.get("by_year"):
        return None
    by_year = {int(y): n for y, n in entry["by_year"].items()}
    this_year = int(CITATIONS.get("_updated", "0000")[:4]) or max(by_year)
    first = int(meta.get("pub_year") or min(by_year))
    years = list(range(min(first, min(by_year)), max(this_year, max(by_year)) + 1))
    return entry, years, [by_year.get(y, 0) for y in years], this_year


def citation_facts(entry):
    facts = []
    if isinstance(entry.get("percentile"), (int, float)):
        facts.append(f"{ordinal(int(entry['percentile'] * 100))} percentile for citations among papers of the same field and year")
    if isinstance(entry.get("fwci"), (int, float)):
        facts.append(f"field-weighted citation impact {entry['fwci']:g} (1.0 is the world average)")
    return facts


def citation_svg(years, values, this_year, compact=False):
    """Grafico a barre delle citazioni per anno, in SVG incorporato: completo (con valori e anni) o compatto (miniatura)."""
    top = max(values) or 1
    w, h, pad_l, pad_b, pad_t = (16 * len(years) + 4, 44, 2, 2, 2) if compact else (560, 190, 8, 28, 22)
    slot = (w - 2 * pad_l) / len(years)
    bar = min(10.0 if compact else 44.0, slot * 0.7)
    bars = ""
    for i, (y, v) in enumerate(zip(years, values)):
        bh = (h - pad_b - pad_t) * v / top
        x = pad_l + i * slot + (slot - bar) / 2
        partial = " partial" if y == this_year else ""
        bars += f'<rect class="bar{partial}" x="{x:.1f}" y="{h - pad_b - bh:.1f}" width="{bar:.1f}" height="{max(bh, 0.5):.1f}" rx="{1 if compact else 2}">'
        bars += f"<title>{y}: {v}</title></rect>" if compact else "</rect>"
        if not compact:
            bars += (f'<text class="val" x="{x + bar / 2:.1f}" y="{h - pad_b - bh - 5:.1f}" text-anchor="middle">{v}</text>'
                     f'<text class="yr" x="{x + bar / 2:.1f}" y="{h - 9}" text-anchor="middle">{y}</text>')
    summary = "; ".join(f"{y}: {v}" for y, v in zip(years, values))
    size = f' width="{w}" height="{h}"' if compact else ""
    return (f'<svg class="cite-chart{" mini" if compact else ""}" viewBox="0 0 {w} {h}"{size} role="img" '
            f'aria-label="Citations per year. {summary}">{bars}</svg>')


def citation_box(meta):
    """Sezione «Citations» della pagina di un articolo: totale, grafico per anno, percentile e FWCI."""
    series = citation_series(meta)
    if not series:
        return ""
    entry, years, values, this_year = series
    facts = citation_facts(entry)
    note = (f'<p class="cite-note">{html.escape("; ".join(facts))}. ' if facts else '<p class="cite-note">') + (
        f'Source: OpenAlex, updated {html.escape(CITATIONS.get("_updated", ""))}. {this_year} is a partial year.</p>')
    return (f'<section class="cite-box"><h2>Citations</h2><p class="cite-total">{entry["count"]} citations in total</p>'
            f'{citation_svg(years, values, this_year)}{note}</section>')


def citation_mini(meta):
    """Riga bibliometrica dell'elenco delle pubblicazioni: miniatura del grafico, totale, percentile e FWCI."""
    series = citation_series(meta)
    if not series:
        return ""
    entry, years, values, this_year = series
    short = []
    if isinstance(entry.get("percentile"), (int, float)):
        short.append(f"{ordinal(int(entry['percentile'] * 100))} percentile")
    if isinstance(entry.get("fwci"), (int, float)):
        short.append(f"FWCI {entry['fwci']:g}")
    tip = html.escape("; ".join(citation_facts(entry)) + f". Source: OpenAlex, updated {CITATIONS.get('_updated', '')}.")
    return (f'<span class="metrics" title="{tip}"><span class="metrics-chart">{citation_svg(years, values, this_year, compact=True)}</span>'
            f'<span class="metrics-text"><strong>Cited by {entry["count"]}</strong>'
            f'{"<span>" + " · ".join(short) + "</span>" if short else ""}</span></span>')


NEW_PAPER = re.compile(r"^\s*new\s?paper\s*[:\-]?\s*", re.I)  # prefisso dei vecchi titoli degli articoli


def list_items(items, limit=None, thumbs=False):
    """Elenco di pagine; con thumbs=True (elenco delle pubblicazioni) ogni voce ha una miniatura (prima pagina del PDF,
    immagine della pagina o icona generica), il titolo dell'articolo senza «New paper», gli autori e rivista, anno e DOI."""
    rows = ""
    for meta, _ in items[:limit]:
        url = f'/{meta["folder"]}/{meta["slug"]}/'
        if not thumbs:
            rows += (f'<li><a href="{url}">{html.escape(meta["title"])}</a><span class="muted">{meta.get("date", "")}</span></li>')
            continue
        title = meta.get("pub_title") or NEW_PAPER.sub("", meta["title"])
        authors = f'<span class="authors">{html.escape(meta["authors"])}</span>' if meta.get("authors") else ""
        cite = ", ".join(x for x in (meta.get("journal", ""), meta.get("pub_year", "")) if x)
        doi = meta.get("doi", "")
        doi_link = f'<a class="doi" href="https://doi.org/{html.escape(doi)}">doi:{html.escape(doi)}</a>' if doi else ""
        cite_line = " · ".join(x for x in (f"<em>{html.escape(cite)}</em>" if cite else "", doi_link) if x)
        cite_line = f'<span class="cite">{cite_line}</span>' if cite_line else ""
        image = meta.get("thumb") or meta.get("image", "")  # thumb: prima pagina del PDF, ridotta
        if not (image and exists(image)):
            image = "/img/icon-paper.svg"
        rows += (
            f'<li class="with-thumb"><a class="thumb" href="{url}" tabindex="-1" aria-hidden="true">'
            f'<img src="{image}" alt="" loading="lazy" decoding="async"></a>'
            f'<div class="item-text"><a href="{url}">{html.escape(title)}</a>{authors}{cite_line}{citation_mini(meta)}</div></li>'
        )
    return f'<ul class="list{" with-thumbs" if thumbs else ""}">{rows}</ul>'


LIVE_TITLE = "LIVE"
LIVE_INTRO = ("A demonstration of the geoLAB at work: simulated activity of computing machines and studies, "
              "shown as a live dashboard. The data are illustrative.")
# Testo di presentazione della pagina IRIDE (solo informazioni sul programma, già pubbliche: niente risultati dell'articolo).
# Sono frammenti HTML scritti qui (non vengono dall'esterno): i collegamenti sono quelli ufficiali del programma.
IRIDE_INTRO = (
    "IRIDE is the Italian national Earth Observation programme, funded by the Recovery and Resilience Plan (PNRR) and "
    "coordinated by the European Space Agency with the Italian Space Agency (ASI). Its first constellation in operation, "
    "Hawk for Earth Observation (HEO), carries the MS2 multispectral imager, with 2.5 m visible and near-infrared bands "
    "designed to match those of Sentinel-2; at full capacity it will include 25 satellites in Sun-synchronous orbit. "
    'For more information on the IRIDE project visit <a href="https://www.asi.it/scienze-della-terra/iride/">'
    "https://www.asi.it/scienze-della-terra/iride/</a>. "
    "This map shows where and when the HEO scenes published on the "
    '<a href="https://marketplace.iride.earth/en">ASI MarketPlace</a> were acquired. Each dot is a scene: '
    "filter by satellite, cloud cover or period, replay the acquisitions over time, and zoom in to see the footprint of a scene. "
    "The cloud cover percentage is not an official figure: it is the result of a quick preliminary assessment that tends to "
    "underestimate the actual cloud cover under normal conditions (and does not account for cloud shadows), while it tends to "
    "strongly overestimate cloud cover in the presence of snow. A new version of the algorithm for detecting clouds and cloud "
    "shadows is under development. "
    "geoLAB is actively involved in developing methods for ingesting IRIDE data in different pipelines related to forest "
    'and environmental monitoring, for more information on our procedure see <a href="https://doi.org/10.31223/X58G13">'
    "https://doi.org/10.31223/X58G13</a>."
)
IRIDE_INTRO_TEXT = re.sub(r"<[^>]+>", "", IRIDE_INTRO)  # senza collegamenti, per la descrizione della pagina
# Sottopagine visibili della pagina LIVE (nome, indirizzo, immagine in static/, frase). La pagina IRIDE è riservata e non sta qui.
LIVE_SUBPAGES = [
    ("DASHBOARD", "/live/dashboard/", "/img/live/dashboard.svg",
     "Simulated activity of computing machines and studies at the geoLAB, shown as a live dashboard. The data are illustrative."),
]


def live_texts():
    """Titolo e frase introduttiva della pagina LIVE: si leggono dai meta `live-title` e `live-intro`
    della dashboard (static/live/app/index.html), così si cambiano dalla dashboard senza toccare il sito.
    Se il file o i meta mancano o sono vuoti si usa il testo di ripiego. Testo semplice, max 300 caratteri."""
    try:
        page_html = (STATIC / "live" / "app" / "index.html").read_text(encoding="utf-8")
        head = page_html.split("</head>", 1)[0]  # i meta stanno nell'<head> (dopo il CSS)
    except OSError:
        return LIVE_TITLE, LIVE_INTRO
    out = []
    for name, fallback in (("live-title", LIVE_TITLE), ("live-intro", LIVE_INTRO)):
        m = re.search(rf'<meta\s+name="{name}"\s+content="([^"]*)"', head, re.I)
        text = " ".join(html.unescape(m.group(1)).split())[:300] if m else ""
        out.append(text or fallback)
    if italian_ratio(" ".join(out)) >= 0.5:
        print("Attenzione: il testo della pagina LIVE sembra italiano (il sito è solo in inglese).")
    return out[0], out[1]


def build():
    # Svuota docs/ file per file: una cartella tenuta aperta da Dropbox o dall'anteprima non deve bloccare la build.
    if OUT.exists():
        for path in sorted(OUT.rglob("*"), reverse=True):
            if (OUT / "media") in path.parents or path == OUT / "media":
                continue  # la libreria immagini resta: è la sola copia nel repository
            try:
                path.unlink() if path.is_file() else path.rmdir()
            except OSError:
                pass
    shutil.copytree(STATIC, OUT, dirs_exist_ok=True, ignore=shutil.ignore_patterns("media"))

    data = {name: sorted(load(name), key=lambda p: (p[0].get("date") or p[0].get("year", ""), p[0]["title"]), reverse=True)
            for name in list(SECTIONS) + ["pages", "people"]}
    # I progetti si ordinano per anno di inizio.
    data["projects"].sort(key=lambda p: p[0].get("year", ""), reverse=True)
    _, about = parse(CONTENT / "about.md")
    intro = [markdown(chunk) for chunk in about.split("\n\n---\n\n")]

    people_html = "".join(
        f'<li><strong>{html.escape(m["title"])}</strong><span class="muted">{html.escape(m.get("role", ""))}</span></li>'
        for m, _ in data["people"]
    )
    pages_nav = "".join(
        f'<a href="/pages/{m["slug"]}/">{html.escape(m["title"])}</a>' for m, _ in sorted(data["pages"], key=lambda p: p[0]["title"])
    )
    pages_nav = f'<nav class="foot-pages" aria-label="More pages">{pages_nav}</nav>' if pages_nav else ""

    def wrap(title, body, description="", path="/", image=OG_DEFAULT, noindex=False):
        return page(title, body, description, pages_nav, path, image, noindex)

    recent_news = [n for n in data["news"] if n[0].get("date", "") >= ARCHIVE_BEFORE]
    archive_news = [n for n in data["news"] if n[0].get("date", "") < ARCHIVE_BEFORE]
    shown = {name: (recent_news if name == "news" else data[name]) for name in SECTIONS}
    shown["publications"] = [p for p in data["publications"] if p[0].get("listed") != "no"]  # `listed: no`: non è un articolo

    home_lists = "".join(
        f'<div id="{name}"><h2><a href="/{name}/">{SECTIONS[name]}</a></h2>{list_items(shown[name], HOME_COUNT)}</div>'
        for name in HOME_LIST
    )
    greeting = f'<p class="greeting">Season’s greetings from the geoLAB, and best wishes for {xmas_year()}.</p>' if xmas_on() else ""
    home = f"""
<section class="intro">
  <p class="lead-tag">The Laboratory of Forest Geomatics at the University of Florence. Earth observation, modelling and geomatics for sustainable forest management.</p>
  {greeting}
  <div class="cols">{''.join(f'<div>{c}</div>' for c in intro)}</div>
</section>
<section id="projects">
  <h2><a href="/projects/">Projects</a></h2>
  <div class="tiles">{''.join(tile(m) for m, _ in data['projects'])}</div>
</section>
<section class="three">
  {home_lists}
  <div id="people"><h2>Director</h2><ul class="list">{people_html}</ul></div>
</section>
<div class="pattern"><img src="/img/logo/geolab-pattern.webp" alt=""></div>
"""
    write("index.html", wrap(f"{SITE['name']}, {SITE['tagline']}", home, SITE["affiliation"]))

    for name, label in SECTIONS.items():
        if name == "projects":
            body = f'<section><h1 class="section-title">{label}</h1><div class="tiles">{"".join(tile(m) for m, _ in data[name])}</div></section>'
        elif name == "news":
            more = f'<p class="more"><a href="/news/archive/">News archive: {len(archive_news)} items before {ARCHIVE_BEFORE[:4]}</a></p>' if archive_news else ""
            body = f'<section><h1 class="section-title">{label}</h1>{list_items(shown[name])}{more}</section>'
        else:
            body = f'<section><h1 class="section-title">{label}</h1>{list_items(shown[name] if name == "publications" else data[name], thumbs=(name == "publications"))}</section>'
        write(f"{name}/index.html", wrap(f"{label} | {SITE['name']}", body, path=f"/{name}/"))
    # Pagina LIVE: pagina generica (testo in content/live.md) con una scheda per ogni sottopagina visibile.
    # La dashboard (static/live/app/index.html, scaricata da tools/fetch_live.py) sta in un iframe della stessa
    # origine dentro la cornice del sito, alla sottopagina /live/dashboard/; lo script ne adatta l'altezza.
    # La pagina IRIDE NON compare qui: vedi sotto (indirizzo riservato, non collegato da nessuna parte).
    live_meta, live_text = parse(CONTENT / "live.md")
    live_cards = "".join(
        f'<a class="live-card" href="{href}"><span class="live-card-art"><img src="{image}" alt="" loading="lazy"></span>'
        f'<span class="live-card-body"><span class="live-card-title">{html.escape(name)}</span>'
        f'<span class="live-card-text">{html.escape(text)}</span></span></a>'
        for name, href, image, text in LIVE_SUBPAGES
    )
    live_home = f"""
<section class="live">
  <h1 class="section-title">{html.escape(live_meta.get("title", "LIVE"))}</h1>
  <div class="single live-text">{markdown(live_text)}</div>
  <div class="live-cards">{live_cards}</div>
</section>
"""
    write("live/index.html", wrap(f"LIVE | {SITE['name']}", live_home, live_meta.get("subtitle", ""), "/live/"))

    def live_frame(src, frame_title, noscript_label, tag, after=""):
        """Sottopagina di LIVE: cornice del sito con un iframe della stessa origine che adatta l'altezza al contenuto."""
        return """
<section class="live">
  <p class="crumbs"><a href="/live/">LIVE</a> / __TAG__</p>
  <h1 class="section-title">__TITLE__</h1>
  <p class="sub">__INTRO__</p>
  <div class="live-frame">
    <iframe id="live-app" src="__SRC__" title="__FRAME_TITLE__" loading="eager"></iframe>
  </div>
  __AFTER__
  <noscript><p class="note">JavaScript is needed to show this page inside the site frame. <a href="__SRC__">__LABEL__</a>.</p></noscript>
</section>
<script>
(function () {
  var frame = document.getElementById("live-app");
  function fit() {
    try {
      var doc = frame.contentDocument;
      var h = doc && doc.documentElement ? doc.documentElement.scrollHeight : 0;
      if (h > 200 && Math.abs(h - frame.offsetHeight) > 2) { frame.style.height = h + "px"; }
    } catch (e) { /* stessa origine: non dovrebbe succedere */ }
  }
  frame.addEventListener("load", function () { fit(); setTimeout(fit, 500); });
  window.addEventListener("resize", fit);
  setInterval(fit, 2500);
})();
</script>
""".replace("__AFTER__", after).replace("__TAG__", tag).replace("__SRC__", src).replace("__FRAME_TITLE__", html.escape(frame_title)).replace("__LABEL__", noscript_label)

    live_title, live_intro = live_texts()
    dash = live_frame("/live/app/", "The geoLAB at work: live dashboard", "Open the dashboard on its own page", "DASHBOARD")
    dash = dash.replace("__TITLE__", html.escape(live_title)).replace("__INTRO__", html.escape(live_intro))
    write("live/dashboard/index.html", wrap(f"DASHBOARD | LIVE | {SITE['name']}", dash, live_intro, "/live/dashboard/"))

    # Pagina IRIDE (riservata): esiste solo se la variabile IRIDE_SLUG (secret del repository, mai nel codice) e la copia
    # scaricata da tools/fetch_live.py (.private/iride/index.html, mai nel repository) sono presenti. Indirizzo
    # /live/<IRIDE_SLUG>/, non collegato dal sito, con noindex; il repository è pubblico: l'indirizzo non va scritto qui.
    iride_slug = os.environ.get("IRIDE_SLUG", "").strip()
    iride_src = ROOT / ".private" / "iride" / "index.html"
    if iride_slug and iride_src.exists():
        if not re.fullmatch(r"[a-z0-9]{16,64}", iride_slug):
            print("Attenzione: IRIDE_SLUG non valido (16-64 caratteri a-z0-9), pagina IRIDE non creata.")
        else:
            write(f"live/{iride_slug}/app/index.html", iride_src.read_text(encoding="utf-8"))
            iride = live_frame(f"/live/{iride_slug}/app/", "IRIDE HEO", "Open the map on its own page", "IRIDE")
            iride = iride.replace("__TITLE__", "IRIDE HEO").replace("__INTRO__", IRIDE_INTRO).replace('class="sub"', 'class="sub live-intro"', 1)
            write(f"live/{iride_slug}/index.html",
                  wrap(f"IRIDE HEO | {SITE['name']}", iride, IRIDE_INTRO_TEXT.split(". ")[0] + ".", f"/live/{iride_slug}/", noindex=True))
            print("Pagina IRIDE creata (indirizzo non stampato).")
    else:
        print("Pagina IRIDE non creata (IRIDE_SLUG o copia scaricata mancanti).")
    if archive_news:
        body = (f'<section><h1 class="section-title">News archive</h1><p class="sub">News published before {ARCHIVE_BEFORE[:4]}. '
                f'<a href="/news/">Back to recent news</a></p>{list_items(archive_news)}</section>')
        write("news/archive/index.html", wrap(f"News archive | {SITE['name']}", body, path="/news/archive/"))

    for folder in list(SECTIONS) + ["pages"]:
        for meta, body in data[folder]:
            kicker = SECTIONS.get(folder, "").rstrip("s") or ""
            date = meta.get("date", "")
            kicker_text = ", ".join(x for x in (kicker, "" if folder == "pages" else (date if folder != "projects" else meta.get("year", ""))) if x)
            page_title = meta.get("pub_title") or meta["title"]  # articoli: titolo ufficiale, senza «New paper»
            logo = f'<img class="project-logo" src="{meta["logo"]}" alt="{html.escape(meta["title"])} logo">' if meta.get("logo") else ""
            image = ""
            if folder == "news" and meta.get("image") and exists(meta["image"]):
                image = f'<figure class="hero"><img src="{meta["image"]}" alt="{html.escape(meta.get("alt", ""))}"></figure>'
            sub = f'<p class="sub">{html.escape(meta["subtitle"])}</p>' if meta.get("subtitle") else ""
            link = f'<p><a href="{meta["website"]}">Project website</a></p>' if meta.get("website") else ""
            html_body = f"""
<article class="single">
  <p class="kicker">{html.escape(kicker_text)}</p>
  <h1>{html.escape(page_title)}</h1>
  {sub}
  {logo}
  {image}
  {render_body(meta, body)}
  {link}
  {citation_box(meta) if folder == "publications" else ""}
  {funding_box(meta)}
</article>"""
            description = meta.get("subtitle") or (snippet(body) if meta.get("format") != "html" else "")
            write(
                f"{folder}/{meta['slug']}/index.html",
                wrap(f"{page_title} | {SITE['name']}", html_body, description, f"/{folder}/{meta['slug']}/", og_image(meta, meta["slug"], ROOT)),
            )

    # Reindirizzamenti dai vecchi indirizzi WordPress (redirects.json, prodotto da tools/import_wp.py): GitHub Pages non ha
    # redirect del server, quindi ogni vecchio indirizzo diventa una piccola pagina che rimanda al nuovo.
    redirects_file = ROOT / "redirects.json"
    made = 0
    if redirects_file.exists():
        for old, new in json.loads(redirects_file.read_text(encoding="utf-8")).items():
            index = OUT / old.strip("/") / "index.html"
            if index.exists():  # non si sovrascrive una pagina vera
                continue
            # href e src con percorso dalla radice ricevono il prefisso in write(); nel meta refresh va messo a mano.
            write(
                f"{old.strip('/')}/index.html",
                f'<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>Page moved</title>\n'
                f'<meta name="robots" content="noindex">\n<meta http-equiv="refresh" content="0; url={SITE_BASE}{new}">\n'
                f'<link rel="canonical" href="{new}">\n</head>\n<body>\n'
                f'<p>This page has moved to <a href="{new}">the new address</a>.</p>\n</body>\n</html>\n',
            )
            made += 1
        print(f"Reindirizzamenti creati: {made}")

    total = sum(len(v) for v in data.values())
    print(f"Sito costruito in {OUT} ({total} contenuti: " + ", ".join(f"{k} {len(v)}" for k, v in data.items()) + ")")
    if excluded_italian:
        print(f"Esclusi dal sito perché in italiano (lang: it): {len(excluded_italian)}")
    if suspect_italian:
        print("ATTENZIONE, testo che sembra italiano e non è escluso (il sito è solo in inglese):")
        for name in suspect_italian:
            print("  ", name)
    if missing_media:
        (ROOT / "tools" / "media_missing.txt").write_text("\n".join(sorted(missing_media)) + "\n", encoding="utf-8")
        print(f"Attenzione: {len(missing_media)} immagini citate non sono in docs/media/ (elenco in tools/media_missing.txt)")


if __name__ == "__main__":
    build()
