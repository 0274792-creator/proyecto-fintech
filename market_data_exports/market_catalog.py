"""MarketLens asset discovery and descriptive historical mover rankings.

Local development feature. Yahoo Finance/yfinance is not a licensed commercial feed.
"""

from __future__ import annotations

from datetime import datetime, timezone
from functools import lru_cache
import math
import re
import threading
import time

import yfinance as yf

# Conservative symbol syntax: never pass arbitrary text or multiple symbols as one quote.
SYMBOL_PATTERN = re.compile(r"^[A-Za-z0-9^][A-Za-z0-9.^_=-]{0,24}$")
SEARCH_TYPES = {"EQUITY", "ETF", "INDEX", "MUTUALFUND"}
MAX_SELECTED_ASSETS = 5

# Yahoo Finance predefined stock screeners (U.S. equities, with provider-side filters).
# This is a dynamic provider ranking, not a complete global exchange feed.
TRENDING_TYPES = {
    "active": {"query": "most_actives", "label": "Más negociadas"},
    "gainers": {"query": "day_gainers", "label": "Mayores subidas"},
    "losers": {"query": "day_losers", "label": "Mayores caídas"},
}
TRENDING_CACHE_SECONDS = 300
_cache = {}
_cache_lock = threading.Lock()


def valid_symbol(value: str) -> bool:
    return isinstance(value, str) and bool(SYMBOL_PATTERN.fullmatch(value))


@lru_cache(maxsize=128)
def search_assets(term: str) -> list[dict]:
    """Search by ticker or name. Only return recognizable quote types and safe symbols."""
    term = term.strip()
    if len(term) < 2 or len(term) > 64:
        raise ValueError("Escribe de 2 a 64 caracteres para buscar un activo.")
    raw_quotes = yf.Search(term, max_results=18, news_count=0, lists_count=0,
                           include_cb=False, include_research=False, timeout=10).quotes
    matches = []
    seen = set()
    for quote in raw_quotes or []:
        if not isinstance(quote, dict):
            continue
        symbol = str(quote.get("symbol", "")).strip().upper()
        qtype = str(quote.get("quoteType", "")).upper()
        if not valid_symbol(symbol) or qtype not in SEARCH_TYPES or symbol in seen:
            continue
        seen.add(symbol)
        matches.append({
            "symbol": symbol,
            "name": str(quote.get("shortname") or quote.get("longname") or symbol)[:100],
            "type": qtype,
            "exchange": str(quote.get("exchDisp") or quote.get("exchange") or "")[:60],
        })
    return matches[:12]






