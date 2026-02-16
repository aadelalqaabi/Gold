"""
Gold Price Fetcher
Fetches real-time gold prices from GoldAPI.io and provides fallback sources.
"""

import os
import time
import json
import requests
from datetime import datetime


class GoldPriceFetcher:
    """Fetches real-time gold prices per gram in KWD/USD."""

    GOLDAPI_URL = "https://www.goldapi.io/api/XAU/{currency}"
    # Fallback: free endpoint (no key required, USD only)
    FALLBACK_URL = "https://api.gold-api.com/price/XAU"

    def __init__(self, api_key=None, currency="KWD"):
        self.api_key = api_key or os.getenv("GOLD_API_KEY", "")
        self.currency = currency.upper()
        self._last_price = None
        self._last_fetch_time = 0
        self._min_interval = 10  # minimum seconds between API calls

    def fetch_price(self):
        """
        Fetch current gold price per gram.
        Returns dict with price_per_gram, price_per_ounce, currency, timestamp.
        """
        now = time.time()
        if now - self._last_fetch_time < self._min_interval and self._last_price:
            return self._last_price

        price_data = None

        # Try primary API (GoldAPI.io)
        if self.api_key and self.api_key != "your_api_key_here":
            price_data = self._fetch_goldapi()

        # Fallback to free API
        if price_data is None:
            price_data = self._fetch_fallback()

        if price_data:
            self._last_price = price_data
            self._last_fetch_time = now

        return price_data

    def _fetch_goldapi(self):
        """Fetch from GoldAPI.io (requires API key)."""
        try:
            url = self.GOLDAPI_URL.format(currency=self.currency)
            headers = {
                "x-access-token": self.api_key,
                "Content-Type": "application/json",
            }
            resp = requests.get(url, headers=headers, timeout=10)
            resp.raise_for_status()
            data = resp.json()

            price_per_ounce = data.get("price", 0)
            price_per_gram = data.get("price_gram_24k", price_per_ounce / 31.1035)

            return {
                "price_per_gram": round(price_per_gram, 4),
                "price_per_ounce": round(price_per_ounce, 4),
                "currency": self.currency,
                "timestamp": datetime.utcnow().isoformat(),
                "source": "goldapi.io",
                "prev_close": data.get("prev_close_price", 0),
                "open": data.get("open_price", 0),
                "high": data.get("high_price", 0),
                "low": data.get("low_price", 0),
                "change": data.get("ch", 0),
                "change_percent": data.get("chp", 0),
            }
        except Exception as e:
            print(f"[WARNING] GoldAPI.io fetch failed: {e}")
            return None

    def _fetch_fallback(self):
        """Fetch from free gold-api.com (USD only, no key needed)."""
        try:
            resp = requests.get(self.FALLBACK_URL, timeout=10)
            resp.raise_for_status()
            data = resp.json()

            price_per_ounce = data.get("price", 0)
            price_per_gram = price_per_ounce / 31.1035

            return {
                "price_per_gram": round(price_per_gram, 4),
                "price_per_ounce": round(price_per_ounce, 4),
                "currency": "USD",
                "timestamp": datetime.utcnow().isoformat(),
                "source": "gold-api.com",
                "prev_close": data.get("prev_close_price", 0),
                "open": data.get("open_price", 0),
                "high": data.get("high_price", 0),
                "low": data.get("low_price", 0),
                "change": data.get("ch", 0),
                "change_percent": data.get("chp", 0),
            }
        except Exception as e:
            print(f"[WARNING] Fallback API fetch failed: {e}")
            return None

    def get_cached_price(self):
        """Return the last fetched price without making a new API call."""
        return self._last_price


class PriceHistory:
    """Stores and manages historical price data for analysis."""

    def __init__(self, max_size=1000, history_file="price_history.json"):
        self.prices = []
        self.max_size = max_size
        self.history_file = history_file
        self._load_history()

    def add_price(self, price_data):
        """Add a price point to history."""
        if price_data is None:
            return

        entry = {
            "price": price_data["price_per_gram"],
            "timestamp": price_data["timestamp"],
        }
        self.prices.append(entry)

        # Trim to max size
        if len(self.prices) > self.max_size:
            self.prices = self.prices[-self.max_size :]

        self._save_history()

    def get_prices(self, count=None):
        """Get the last N price values as a list of floats."""
        if count is None:
            return [p["price"] for p in self.prices]
        return [p["price"] for p in self.prices[-count:]]

    def get_latest_price(self):
        """Get the most recent price."""
        if self.prices:
            return self.prices[-1]["price"]
        return None

    def __len__(self):
        return len(self.prices)

    def _save_history(self):
        """Persist price history to disk."""
        try:
            with open(self.history_file, "w") as f:
                json.dump(self.prices[-self.max_size :], f)
        except Exception:
            pass

    def _load_history(self):
        """Load price history from disk."""
        try:
            if os.path.exists(self.history_file):
                with open(self.history_file, "r") as f:
                    self.prices = json.load(f)
        except Exception:
            self.prices = []
