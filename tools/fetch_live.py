"""Scarica le pagine LIVE da link riservati e le mette dove build.py le cerca.

Uso (solo nel workflow, prima di build.py):
    LIVE_DASHBOARD_URL=<link> IRIDE_URL=<link> python -I tools/fetch_live.py

Due pagine, ciascuna con il proprio link in un secret del repository (mai nel codice, mai stampato):
- dashboard  (LIVE_DASHBOARD_URL) -> static/live/app/index.html (nel repository, resta come copia di riserva);
- IRIDE      (IRIDE_URL)          -> .private/iride/index.html (fuori dal repository, che è pubblico: la copia di
  riserva è la cache di GitHub Actions, vedi pages.yml).
Se la variabile manca, se il download fallisce o se il file non supera i controlli, NON si scrive nulla: resta la
copia precedente e lo script esce con 0 (il sito si pubblica comunque), stampando un avviso. Solo libreria standard.
"""
import os
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIMEOUT = 30
# Parole che non devono comparire in nessuna pagina scaricata (confronto in minuscolo).
FORBIDDEN = ("niccoli", "cruscotto_progetti", "hpo_repeat", "gherardo", "unifi", "gmail", "dropbox", "c:\\")

PAGES = (
    {
        "name": "LIVE dashboard",
        "env": "LIVE_DASHBOARD_URL",
        "target": ROOT / "static" / "live" / "app" / "index.html",
        "title": "The geoLAB at work",
        "min": 100_000, "max": 600_000,
        "forbidden": FORBIDDEN,
        "required": (),
    },
    {
        "name": "IRIDE page",
        "env": "IRIDE_URL",
        "target": ROOT / ".private" / "iride" / "index.html",
        "title": "IRIDE scene map",
        "min": 500_000, "max": 8_000_000,  # oggi circa 3,4 MB (miniature incluse)
        "forbidden": FORBIDDEN + ("file://", "l:/", "name_check", "dashboard.html"),
        "required": ('<meta name="robots" content="noindex',),  # la pagina deve dichiarare noindex
    },
)


def direct(url):
    """Un link di condivisione Dropbox diventa un download diretto (dl=1)."""
    parts = urllib.parse.urlsplit(url)
    if parts.netloc.endswith("dropbox.com"):
        query = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query) if k not in ("dl", "raw")] + [("dl", "1")]
        parts = parts._replace(query=urllib.parse.urlencode(query))
    return urllib.parse.urlunsplit(parts)


BASE64 = re.compile(r"[a-z0-9+/=]{200,}")  # in minuscolo: una lunga sequenza senza spazi né punteggiatura è un'immagine


def senza_immagini(low):
    """Toglie le immagini incorporate (lunghe sequenze base64, con o senza prefisso data:image/): non sono testo, e in
    minuscolo una parola vietata potrebbe comparire per caso in qualche milione di caratteri."""
    return BASE64.sub(" ", low)


def problems(data, page):
    """Elenco dei motivi per cui il file scaricato non va pubblicato (vuoto se è a posto)."""
    out = []
    if not page["min"] <= len(data) <= page["max"]:
        out.append(f"size {len(data)} bytes outside {page['min']}-{page['max']}")
    text = data.decode("utf-8", errors="replace")
    if not text.lstrip().lower().startswith("<!doctype html"):
        out.append("not an HTML page")
    if f"<title>{page['title']}</title>" not in text:
        out.append(f"title is not '{page['title']}'")
    low = senza_immagini(text.lower())
    out += [f"contains forbidden text '{w}'" for w in page["forbidden"] if w in low]
    out += [f"missing required text '{w}'" for w in page["required"] if w not in low]
    return out


def fetch(page):
    label = page["name"]
    url = os.environ.get(page["env"], "").strip()
    if not url:
        print(f"{label}: {page['env']} not set, keeping the previous copy.")
        return
    try:
        req = urllib.request.Request(direct(url), headers={"User-Agent": "geolab-site-build"})
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = resp.read(page["max"] + 1)
    except Exception as exc:  # il testo dell'errore può contenere il link: non stamparlo
        print(f"::warning::{label}: download failed ({type(exc).__name__}), keeping the previous copy.")
        return
    bad = problems(data, page)
    if bad:
        print(f"::warning::{label}: downloaded file rejected (" + "; ".join(bad) + "), keeping the previous copy.")
        return
    page["target"].parent.mkdir(parents=True, exist_ok=True)
    page["target"].write_bytes(data)
    print(f"{label} updated ({len(data)} bytes).")


def main():
    for page in PAGES:
        fetch(page)
    return 0


if __name__ == "__main__":
    sys.exit(main())
