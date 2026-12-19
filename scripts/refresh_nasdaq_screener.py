#!/usr/bin/env python3
"""
NASDAQ Screener Refresh Script

Usage:
    python scripts/refresh_nasdaq_screener.py [--min-market-cap <value>] [--output <file_path>] [--min-rows <value>]
"""

import argparse
import csv
import json
import sys
import urllib.request
import urllib.error
from typing import List, Dict, Any

# CSV column order
CSV_HEADER = [
    "Symbol", "Name", "Last Sale", "Net Change", "% Change", "Market Cap",
    "Country", "IPO Year", "Volume", "Sector", "Industry"
]

def fetch_screener_rows(url: str, timeout: int = 30) -> List[Dict[str, Any]]:
    """
    Fetch NASDAQ screener data from the API endpoint.
    
    Args:
        url: The NASDAQ API endpoint URL.
        timeout: Request timeout in seconds.
        
    Returns:
        List of dictionaries representing stock data rows.
        
    Raises:
        urllib.error.URLError: On network or HTTP error.
        json.JSONDecodeError: On JSON parsing error.
    """
    req = urllib.request.Request(url)
    req.add_header('User-Agent', 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36')
    req.add_header('Accept', 'application/json, text/plain, */*')
    req.add_header('Accept-Language', 'en-US,en;q=0.9')
    req.add_header('Origin', 'https://www.nasdaq.com')
    req.add_header('Referer', 'https://www.nasdaq.com/')
    
    try:
        with urllib.request.urlopen(req, timeout=timeout) as response:
            data = json.load(response)
    except urllib.error.URLError as e:
        raise urllib.error.URLError(f"Failed to fetch data from NASDAQ API: {e}")
    except json.JSONDecodeError as e:
        raise json.JSONDecodeError(f"Failed to parse JSON response from NASDAQ API: {e}", e.doc, e.pos)
    
    if not isinstance(data, dict) or "data" not in data:
        raise ValueError("Unexpected response format from NASDAQ API")
    
    if not isinstance(data["data"], dict) or "rows" not in data["data"]:
        raise ValueError("Unexpected response format from NASDAQ API: missing 'rows' field")
    
    return data["data"]["rows"]

def filter_and_sort_rows(rows: List[Dict[str, Any]], min_market_cap: float) -> List[Dict[str, Any]]:
    """
    Filter and sort NASDAQ screener rows by market cap.
    
    Args:
        rows: List of stock data rows.
        min_market_cap: Minimum market cap threshold (in USD).
        
    Returns:
        Filtered and sorted list of stock data rows.
    """
    filtered_rows = []
    
    for row in rows:
        # Skip rows without required fields
        if not isinstance(row, dict):
            continue
            
        # Skip rows with empty symbols
        symbol = str(row.get("symbol") or "").strip()
        if not symbol:
            continue
            
        # Extract and clean market cap value
        raw_cap = row.get("marketCap", "")
        market_cap_str = str(raw_cap if raw_cap is not None else "").strip()
        if not market_cap_str or market_cap_str == "N/A":
            continue
            
        # Remove commas and dollar signs, then convert to float
        try:
            clean_market_cap_str = market_cap_str.replace(",", "").replace("$", "")
            market_cap = float(clean_market_cap_str)
        except ValueError:
            continue
            
        # Filter by minimum market cap
        if market_cap >= min_market_cap:
            filtered_rows.append(row)
    
    # Sort by symbol (ascending)
    filtered_rows.sort(key=lambda x: x.get("symbol", "").upper())
    
    return filtered_rows

def write_screener_csv(rows: List[Dict[str, Any]], output_path: str) -> None:
    """Write NASDAQ screener rows to CSV using the exact 11-column schema."""
    with open(output_path, mode="w", newline="", encoding="utf-8") as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(CSV_HEADER)
        for row in rows:
            writer.writerow([
                row.get("symbol", ""),
                row.get("name", ""),
                row.get("lastsale", ""),
                row.get("netchange", ""),
                row.get("pctchange", ""),
                row.get("marketCap", ""),
                row.get("country", ""),
                row.get("ipoyear", ""),
                row.get("volume", ""),
                row.get("sector", ""),
                row.get("industry", ""),
            ])


def main(min_market_cap: float = 2000000000.0, output_path: str = "src/nasdaq_screener_largeandmedium.csv", min_rows: int = 1) -> None:
    """
    Main function to fetch NASDAQ data and write to CSV.
    
    Args:
        min_market_cap: Minimum market cap threshold (in USD).
        output_path: Path to output CSV file.
        min_rows: Minimum number of rows required to write the file.
    """
    url = "https://api.nasdaq.com/api/screener/stocks?tableonly=true&limit=25000&download=true"
    
    try:
        rows = fetch_screener_rows(url)
        filtered_rows = filter_and_sort_rows(rows, min_market_cap)
        
        # Guard against writing too few rows
        if len(filtered_rows) < min_rows:
            raise ValueError(
                f"Refusing to overwrite CSV: only {len(filtered_rows)} rows returned (min_rows={min_rows})"
            )
        
        write_screener_csv(filtered_rows, output_path)
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="NASDAQ Screener Refresh Script")
    parser.add_argument("--min-market-cap", type=float, default=2000000000.0, help="Minimum market cap (default: 2B)")
    parser.add_argument("--output", type=str, default="src/nasdaq_screener_largeandmedium.csv", help="Output CSV file path")
    parser.add_argument("--min-rows", type=int, default=500, help="Minimum number of rows required")
    
    args = parser.parse_args()
    main(args.min_market_cap, args.output, args.min_rows)