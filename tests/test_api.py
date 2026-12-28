from fastapi import HTTPException
from starlette.requests import Request

from swing_scanner.api import classify_headline, session


def test_headline_rating_and_events():
    assert classify_headline("Acme profit rises on strong results") == ("Positive", ["Earnings"])
    assert classify_headline("Acme faces SEBI probe") == ("Negative", ["Regulatory"])
    assert classify_headline("Acme annual meeting scheduled") == ("Neutral", [])


def test_portfolio_requires_session():
    import pytest
    with pytest.raises(HTTPException) as exc:
        session(Request({"type": "http", "headers": []}))
    assert exc.value.status_code == 401
