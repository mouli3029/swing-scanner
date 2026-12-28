from datetime import datetime, timezone

from swing_scanner.portfolio_movers import daily_movers, recent_mover_news


def test_daily_movers_use_signed_daily_percentages():
    result = daily_movers([
        {"tradingsymbol": "A", "quantity": 1, "day_change_percentage": 2.5},
        {"tradingsymbol": "B", "quantity": 10, "day_change_percentage": -4},
        {"tradingsymbol": "C", "quantity": 1, "day_change_percentage": 1},
        {"tradingsymbol": "D", "quantity": 0, "day_change_percentage": 99},
        {"tradingsymbol": "E", "quantity": 1, "day_change_percentage": None},
    ])
    assert result["gainer"]["tradingsymbol"] == "A"
    assert result["faller"]["tradingsymbol"] == "B"
    assert daily_movers([]) == {"gainer": None, "faller": None}


def test_recent_news_excludes_old_and_unrelated():
    feed = [
        {"title": "Alpha Industries shares rise - Paper", "source": "Paper",
         "published": "Mon, 28 Dec 2026 09:00:00 GMT", "link": "https://example.com/a"},
        {"title": "Alpha Industries shares fall", "published": "Mon, 21 Dec 2026 09:00:00 GMT"},
        {"title": "Other shares rise", "published": "Mon, 28 Dec 2026 09:00:00 GMT"},
    ]
    news = recent_mover_news(feed, "ALPHA", "Alpha Industries Ltd", "NSE",
                             datetime(2026, 12, 28, 10, tzinfo=timezone.utc))
    assert len(news) == 1
    assert news[0]["title"] == "Alpha Industries shares rise"
