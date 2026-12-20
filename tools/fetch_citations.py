"""Aggiorna il numero di citazioni di ogni articolo (pagine di content/publications/ con `doi:`) da OpenAlex.

Uso (workflow, prima di build.py): python -I tools/fetch_citations.py
Scrive .private/citations.json ({"doi": {"count": N, "by_year": {...}, "percentile": 0-1, "fwci": x}, "_updated": "AAAA-MM-GG"});
build.py lo legge: «Cited by N» nell'elenco, grafico per anno e percentile nella pagina di ogni articolo.
OpenAlex è gratuito e non richiede chiavi; il conteggio è in genere più alto di quello di Crossref e più basso di Google
Scholar. Se la richiesta fallisce o la risposta non è credibile, NON si scrive nulla (resta la copia precedente, che il
workflow ripristina dalla cache) e lo script esce con 0. Solo libreria standard; nessun dato personale va in rete: solo DOI.
"""
import datetime
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / ".private" / "citations.json"
API = "https://api.openalex.org/works"


def dois():
    found = set()
    for path in (ROOT / "content" / "publications").glob("*.md"):
        m = re.search(r"^doi:\s*(10\.\S+)\s*$", path.read_text(encoding="utf-8"), re.M)
        if m:
            found.add(m.group(1).lower())
    return sorted(found)


def get_json(url, attempts=4):
    """Risposta JSON di OpenAlex con qualche ripetizione (errori momentanei: 429, 5xx, rete); None se non risponde.
    Il codice dell'errore va nel registro del workflow."""
    for attempt in range(1, attempts + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "geolab-site-build"})
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            reason = f"HTTP {exc.code}"
            retry = exc.code == 429 or exc.code >= 500
        except Exception as exc:
            reason = type(exc).__name__
            retry = True
        print(f"Citations: attempt {attempt} of {attempts} failed ({reason}).")
        if not retry or attempt == attempts:
            return None
        time.sleep(3 * attempt)


def main():
    wanted = dois()
    if not wanted:
        print("Citations: no DOI found.")
        return 0
    counts = {}
    for i in range(0, len(wanted), 40):
        chunk = wanted[i:i + 40]
        query = urllib.parse.urlencode({"filter": "doi:" + "|".join(chunk), "per-page": 50, "select": "doi,cited_by_count,counts_by_year,citation_normalized_percentile,fwci"})
        data = get_json(f"{API}?{query}")
        if data is None:
            print("::warning::Citations: OpenAlex request failed, keeping the previous counts.")
            return 0
        for work in data.get("results", []):
            doi = (work.get("doi") or "").replace("https://doi.org/", "").lower()
            if doi in chunk and isinstance(work.get("cited_by_count"), int) and work["cited_by_count"] >= 0:
                entry = {"count": work["cited_by_count"],
                         "by_year": {str(y["year"]): y["cited_by_count"] for y in work.get("counts_by_year") or []
                                     if isinstance(y.get("year"), int) and isinstance(y.get("cited_by_count"), int)}}
                pct = (work.get("citation_normalized_percentile") or {}).get("value")
                if isinstance(pct, (int, float)) and 0 <= pct <= 1:
                    entry["percentile"] = round(pct, 4)
                if isinstance(work.get("fwci"), (int, float)):
                    entry["fwci"] = round(work["fwci"], 2)
                counts[doi] = entry
    if len(counts) < len(wanted) // 2:  # risposta incompleta: non si sovrascrive
        print(f"::warning::Citations: only {len(counts)} of {len(wanted)} DOIs found, keeping the previous counts.")
        return 0
    counts["_updated"] = datetime.date.today().isoformat()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(counts, indent=1), encoding="utf-8")
    print(f"Citations updated for {len(counts) - 1} of {len(wanted)} articles.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
