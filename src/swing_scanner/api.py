"""HTTP API for the dashboard. Broker access is read-only and server-side."""
from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import threading
import time
from urllib.parse import urlencode
from pathlib import Path
from typing import Literal
from fastapi.staticfiles import StaticFiles

import pandas as pd
import requests
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from . import ledger
from .config import load_config
from .market import market_snapshot, trending_news
from .news_matching import headline_mentions_symbol, instrument_names
from .quotes import latest_prices
from .portfolio_movers import daily_movers, recent_mover_news
from .equity_metadata import equity_metadata
from .stock_analysis import chart_data, fundamentals, yahoo_symbol

app = FastAPI(title="Personal Equity Manager")
cfg = load_config()
lock = threading.Lock()
jobs: dict[str, dict] = {}
sessions: dict[str, dict] = {}
pending: dict[str, float] = {}
handoffs: dict[str, tuple[str, float]] = {}


@app.middleware("http")
async def protect_dashboard(request: Request, call_next):
    from fastapi.responses import JSONResponse
    protected = ("/api/scans", "/api/history", "/api/scan", "/api/portfolio", "/api/stock", "/api/access")
    if any(request.url.path == p or request.url.path.startswith(p + "/") for p in protected):
        password = os.getenv("DASHBOARD_PASSWORD", "")
        if password and not hmac.compare_digest(request.headers.get("x-desk-key", ""), password):
            return JSONResponse({"detail": "Dashboard password required."}, status_code=401)
        if not password and os.getenv("RAILWAY_ENVIRONMENT"):
            return JSONResponse({"detail": "Configure DASHBOARD_PASSWORD on Railway."}, status_code=503)
    return await call_next(request)


app.add_middleware(CORSMiddleware, allow_origins=os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").split(","),
                   allow_credentials=False, allow_methods=["GET", "POST"],
                   allow_headers=["Content-Type", "Authorization", "X-Desk-Key"])


@app.post("/api/access")
def access():
    return {"ok": True}


def records(frame: pd.DataFrame) -> list[dict]:
    import json
    return json.loads(frame.to_json(orient="records", date_format="iso"))


def session(request: Request) -> dict:
    bearer = request.headers.get("authorization", "")
    sid = bearer[7:] if bearer.startswith("Bearer ") else request.cookies.get("desk_session", "")
    value = sessions.get(sid)
    if not value or value["expires"] < time.time():
        raise HTTPException(401, "Connect your Zerodha account first.")
    return value


@app.get("/api/health")
def health():
    return {"ok": True, "zerodha_configured": bool(os.getenv("KITE_API_KEY") and os.getenv("KITE_API_SECRET"))}


@app.get("/api/ready")
def readiness():
    if not os.getenv("DATABASE_URL"):
        raise HTTPException(503, "PostgreSQL is not configured.")
    try:
        from contextlib import closing
        with closing(ledger.connect(cfg)) as db:
            db.execute("SELECT 1").fetchone()
    except Exception as exc:
        raise HTTPException(503, "Database unavailable.") from exc
    return {"database": "connected"}


@app.get("/api/market")
def market():
    return records(market_snapshot())


@app.get("/api/news")
def news():
    try:
        return trending_news()
    except requests.RequestException as exc:
        raise HTTPException(503, "News provider unavailable") from exc


@app.get("/api/scans")
def scans():
    return ledger.scans(cfg)


@app.get("/api/history")
def history():
    return ledger.history(cfg)



@app.get("/api/history/monthly")
def monthly_history():
    return ledger.monthly_history(cfg)


@app.get("/api/history/prices")
def history_prices(request: Request):
    rows = ledger.history(cfg)
    token = ""
    try:
        token = session(request)["token"]
    except HTTPException:
        pass  # Public market data remains available without a Kite session.
    return latest_prices([r["symbol"] for r in rows], os.getenv("KITE_API_KEY", ""), token)


@app.post("/api/history/refresh")
def refresh_history():
    try:
        return {"updated": ledger.refresh_outcomes(cfg)}
    except Exception as exc:
        raise HTTPException(503, "Price refresh failed. Try again later.") from exc