# Lista editorial de navegación, NO un ranking dinámico ni garantía de cotización.
# El buscador remoto sigue admitiendo símbolos fuera de estas sugerencias.
FEATURED_GROUPS = {
    'usa': {'label': 'Acciones de EE. UU.', 'assets': [
        ('AAPL', 'Apple'),
        ('MSFT', 'Microsoft'),
        ('NVDA', 'NVIDIA'),
        ('AMZN', 'Amazon'),
        ('GOOGL', 'Alphabet (Google)'),
        ('META', 'Meta Platforms'),
        ('TSLA', 'Tesla'),
        ('BRK-B', 'Berkshire Hathaway B'),
        ('AVGO', 'Broadcom'),
        ('JPM', 'JPMorgan Chase'),
        ('V', 'Visa'),
        ('MA', 'Mastercard'),
        ('WMT', 'Walmart'),
        ('COST', 'Costco'),
        ('NFLX', 'Netflix'),
        ('AMD', 'AMD'),
        ('CRM', 'Salesforce'),
        ('ORCL', 'Oracle'),
        ('ADBE', 'Adobe'),
        ('INTU', 'Intuit'),
        ('NOW', 'ServiceNow'),
        ('PLTR', 'Palantir'),
        ('UBER', 'Uber'),
        ('ABNB', 'Airbnb'),
        ('DIS', 'Disney'),
        ('KO', 'Coca-Cola'),
        ('PEP', 'PepsiCo'),
        ('MCD', "McDonald's"),
        ('NKE', 'Nike'),
        ('PG', 'Procter & Gamble'),
        ('JNJ', 'Johnson & Johnson'),
        ('PFE', 'Pfizer'),
        ('MRK', 'Merck'),
        ('ABBV', 'AbbVie'),
        ('LLY', 'Eli Lilly'),
        ('UNH', 'UnitedHealth'),
        ('XOM', 'Exxon Mobil'),
        ('CVX', 'Chevron'),
        ('CAT', 'Caterpillar'),
        ('GE', 'GE Aerospace'),
        ('BA', 'Boeing'),
        ('HON', 'Honeywell'),
        ('IBM', 'IBM'),
        ('QCOM', 'Qualcomm'),
        ('TXN', 'Texas Instruments'),
        ('AMAT', 'Applied Materials'),
        ('MU', 'Micron Technology'),
        ('LRCX', 'Lam Research'),
        ('GS', 'Goldman Sachs'),
        ('MS', 'Morgan Stanley'),
        ('BAC', 'Bank of America'),
        ('C', 'Citigroup'),
        ('SCHW', 'Charles Schwab'),
        ('T', 'AT&T'),
        ('VZ', 'Verizon'),
    ]},
    'internacional': {'label': 'Internacionales (listadas en EE. UU.)', 'assets': [
        ('TSM', 'Taiwan Semiconductor'),
        ('ASML', 'ASML Holding'),
        ('SAP', 'SAP'),
        ('NVO', 'Novo Nordisk'),
        ('NVS', 'Novartis'),
        ('AZN', 'AstraZeneca'),
        ('SNY', 'Sanofi'),
        ('SONY', 'Sony Group'),
        ('TM', 'Toyota Motor'),
        ('HMC', 'Honda Motor'),
        ('BABA', 'Alibaba'),
        ('PDD', 'PDD Holdings'),
        ('JD', 'JD.com'),
        ('BIDU', 'Baidu'),
        ('SHOP', 'Shopify'),
        ('MELI', 'MercadoLibre'),
        ('SE', 'Sea Limited'),
        ('NU', 'Nu Holdings'),
        ('UBS', 'UBS Group'),
        ('RIO', 'Rio Tinto'),
        ('BHP', 'BHP Group'),
    ]},
    'mexico': {'label': 'Bolsa Mexicana (símbolos MX)', 'assets': [
        ('AMXL.MX', 'América Móvil'),
        ('WALMEX.MX', 'Walmart de México'),
        ('FEMSAUBD.MX', 'FEMSA'),
        ('BIMBOA.MX', 'Grupo Bimbo'),
        ('GFNORTEO.MX', 'Grupo Financiero Banorte'),
        ('CEMEXCPO.MX', 'Cemex'),
        ('GMEXICOB.MX', 'Grupo México'),
        ('GAPB.MX', 'Grupo Aeroportuario del Pacífico'),
        ('ASURB.MX', 'Grupo Aeroportuario del Sureste'),
        ('KIMBERA.MX', 'Kimberly-Clark de México'),
        ('AC.MX', 'Arca Continental'),
        ('ALFAA.MX', 'Alfa'),
        ('ORBIA.MX', 'Orbia'),
        ('VESTA.MX', 'Corporación Inmobiliaria Vesta'),
        ('BBAJIOO.MX', 'Banco del Bajío'),
        ('PINFRA.MX', 'Pinfra'),
        ('FUNO11.MX', 'Fibra Uno'),
    ]},
    'etf': {'label': 'ETF populares', 'assets': [
        ('SPY', 'SPDR S&P 500 ETF'),
        ('VOO', 'Vanguard S&P 500 ETF'),
        ('IVV', 'iShares Core S&P 500 ETF'),
        ('QQQ', 'Invesco QQQ'),
        ('QQQM', 'Invesco NASDAQ 100 ETF'),
        ('VTI', 'Vanguard Total Stock Market ETF'),
        ('VT', 'Vanguard Total World Stock ETF'),
        ('VEA', 'Vanguard Developed Markets ETF'),
        ('VWO', 'Vanguard Emerging Markets ETF'),
        ('IWM', 'iShares Russell 2000 ETF'),
        ('DIA', 'SPDR Dow Jones ETF'),
        ('SCHD', 'Schwab U.S. Dividend Equity ETF'),
        ('VIG', 'Vanguard Dividend Appreciation ETF'),
        ('VYM', 'Vanguard High Dividend Yield ETF'),
        ('XLK', 'Technology Select Sector SPDR'),
        ('XLF', 'Financial Select Sector SPDR'),
        ('XLE', 'Energy Select Sector SPDR'),
        ('XLV', 'Health Care Select Sector SPDR'),
        ('XLY', 'Consumer Discretionary Select Sector SPDR'),
        ('XLP', 'Consumer Staples Select Sector SPDR'),
        ('XLI', 'Industrial Select Sector SPDR'),
        ('XLU', 'Utilities Select Sector SPDR'),
        ('XLC', 'Communication Services Select Sector SPDR'),
        ('GLD', 'SPDR Gold Shares'),
        ('IAU', 'iShares Gold Trust'),
        ('SLV', 'iShares Silver Trust'),
        ('TLT', 'iShares 20+ Year Treasury Bond ETF'),
        ('IEF', 'iShares 7-10 Year Treasury Bond ETF'),
        ('SHY', 'iShares 1-3 Year Treasury Bond ETF'),
        ('BND', 'Vanguard Total Bond Market ETF'),
        ('AGG', 'iShares Core U.S. Aggregate Bond ETF'),
        ('LQD', 'iShares Investment Grade Corporate Bond ETF'),
        ('HYG', 'iShares High Yield Corporate Bond ETF'),
        ('EEM', 'iShares Emerging Markets ETF'),
        ('ARKK', 'ARK Innovation ETF'),
        ('USO', 'United States Oil Fund'),
    ]},
    'indices': {'label': 'Índices de referencia', 'assets': [
        ('^GSPC', 'S&P 500'),
        ('^DJI', 'Dow Jones Industrial Average'),
        ('^IXIC', 'Nasdaq Composite'),
        ('^RUT', 'Russell 2000'),
        ('^VIX', 'CBOE Volatility Index'),
        ('^MXX', 'S&P/BMV IPC México'),
        ('^FTSE', 'FTSE 100'),
        ('^GDAXI', 'DAX alemán'),
        ('^N225', 'Nikkei 225'),
        ('^HSI', 'Hang Seng'),
        ('^BVSP', 'Ibovespa'),
        ('^STOXX50E', 'Euro STOXX 50'),
    ]},
}


