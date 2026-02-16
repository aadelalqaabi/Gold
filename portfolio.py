"""
Portfolio Tracker
Tracks gold holdings, trade history, and P&L for the Dar Al-Sabaek wallet.
"""

import json
import os
from datetime import datetime
from dataclasses import dataclass, asdict


@dataclass
class Trade:
    action: str  # "BUY" or "SELL"
    grams: float
    price_per_gram: float
    total_value: float
    currency: str
    reason: str
    timestamp: str


class Portfolio:
    """Tracks gold portfolio state and trade history."""

    def __init__(
        self,
        initial_grams=2.5,
        currency="KWD",
        state_file="portfolio_state.json",
        history_file="trade_history.json",
    ):
        self.currency = currency
        self.state_file = state_file
        self.history_file = history_file

        # Try to load existing state
        loaded = self._load_state()
        if loaded:
            self.gold_grams = loaded["gold_grams"]
            self.cash_balance = loaded["cash_balance"]
            self.initial_grams = loaded["initial_grams"]
            self.initial_value = loaded["initial_value"]
        else:
            self.gold_grams = initial_grams
            self.cash_balance = 0.0
            self.initial_grams = initial_grams
            self.initial_value = 0.0  # Set on first price fetch

        self.trades = self._load_trades()

    def set_initial_value(self, price_per_gram):
        """Set the initial portfolio value (call once with first price)."""
        if self.initial_value == 0.0:
            self.initial_value = self.initial_grams * price_per_gram
            self._save_state()

    def execute_buy(self, grams, price_per_gram, reason=""):
        """
        Record a buy signal. In practice you would execute this on Dar Al-Sabaek.
        This tracks it locally for portfolio management.
        """
        cost = grams * price_per_gram
        trade = Trade(
            action="BUY",
            grams=grams,
            price_per_gram=price_per_gram,
            total_value=cost,
            currency=self.currency,
            reason=reason,
            timestamp=datetime.utcnow().isoformat(),
        )
        self.gold_grams += grams
        self.cash_balance -= cost
        self.trades.append(trade)

        self._save_state()
        self._save_trades()
        return trade

    def execute_sell(self, grams, price_per_gram, reason=""):
        """
        Record a sell signal. Execute on Dar Al-Sabaek manually.
        """
        if grams > self.gold_grams:
            grams = self.gold_grams

        revenue = grams * price_per_gram
        trade = Trade(
            action="SELL",
            grams=grams,
            price_per_gram=price_per_gram,
            total_value=revenue,
            currency=self.currency,
            reason=reason,
            timestamp=datetime.utcnow().isoformat(),
        )
        self.gold_grams -= grams
        self.cash_balance += revenue
        self.trades.append(trade)

        self._save_state()
        self._save_trades()
        return trade

    def get_total_value(self, current_price_per_gram):
        """Calculate total portfolio value (gold + cash)."""
        gold_value = self.gold_grams * current_price_per_gram
        return gold_value + self.cash_balance

    def get_pnl(self, current_price_per_gram):
        """Calculate profit/loss from initial position."""
        current_value = self.get_total_value(current_price_per_gram)
        if self.initial_value > 0:
            pnl = current_value - self.initial_value
            pnl_pct = (pnl / self.initial_value) * 100
            return pnl, pnl_pct
        return 0.0, 0.0

    def get_summary(self, current_price_per_gram):
        """Get a formatted portfolio summary."""
        gold_value = self.gold_grams * current_price_per_gram
        total_value = gold_value + self.cash_balance
        pnl, pnl_pct = self.get_pnl(current_price_per_gram)

        return {
            "gold_grams": round(self.gold_grams, 4),
            "gold_value": round(gold_value, 4),
            "cash_balance": round(self.cash_balance, 4),
            "total_value": round(total_value, 4),
            "pnl": round(pnl, 4),
            "pnl_pct": round(pnl_pct, 2),
            "total_trades": len(self.trades),
            "currency": self.currency,
        }

    def format_summary(self, current_price_per_gram):
        """Return a human-readable summary string."""
        s = self.get_summary(current_price_per_gram)
        pnl_sign = "+" if s["pnl"] >= 0 else ""
        return (
            f"┌─────────────── Portfolio ───────────────┐\n"
            f"│ Gold Holdings:  {s['gold_grams']:.4f} g\n"
            f"│ Gold Value:     {s['gold_value']:.4f} {s['currency']}\n"
            f"│ Cash Balance:   {s['cash_balance']:.4f} {s['currency']}\n"
            f"│ Total Value:    {s['total_value']:.4f} {s['currency']}\n"
            f"│ P&L:            {pnl_sign}{s['pnl']:.4f} {s['currency']} ({pnl_sign}{s['pnl_pct']:.2f}%)\n"
            f"│ Total Trades:   {s['total_trades']}\n"
            f"└─────────────────────────────────────────┘"
        )

    def _save_state(self):
        """Persist portfolio state to disk."""
        state = {
            "gold_grams": self.gold_grams,
            "cash_balance": self.cash_balance,
            "initial_grams": self.initial_grams,
            "initial_value": self.initial_value,
            "currency": self.currency,
            "last_updated": datetime.utcnow().isoformat(),
        }
        try:
            with open(self.state_file, "w") as f:
                json.dump(state, f, indent=2)
        except Exception:
            pass

    def _load_state(self):
        """Load portfolio state from disk."""
        try:
            if os.path.exists(self.state_file):
                with open(self.state_file, "r") as f:
                    return json.load(f)
        except Exception:
            pass
        return None

    def _save_trades(self):
        """Persist trade history to disk."""
        try:
            with open(self.history_file, "w") as f:
                json.dump([asdict(t) for t in self.trades], f, indent=2)
        except Exception:
            pass

    def _load_trades(self):
        """Load trade history from disk."""
        try:
            if os.path.exists(self.history_file):
                with open(self.history_file, "r") as f:
                    data = json.load(f)
                    return [Trade(**t) for t in data]
        except Exception:
            pass
        return []