def execute_scan(job: str, update: bool):
    try:
        day = ledger.temporary_scan(cfg)
        ledger.refresh_outcomes(cfg)
        jobs[job] = {"status": "done", "date": day}
    except Exception as exc:
        jobs[job] = {"status": "error", "message": str(exc)}


@app.post("/api/scan")
def start_scan():
    with lock:
        for job, state in jobs.items():
            if state["status"] == "running":
                return {"job": job}
        job = secrets.token_hex(12)
        jobs.clear()
        jobs[job] = {"status": "running"}
        threading.Thread(target=execute_scan, args=(job, True), daemon=True).start()
    return {"job": job}


@app.get("/api/scan/{job}")
def scan_status(job: str):
    if job not in jobs:
        raise HTTPException(404, "Job not found")
    return jobs[job]


@app.get("/api/zerodha/login")
def login(response: Response):
    key = os.getenv("KITE_API_KEY")
    if not key or not os.getenv("KITE_API_SECRET"):
        raise HTTPException(503, "Configure Kite API credentials on the server.")
    state = secrets.token_urlsafe(32)
    pending[state] = time.time() + 600
    response.set_cookie("kite_state", state, httponly=True, secure=os.getenv("COOKIE_SECURE", "true") == "true", samesite="lax", max_age=600)
    return {"url": "https://kite.zerodha.com/connect/login?" + urlencode({"api_key": key, "v": 3, "redirect_params": urlencode({"state": state})})}


@app.get("/api/zerodha/start")
def start_login():
    response = Response()
    data = login(response)
    redirect = RedirectResponse(data["url"])
    redirect.raw_headers.extend((k, v) for k, v in response.raw_headers if k == b"set-cookie")
    return redirect


@app.post("/api/zerodha/exchange")
def exchange(payload: dict):
    code = payload.get("code", "")
    entry = handoffs.pop(code, None)
    if not entry or entry[1] < time.time():
        raise HTTPException(401, "Login handoff expired. Connect again.")
    return {"session": entry[0]}


