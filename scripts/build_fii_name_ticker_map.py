"""Build a name->ticker mapping for FIIs using yfinance.

1. Fetches all tickers from Fundamentus fii_resultado.php
2. For each ticker, gets the fund name from yfinance info
3. Saves mapping as JSON for use during enrichment
"""
import asyncio
import concurrent.futures
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MAP_PATH = ROOT / "data" / "fii_name_ticker_map.json"

async def get_fundamentus_tickers() -> list[str]:
    import httpx
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        "Accept": "text/html,application/xhtml+xml",
    }
    async with httpx.AsyncClient(timeout=30, follow_redirects=True) as c:
        r = await c.get("https://www.fundamentus.com.br/fii_resultado.php", headers=headers)
        r.raise_for_status()
        links = re.findall(r'<a\s+href="[^"]*papel=([A-Z0-9]+)"', r.text)
        tickers = []
        for t in links:
            if re.match(r"^[A-Z]{4}11?$", t) and t not in tickers:
                tickers.append(t)
        return tickers

def get_yf_name(ticker: str) -> dict:
    try:
        import yfinance as yf
        tk = yf.Ticker(f"{ticker}.SA")
        info = tk.info
        long_name = info.get("longName") or info.get("shortName") or ""
        short_name = info.get("shortName", "")
        sector = info.get("sector", "")
        industry = info.get("industry", "")
        quote_type = info.get("quoteType", "")

        if long_name:
            canonical = re.sub(r'\s+', ' ', long_name.strip()).upper()
        else:
            canonical = ""

        return {
            "ticker": ticker,
            "longName": long_name,
            "shortName": short_name,
            "canonical": canonical,
            "sector": sector,
            "industry": industry,
            "quoteType": quote_type,
        }
    except Exception as e:
        return {"ticker": ticker, "error": str(e)[:100]}

def main():
    print("Building FII name->ticker mapping...")

    # Load existing mapping
    results = []
    if MAP_PATH.exists():
        data = json.loads(MAP_PATH.read_text(encoding="utf-8"))
        if isinstance(data, list):
            results = data
        print(f"Loaded {len(results)} existing entries")

    already_have = {r["ticker"] for r in results if isinstance(r, dict) and r.get("ticker")}

    # Get all tickers from Fundamentus
    tickers = asyncio.run(get_fundamentus_tickers())
    print(f"Got {len(tickers)} tickers from Fundamentus")

    to_fetch = [t for t in tickers if t not in already_have]
    print(f"Already have: {len(already_have)}, need to fetch: {len(to_fetch)}")

    if to_fetch:
        batch_size = 20
        n_batches = (len(to_fetch) - 1) // batch_size + 1

        for i in range(0, len(to_fetch), batch_size):
            batch = to_fetch[i:i+batch_size]
            batch_num = i // batch_size + 1

            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as ex:
                for r in ex.map(get_yf_name, batch):
                    results.append(r)

            # Save progress every batch
            MAP_PATH.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

            with_names = sum(1 for r in results if r.get("canonical"))
            print(f"  Batch {batch_num}/{n_batches}: {len(batch)} tickers ({with_names} with names so far)")

    with_names = [r for r in results if r.get("canonical")]
    print(f"\nDone! {len(with_names)}/{len(results)} tickers with names")
    print(f"Mapping saved to {MAP_PATH}")

if __name__ == "__main__":
    main()
