"""Fix normalize to strip ALL matching suffixes (no break) and re-run matching."""
import json
import re
import unicodedata
from pathlib import Path

from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parent.parent
MAP_PATH = ROOT / "data" / "fii_name_ticker_map.json"
OUT_PATH = ROOT / "data" / "fii_emissor_ticker_map.json"

def strip_accents(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))

def normalize(name):
    n = strip_accents(name.upper())
    n = re.sub(r'\s+', ' ', n).strip()
    prev = None
    while prev != n:
        prev = n
        for suffix in [
            " DE RESPONSABILIDADE LIMITADA",
            " - RESPONSABILIDADE LIMITADA - FII", " - RESPONSABILIDADE LIMITADA",
            " RESPONSABILIDADE LIMITADA - FII", " RESPONSABILIDADE LIMITADA",
            " FUNDO DE INVESTIMENTO IMOBILIARIO DE RESPONSABILIDADE LIMITADA",
            " FUNDO DE INVESTIMENTO IMOBILIARIO RESPONSABILIDADE LIMITADA",
            " FUNDO DE INVESTIMENTO IMOBILIARIO - RESPONSABILIDADE LIMITADA",
            " FUNDO DE INVESTIMENTO IMOBILIARIO EXCLUSIVO RESPONSABILIDADE LIMITADA",
            " - FUNDO DE INVESTIMENTO IMOBILIARIO - RESPONSABILIDADE LIMITADA",
            " FUNDO DE INVESTIMENTO IMOBILIARIO -",
            " - FUNDO DE INVESTIMENTO IMOBILIARIO",
            " FUNDO DE INVESTIMENTO IMOBILIARIO FII",
            " FUNDO DE INVESTIMENTO IMOBILIARIO - FII",
            " FUNDO DE INVESTIMENTO IMOBILIARIO",
            " FUNDO DE INVESTIMENTO EM COTAS DE FUNDOS IMOBILIARIOS SUNO 30",
            " FUNDO DE INVESTIMENTO EM COTAS DE FUNDO DE INVESTIMENTO IMOBILIARIO",
            " FUNDO DE INVESTIMENTO EM COTAS DE FUNDOS IMOBILIARIOS",
            " - FII",
            " FII",
        ]:
            if n.endswith(suffix):
                n = n[:-len(suffix)].strip()
                break
        n = re.sub(r'\s*-\s*$', '', n).strip()
        n = re.sub(r'-FII\s*', '', n).strip()
    return n.strip()

# Load yfinance mapping
map_data = json.loads(MAP_PATH.read_text(encoding="utf-8"))
yf_map = {r["ticker"]: r for r in map_data if r.get("canonical")}

# Build normalized YF name dict
yf_norm_to_ticker: dict[str, str] = {}
for ticker, entry in yf_map.items():
    norm = normalize(entry["canonical"])
    if norm:
        yf_norm_to_ticker[norm] = ticker

# Manual verified overrides
VERIFIED = {
    "PATRIA RENDA URBANA": "HGRU11",
    "PATRIA LOG": "PATL11",
    "PATRIA MALLS": "PMLL11",
    "BRC RENDA CORPORATIVA": "FATN11",
    "CENTRO TEXTIL INTERNACIONAL": "CTXT11",
    "KILIMA": "KISU11",
    "XP LOG": "XPLG11",
    "MULTI SHOPPINGS": "MULT11",
}

def match_emissor(norm: str) -> str | None:
    if not norm:
        return None
    # 1. Exact match in yfinance names
    if norm in yf_norm_to_ticker:
        return yf_norm_to_ticker[norm]
    # 2. Manual verified overrides
    if norm in VERIFIED:
        return VERIFIED[norm]
    # 3. Contains match
    if len(norm) >= 6:
        norm_words = set(norm.split())
        for yfn, ticker in sorted(yf_norm_to_ticker.items(), key=lambda x: -len(x[0])):
            if yfn in norm or norm in yfn:
                shared = norm_words & set(yfn.split())
                sig = {w for w in shared if len(w) >= 4}
                if sig:
                    return ticker
    return None

# Get emissor names
db_path = ROOT / "data" / "btg_intelligence.db"
engine = create_engine(f"sqlite:///{db_path}")

with engine.connect() as conn:
    rows = conn.execute(text("""
        SELECT DISTINCT o.emissor
        FROM ofertas o
        WHERE o.metadata_json LIKE '%cvm_fii_cadastro_codigo%'
        AND o.emissor IS NOT NULL AND o.emissor != ''
        ORDER BY o.emissor
    """))
    emissor_names = [row[0] for row in rows]

print(f"Matching {len(emissor_names)} emissor names...")
matches = {}
unmatched = []

for emissor in emissor_names:
    norm = normalize(emissor)
    ticker = match_emissor(norm)
    if ticker:
        matches[emissor] = ticker
        mt = "exact" if norm in yf_norm_to_ticker else "manual"
        print(f"  OK [{norm[:50]:50s}] -> {ticker} [{mt}]")
    else:
        unmatched.append(emissor)
        print(f"  .. [{norm[:50]:50s}] -> no match")

OUT_PATH.write_text(json.dumps(matches, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"\nMatched: {len(matches)}/{len(emissor_names)}")
print(f"Unmatched: {len(unmatched)}")