@app.get("/api/zerodha/callback")
def callback(request: Request, request_token: str = "", state: str = ""):
    cookie = request.cookies.get("kite_state", "")
    if not state or not hmac.compare_digest(state, cookie) or pending.pop(state, 0) < time.time() or not request_token:
        raise HTTPException(400, "Invalid login state. Start login again.")
    key, secret = os.getenv("KITE_API_KEY", ""), os.getenv("KITE_API_SECRET", "")
    checksum = hashlib.sha256((key + request_token + secret).encode()).hexdigest()
    try:
        res = requests.post("https://api.kite.trade/session/token", headers={"X-Kite-Version": "3"},
                            data={"api_key": key, "request_token": request_token, "checksum": checksum}, timeout=15)
        res.raise_for_status()
        token = res.json()["data"]["access_token"]
    except (requests.RequestException, KeyError, ValueError) as exc:
        raise HTTPException(502, "Kite login failed. Start login again.") from exc
    sid = secrets.token_urlsafe(32)
    sessions[sid] = {"token": token, "expires": time.time() + 12 * 3600}
    code = secrets.token_urlsafe(32)
    handoffs[code] = (sid, time.time() + 60)
    frontend = os.getenv("FRONTEND_URL", os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").split(",")[0])
    response = RedirectResponse(frontend.rstrip("/") + "/#kite_code=" + code)
    response.delete_cookie("kite_state")
    response.set_cookie("desk_session", sid, httponly=True, secure=os.getenv("COOKIE_SECURE", "true") == "true", samesite=os.getenv("COOKIE_SAMESITE", "lax"), max_age=43200)
    return response


@app.get("/api/portfolio")
def portfolio(request: Request):
    token = session(request)["token"]
    headers = {"X-Kite-Version": "3", "Authorization": f"token {os.getenv('KITE_API_KEY')}:{token}"}
    try:
        result = {}
        for name, path in (("holdings", "/portfolio/holdings"), ("positions", "/portfolio/positions"), ("profile", "/user/profile")):
            res = requests.get("https://api.kite.trade" + path, headers=headers, timeout=15)
            if res.status_code in (401, 403):
                raise HTTPException(401, "Kite session expired. Connect again.")
            res.raise_for_status()
            result[name] = res.json()["data"]
        return result
    except (requests.RequestException, KeyError, ValueError) as exc:
        raise HTTPException(502, "Kite is unavailable.") from exc



@app.post("/api/portfolio/metadata")
def portfolio_metadata(request: Request, payload: dict):
    session(request)
    symbols = payload.get("symbols")
    if not isinstance(symbols, list) or len(symbols) > 100:
        raise HTTPException(400, "Provide at most 100 symbols.")
    return equity_metadata(symbols)


def classify_headline(title: str) -> tuple[str, list[str]]:
    words = title.lower()
    positive = ["profit rises", "profit growth", "beats estimates", "upgrade", "buyback", "dividend", "wins order", "surge", "rallies"]
    negative = ["loss widens", "profit falls", "downgrade", "fraud", "probe", "slump", "plunges", "misses estimates", "falls"]
    pos = sum(term in words for term in positive)
    neg = sum(term in words for term in negative)
    events = {"Earnings": ("results", "profit", "earnings"), "Dividend": ("dividend",), "Buyback": ("buyback",),
              "Regulatory": ("sebi", "probe", "regulat"), "Analyst": ("upgrade", "downgrade", "rating"),
              "Corporate action": ("merger", "acquisition", "split"), "Management": ("ceo", "resigns", "appoint"),
              "Order": ("order", "contract")}
    return ("Positive" if pos > neg else "Negative" if neg > pos else "Neutral",
            [label for label, terms in events.items() if any(term in words for term in terms)])


@app.get("/api/portfolio/news")
def portfolio_news(request: Request):
    holdings = portfolio(request)["holdings"]
    token = session(request)["token"]
    try:
        headlines = trending_news(40)
    except requests.RequestException as exc:
        raise HTTPException(503, "News provider unavailable") from exc
    exchanges = {h.get("exchange", "NSE") for h in holdings}
    names = {exchange: instrument_names(exchange, os.getenv("KITE_API_KEY", ""), token)
             for exchange in exchanges}
    items = []
    for item in headlines:
        title = item["title"]
        suffix = " - " + item.get("source", "")
        if item.get("source") and title.endswith(suffix):
            title = title[:-len(suffix)]
        for holding in holdings:
            symbol = holding["tradingsymbol"]
            exchange = holding.get("exchange", "NSE")
            company = names.get(exchange, {}).get(symbol, "")
            if headline_mentions_symbol(title, symbol, company, exchange):
                rating, events = classify_headline(title)
                items.append({**item, "symbol": symbol, "rating": rating, "events": events})
    return items


@app.get("/api/portfolio/movers")
def portfolio_movers(request: Request):
    holdings = portfolio(request)["holdings"]
    token = session(request)["token"]
    movers = daily_movers(holdings)
    exchanges = {h.get("exchange", "NSE") for h in movers.values() if h}
    names = {exchange: instrument_names(exchange, os.getenv("KITE_API_KEY", ""), token)
             for exchange in exchanges}

    try:
        headlines = trending_news(40)
        news_available = True
    except requests.RequestException:
        headlines = []
        news_available = False

    def detail(holding):
        if not holding:
            return None
        symbol = holding["tradingsymbol"]
        exchange = holding.get("exchange", "NSE")
        company = names.get(exchange, {}).get(symbol, "")
        related = recent_mover_news(headlines, symbol, company, exchange)
        return {"symbol": symbol, "exchange": exchange, "day_change_percentage": holding["day_change_percentage"],
                "headlines": related, "news_available": news_available}

    return {key: detail(holding) for key, holding in movers.items()}



@app.get("/api/stock/{symbol}/chart")
def stock_chart(symbol: str, exchange: Literal["NSE", "BSE"] = "NSE"):
    try:
        yahoo_symbol(symbol, exchange)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    try:
        return chart_data(symbol, exchange)
    except Exception as exc:
        raise HTTPException(503, "Chart data is currently unavailable.") from exc


@app.get("/api/stock/{symbol}/fundamentals")
def stock_fundamentals(symbol: str, exchange: Literal["NSE", "BSE"] = "NSE"):
    try:
        yahoo_symbol(symbol, exchange)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    try:
        return fundamentals(symbol, exchange)
    except Exception as exc:
        raise HTTPException(503, "Fundamentals are currently unavailable.") from exc



dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
