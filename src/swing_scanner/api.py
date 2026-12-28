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
from fastapi.staticfiles import StaticFiles

import pandas as pd
import requests
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from .backtest import track_saved_signals
from .config import load_config
from .market import market_snapshot, trending_news
from .pipeline import update_all
from .scan import load_scan, run_scan, signal_dates

app = FastAPI(title="Swing Desk")
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").split(","),
                   allow_credentials=True, allow_methods=["GET", "POST"], allow_headers=["Content-Type"])
cfg = load_config()
lock = threading.Lock()
jobs: dict[str, dict] = {}
sessions: dict[str, dict] = {}
pending: dict[str, float] = {}


def records(frame: pd.DataFrame) -> list[dict]:
    import json
    return json.loads(frame.to_json(orient="records", date_format="iso"))


def session(request: Request) -> dict:
    value = sessions.get(request.cookies.get("desk_session", ""))
    if not value or value["expires"] < time.time():
        raise HTTPException(401, "Connect your Zerodha account first.")
    return value


@app.get("/api/health")
def health():
    return {"ok": True, "zerodha_configured": bool(os.getenv("KITE_API_KEY") and os.getenv("KITE_API_SECRET"))}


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
    return [{"date": day, "meta": load_scan(cfg, day)[0], "signals": records(load_scan(cfg, day)[1])}
            for day in signal_dates(cfg)]


@app.get("/api/history")
def history():
    return records(track_saved_signals(cfg))


def execute_scan(job: str, update: bool):
    try:
        if update:
            update_all(cfg)
        result = run_scan(cfg)
        jobs[job] = {"status": "done", "date": str(result.date.date())}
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
    response = RedirectResponse(os.getenv("FRONTEND_ORIGIN", "http://localhost:5173").split(",")[0])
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
    try:
        headlines = trending_news(40)
    except requests.RequestException as exc:
        raise HTTPException(503, "News provider unavailable") from exc
    items = []
    for item in headlines:
        title = item["title"].lower()
        for holding in holdings:
            symbol = holding["tradingsymbol"]
            if symbol.lower() in title:
                rating, events = classify_headline(item["title"])
                items.append({**item, "symbol": symbol, "rating": rating, "events": events})
    return items


dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
