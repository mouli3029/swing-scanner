from swing_scanner.equity_metadata import cap_band, equity_metadata
from swing_scanner.news_matching import headline_mentions_symbol, parse_instrument_names
from swing_scanner.quotes import latest_prices


def test_generic_match_rejects_substrings_and_ordinary_words():
    for symbol, title in [
        ("BEL", "Nifty Below 25,200"),
        ("ITC", "A new policy for ITCLOUD services"),
        ("HAL", "HALF of investors expect a rally"),
        ("ABC", "ABC is a common abbreviation in this story"),
        ("CARE", "Health care costs rise"),
    ]:
        assert not headline_mentions_symbol(title, symbol)


def test_generic_match_uses_master_names_and_financial_context():
    assert headline_mentions_symbol("Bharat Electronics wins order", "BEL", "BHARAT ELECTRONICS LTD")
    assert headline_mentions_symbol("Infosys shares rise", "INFY", "INFOSYS LIMITED")
    assert headline_mentions_symbol("ABC shares gain", "ABC")
    assert headline_mentions_symbol("NSE:XYZ market update", "XYZ")
    assert not headline_mentions_symbol("A story about care in hospitals", "CARE", "CARE LIMITED")
    assert not headline_mentions_symbol("Bharat Electronics wins order", "OTHER", "OTHER INDUSTRIES")
    assert not headline_mentions_symbol("NSE:XYZ shares rise", "XYZ", exchange="BSE")
    assert not headline_mentions_symbol("Indian bank launches public survey", "ABC", "INDIAN BANK")


def test_instrument_csv_filters_exchange_and_type():
    csv = ("tradingsymbol,name,instrument_type,exchange\n"
           "ABC,Alpha Beta Ltd,EQ,NSE\nABC,Other,EQ,BSE\nABC25,Future,FUT,NSE\n")
    assert parse_instrument_names(csv, "NSE") == {"ABC": "Alpha Beta Ltd"}


def test_cap_bands_and_invalid_symbols():
    assert [cap_band(v) for v in (None, 4999, 5000, 19999, 20000)] == [
        "Unknown", "Small", "Mid", "Mid", "Large"]
    assert equity_metadata(["../BAD", "", None]) == []


def test_prices_prefer_kite_and_fill_missing(monkeypatch):
    import swing_scanner.quotes as quotes
    monkeypatch.setattr(quotes, "kite_prices", lambda syms, key, token: {"ABC": {"ltp": 42, "source": "Kite"}})
    monkeypatch.setattr(quotes, "yahoo_prices", lambda syms: {s: {"ltp": 10, "source": "Yahoo (delayed)"} for s in syms})
    result = latest_prices(["ABC", "XYZ", "ABC"], "key", "token")
    assert result["ABC"]["source"] == "Kite"
    assert result["XYZ"]["source"] == "Yahoo (delayed)"