def featured_assets(category: str = "all") -> dict:
    """Browse recognizable symbols by category without live-price claims."""
    if category != "all" and category not in FEATURED_GROUPS:
        raise ValueError("Categoría inválida.")
    groups = [{"id": "all", "label": "Todos", "count": sum(
        len(group["assets"]) for group in FEATURED_GROUPS.values()
    )}]
    groups.extend(
        {"id": key, "label": group["label"], "count": len(group["assets"])}
        for key, group in FEATURED_GROUPS.items()
    )
    assets = []
    for key, group in FEATURED_GROUPS.items():
        if category not in {"all", key}:
            continue
        assets.extend({
            "symbol": symbol,
            "name": name,
            "group": key,
        } for symbol, name in group["assets"] if valid_symbol(symbol))
    return {
        "category": category,
        "groups": groups,
        "count": len(assets),
        "items": assets,
        "note": (
            "Selección editorial de ejemplos para explorar; no es un ranking de "
            "popularidad o rentabilidad. Cada símbolo depende de la disponibilidad "
            "actual del proveedor. Utiliza Buscar para consultar otros activos."
        ),
    }


def _number(value):
    """Treat absent/invalid provider fields as unavailable, never as zero."""
    if value is None or isinstance(value, bool):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    return num if math.isfinite(num) else None


