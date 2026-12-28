from swing_scanner.equity_metadata import cap_band, equity_metadata
from swing_scanner.market import headline_mentions_symbol


def test_bel_does_not_match_below_or_general_market_headlines():
    assert not headline_mentions_symbol(
        "Stock Market Update: Sensex Fell Over 250 Pts, Nifty 50 Below 25,200 - Kotak Neo", "BEL")
    assert not headline_mentions_symbol(
        "Sensex Today Trades Lower | Nifty Below 25,200 | HDFC Bank & TCS Top Losers", "BEL")


def test_company_name_and_exact_ticker_match():
    assert headline_mentions_symbol("Bharat Electronics wins order", "BEL")
    assert headline_mentions_symbol("BEL shares rise after results", "BEL")
    assert not headline_mentions_symbol("Believable market commentary", "BEL")


def test_cap_bands_and_invalid_symbols():
    assert [cap_band(v) for v in (None, 4999, 5000, 19999, 20000)] == [
        "Unknown", "Small", "Mid", "Mid", "Large"]
    assert equity_metadata(["../BAD", "", None]) == []
