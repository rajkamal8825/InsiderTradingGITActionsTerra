import csv
import io
import sys
import json
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest
import urllib.error
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from refresh_nasdaq_screener import CSV_HEADER, fetch_screener_rows, filter_and_sort_rows, write_screener_csv, main


TEST_URL = "https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=25000&download=true"


def test_fetch_screener_rows_success():
    with patch('urllib.request.urlopen') as mock_urlopen:
        mock_urlopen.return_value.__enter__.return_value.read.return_value = json.dumps({
            "data": {
                "rows": [
                    {"symbol": "AAPL", "name": "Apple Inc.", "lastsale": "150.00", "netchange": "1.00", "pctchange": "0.67", "marketCap": "2500000000000", "country": "USA", "ipoyear": "1980", "volume": "1000000", "sector": "Technology", "industry": "Consumer Electronics"},
                    {"symbol": "MSFT", "name": "Microsoft Corp.", "lastsale": "300.00", "netchange": "2.00", "pctchange": "0.67", "marketCap": "2500000000000", "country": "USA", "ipoyear": "1986", "volume": "2000000", "sector": "Technology", "industry": "Consumer Electronics"}
                ]
            }
        }).encode("utf-8")
        result = fetch_screener_rows(TEST_URL)
        assert len(result) == 2
        assert [r["symbol"] for r in result] == ["AAPL", "MSFT"]


def test_fetch_screener_rows_http_error():
    with patch('urllib.request.urlopen') as mock_urlopen:
        mock_urlopen.side_effect = urllib.error.URLError("net down")
        with pytest.raises(urllib.error.URLError):
            fetch_screener_rows(TEST_URL)


def test_fetch_screener_rows_bad_schema():
    with patch('urllib.request.urlopen') as mock_urlopen:
        mock_urlopen.return_value.__enter__.return_value.read.return_value = json.dumps({
            "data": {}
        }).encode("utf-8")
        with pytest.raises(ValueError):
            fetch_screener_rows(TEST_URL)


def test_filter_and_sort_rows():
    rows = [
        {"symbol": "AAPL", "marketCap": "2500000000000"},
        {"symbol": "SMALL", "marketCap": "500000000"},
        {"symbol": "EMPTY", "marketCap": ""},
        {"symbol": "NA", "marketCap": "N/A"},
        {"symbol": "BAD", "marketCap": "invalid"},
        {"symbol": "MSFT", "marketCap": "$3,000,000,000,000"},
        {"symbol": "", "marketCap": "5000000000"}
    ]
    filtered = filter_and_sort_rows(rows, min_market_cap=2_000_000_000)
    assert len(filtered) == 2
    assert [r["symbol"] for r in filtered] == ["AAPL", "MSFT"]


def test_write_screener_csv(tmp_path):
    rows = [
        {
            "symbol": "AAPL",
            "name": "Apple Inc.",
            "lastsale": "150.00",
            "netchange": "1.00",
            "pctchange": "0.67",
            "marketCap": "2500000000000",
            "country": "USA",
            "ipoyear": "1980",
            "volume": "1000000",
            "sector": "Technology",
            "industry": "Consumer Electronics"
        },
        {
            "symbol": "MSFT",
            "name": "Microsoft Corp.",
            "lastsale": "300.00",
            "netchange": "2.00",
            "pctchange": "0.67",
            "marketCap": "2500000000000",
            "country": "USA",
            "ipoyear": "1986",
 "volume": "2000000",
 "sector": "Technology",
 "industry": "Consumer Electronics"
        }
    ]
    write_screener_csv(rows, tmp_path / "out.csv")
    with open(tmp_path / "out.csv", newline='') as f:
        reader = csv.reader(f)
        lines = list(reader)
        assert len(lines) == 3
        assert lines[0] == CSV_HEADER
        assert lines[1] == ['AAPL', 'Apple Inc.', '150.00', '1.00', '0.67', '2500000000000', 'USA', '1980', '1000000', 'Technology', 'Consumer Electronics']
        assert lines[2] == ['MSFT', 'Microsoft Corp.', '300.00', '2.00', '0.67', '2500000000000', 'USA', '1986', '2000000', 'Technology', 'Consumer Electronics']


def test_main_success(tmp_path):
    with patch('refresh_nasdaq_screener.fetch_screener_rows') as mock_fetch:
        mock_fetch.return_value = [
            {
                "symbol": "AAPL",
                "name": "Apple Inc.",
                "lastsale": "150.00",
                "netchange": "1.00",
                "pctchange": "0.67",
 "marketCap": "2500000000000",
 "country": "USA",
 "ipoyear": "1980",
 "volume": "1000000",
 "sector": "Technology",
 "industry": "Consumer Electronics"
            }
        ]
        main(min_market_cap=2_000_000_000, output_path=str(tmp_path / "screener.csv"))
        with open(tmp_path / "screener.csv", newline='') as f:
            reader = csv.reader(f)
            rows = list(reader)
            assert rows[0] == CSV_HEADER
            assert rows[1][0] == "AAPL"


def test_main_error_handling():
    with patch("refresh_nasdaq_screener.fetch_screener_rows", side_effect=RuntimeError("boom")):
        with pytest.raises(SystemExit) as exc:
            main(min_market_cap=2_000_000_000, output_path="unused.csv")
        assert exc.value.code == 1


def test_main_min_rows_guard(tmp_path):
    with patch("refresh_nasdaq_screener.fetch_screener_rows") as mock_fetch:
        mock_fetch.return_value = [
            {"symbol": "AAPL", "marketCap": "5000000000000"}
        ]
        with pytest.raises(SystemExit) as exc:
            main(min_market_cap=2_000_000_000, output_path=str(tmp_path / "out.csv"), min_rows=500)
        assert exc.value.code == 1
        assert not (tmp_path / "out.csv").exists()