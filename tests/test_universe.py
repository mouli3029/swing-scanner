import io
import zipfile

import pandas as pd
import pytest

from swing_scanner.config import parse_config
from swing_scanner.universe import build_mcap_universe, parse_mcap_file, universe_path

# Same layout as NSE's mcapDDMMYYYY.csv, including its padded values.
MCAP_CSV = (
    "Trade Date,Symbol,Series,Security Name,Category,Last Trade Date,Face Value(Rs.),Issue Size,"
    "Close Price/Paid up value(Rs.),Market Cap(Rs.)              \n"
    "11 DEC 2026,20MICRONS,EQ,20 MICRONS LTD           ,Listed    ,11 DEC 2026,  5.00,  35286502,  172.70,   6094331760.40 \n"
    "11 DEC 2026,BIGCO,EQ,BIG COMPANY LTD          ,Listed    ,11 DEC 2026,  1.00, 428878523, 1260.00, 540386938980.00 \n"
    "11 DEC 2026,TTSTOCK,BE,TRADE TO TRADE LTD       ,Listed    ,11 DEC 2026, 10.00,  90000000,  150.00,  13500000000.00 \n"
    "11 DEC 2026,SMESTOCK,SM,SME LTD                  ,Listed    ,11 DEC 2026, 10.00,  90000000,  150.00,  13500000000.00 \n"
    "11 DEC 2026,REIT1,RR,SOME REIT                ,Listed    ,11 DEC 2026,100.00, 900000000,  400.00, 360000000000.00 \n"
)


def zipped(name: str, text: str) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr(name, text)
        zf.writestr("pr11122026.csv", "unrelated")
    return buf.getvalue()


def test_parse_mcap_file_keeps_eq_and_be_series_in_crore():
    df = parse_mcap_file(zipped("mcap11122026.csv", MCAP_CSV)).set_index("symbol")
    assert sorted(df.index) == ["20MICRONS", "BIGCO", "TTSTOCK"]
    assert df.loc["20MICRONS", "mcap_cr"] == pytest.approx(609.43, abs=0.01)
    assert df.loc["BIGCO", "company"] == "BIG COMPANY LTD"


def test_parse_mcap_file_rejects_bundle_without_mcap_file():
    with pytest.raises(ValueError, match="no mcap file"):
        parse_mcap_file(zipped("other.csv", "x"))


def test_build_mcap_universe_applies_floor_and_prefers_index_names():
    mcap = parse_mcap_file(zipped("mcap11122026.csv", MCAP_CSV))
    names = pd.DataFrame({"symbol": ["BIGCO"], "company": ["Big Company Ltd."], "industry": ["Capital Goods"]})
    u = build_mcap_universe(mcap, names, min_market_cap_cr=1000)
    assert u["symbol"].tolist() == ["BIGCO", "TTSTOCK"]  # largest first; 20MICRONS is below ₹1,000 Cr
    assert u.loc[0, "company"] == "Big Company Ltd."
    assert u.loc[0, "industry"] == "Capital Goods"
    assert u.loc[1, "company"] == "TRADE TO TRADE LTD"
    assert u.loc[1, "industry"] == ""


def test_universe_cache_file_depends_on_source(tmp_path):
    by_mcap = parse_config({"universe": {"min_market_cap_cr": 1000}}, tmp_path)
    by_index = parse_config({"universe": {"source": "index", "index": "nifty500"}}, tmp_path)
    assert universe_path(by_mcap).name == "universe_mcap1000cr.csv"
    assert universe_path(by_index).name == "universe_nifty500.csv"


def test_config_rejects_unknown_universe_source(tmp_path):
    with pytest.raises(ValueError, match="universe.source"):
        parse_config({"universe": {"source": "all"}}, tmp_path)