def _normalize_trending_quote(quote: dict) -> dict | None:
    if not isinstance(quote, dict):
        return None
    symbol = str(quote.get("symbol") or "").strip().upper()
    kind = str(quote.get("quoteType") or "EQUITY").upper()
    if not valid_symbol(symbol) or kind != "EQUITY":
        return None
    change = _number(quote.get("regularMarketChangePercent"))
    price = _number(quote.get("regularMarketPrice"))
    volume = _number(quote.get("regularMarketVolume"))
    timestamp = _number(quote.get("regularMarketTime"))
    observed_at = None
    if timestamp and 946684800 <= timestamp <= 4102444800:
        observed_at = datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat(timespec="seconds")
    return {
        "symbol": symbol,
        "name": str(quote.get("shortName") or quote.get("longName") or symbol)[:100],
        "change_pct": round(change, 3) if change is not None else None,
        "price": round(price, 4) if price is not None and price > 0 else None,
        "volume": int(volume) if volume is not None and volume >= 0 else None,
        "currency": str(quote.get("currency") or "")[:8],
        "observed_at": observed_at,
    }


def _fetch_trending(category: str) -> dict:
    query = TRENDING_TYPES[category]["query"]
    # Yahoo Finance applies thresholds for market cap, price and volume to these
    # screeners. Ranking is provider-selected, not all exchange-listed equities.
    raw = yf.screen(query, count=75)
    if not isinstance(raw, dict) or not isinstance(raw.get("quotes"), list):
        raise RuntimeError("El proveedor no devolvió un ranking válido.")

    items, seen = [], set()
    for quote in raw["quotes"]:
        item = _normalize_trending_quote(quote)
        if item is None or item["symbol"] in seen:
            continue
        # A ranking must show the metric that defines the ranking.
        if category == "active" and item["volume"] is None:
            continue
        if category != "active" and item["change_pct"] is None:
            continue
        seen.add(item["symbol"])
        items.append(item)

    if not items:
        raise RuntimeError("No hay datos utilizables del mercado en este momento.")
    if category == "active":
        items.sort(key=lambda item: (-item["volume"], item["symbol"]))
    elif category == "gainers":
        items.sort(key=lambda item: (-item["change_pct"], item["symbol"]))
    else:
        items.sort(key=lambda item: (item["change_pct"], item["symbol"]))
    observed = [item["observed_at"] for item in items if item["observed_at"]]
    return {
        "category": category,
        "label": TRENDING_TYPES[category]["label"],
        "market": "Acciones de Estados Unidos",
        "as_of": max(observed) if observed else None,
        "items": items[:30],
        "methodology": (
            "Selección dinámica del screener de Yahoo Finance para acciones de EE. UU., "
            "con filtros del proveedor (por ejemplo, capitalización, precio y volumen). "
            "Más negociadas se ordena por número de acciones transadas; subidas y caídas "
            "por cambio porcentual de la sesión. No incluye todos los mercados del mundo "
            "ni es un feed garantizado en tiempo real. Los datos pueden retrasarse."
        ),
    }


def market_trending(category: str = "active") -> dict:
    if category not in TRENDING_TYPES:
        raise ValueError("Categoría inválida: elige active, gainers o losers.")
    now = time.monotonic()
    with _cache_lock:
        cached = _cache.get(category)
        if cached and now - cached[0] < TRENDING_CACHE_SECONDS:
            return cached[1]
    result = _fetch_trending(category)
    with _cache_lock:
        _cache[category] = (time.monotonic(), result)
    return result
