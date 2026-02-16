"""
Hedging Algorithm for Gold Trading
Implements a multi-indicator hedging strategy using:
  1. Moving Average Crossover (trend detection)
  2. Bollinger Bands (volatility & mean reversion)
  3. RSI (overbought/oversold conditions)
  4. Stop-loss / Take-profit risk management
"""

import statistics
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime


class Signal(Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"
    STOP_LOSS = "STOP_LOSS"
    TAKE_PROFIT = "TAKE_PROFIT"


@dataclass
class TradeSignal:
    signal: Signal
    price: float
    strength: float  # 0.0 to 1.0 confidence
    reason: str
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    suggested_grams: float = 0.0

    def __str__(self):
        arrow = {"BUY": "▲", "SELL": "▼", "HOLD": "━", "STOP_LOSS": "✖", "TAKE_PROFIT": "★"}
        icon = arrow.get(self.signal.value, "?")
        return (
            f"{icon} {self.signal.value} | Price: {self.price:.4f} | "
            f"Strength: {self.strength:.0%} | Grams: {self.suggested_grams:.4f}g\n"
            f"  Reason: {self.reason}"
        )


class HedgingStrategy:
    """
    Gold hedging strategy that combines multiple technical indicators
    to generate buy/sell signals for managing a gold portfolio.

    The hedging approach:
    - Buy more gold when indicators show price is undervalued (hedge against future rises)
    - Sell some gold when indicators show price is overvalued (lock in profits)
    - Use stop-loss and take-profit to manage downside risk
    """

    def __init__(
        self,
        short_ma_window=5,
        long_ma_window=20,
        bollinger_std=2.0,
        rsi_period=14,
        rsi_overbought=70,
        rsi_oversold=30,
        stop_loss_pct=2.0,
        take_profit_pct=3.0,
        max_trade_pct=0.2,
    ):
        self.short_ma = short_ma_window
        self.long_ma = long_ma_window
        self.bollinger_std = bollinger_std
        self.rsi_period = rsi_period
        self.rsi_overbought = rsi_overbought
        self.rsi_oversold = rsi_oversold
        self.stop_loss_pct = stop_loss_pct
        self.take_profit_pct = take_profit_pct
        self.max_trade_pct = max_trade_pct

        # Track entry prices for stop-loss/take-profit
        self._entry_prices = []

    def analyze(self, prices, portfolio_grams, current_price=None):
        """
        Analyze price history and generate a trading signal.

        Args:
            prices: List of historical price-per-gram values (oldest first)
            portfolio_grams: Current gold holdings in grams
            current_price: Current price per gram (defaults to last in prices)

        Returns:
            TradeSignal with recommendation
        """
        if len(prices) < self.long_ma + 1:
            return TradeSignal(
                signal=Signal.HOLD,
                price=prices[-1] if prices else 0,
                strength=0.0,
                reason=f"Insufficient data ({len(prices)}/{self.long_ma + 1} points needed)",
            )

        price = current_price or prices[-1]

        # Check stop-loss / take-profit first
        risk_signal = self._check_risk_management(price, portfolio_grams)
        if risk_signal:
            return risk_signal

        # Calculate indicators
        short_ma_val = self._moving_average(prices, self.short_ma)
        long_ma_val = self._moving_average(prices, self.long_ma)
        upper_band, middle_band, lower_band = self._bollinger_bands(prices, self.long_ma)
        rsi = self._calculate_rsi(prices)

        # Composite scoring
        score = 0.0  # negative = sell, positive = buy
        reasons = []

        # 1. Moving Average Crossover
        if short_ma_val > long_ma_val:
            ma_score = min((short_ma_val - long_ma_val) / long_ma_val * 100, 1.0)
            score += ma_score * 0.35
            reasons.append(f"MA crossover bullish (short {short_ma_val:.2f} > long {long_ma_val:.2f})")
        else:
            ma_score = min((long_ma_val - short_ma_val) / long_ma_val * 100, 1.0)
            score -= ma_score * 0.35
            reasons.append(f"MA crossover bearish (short {short_ma_val:.2f} < long {long_ma_val:.2f})")

        # 2. Bollinger Bands
        if price <= lower_band:
            bb_score = min((lower_band - price) / (upper_band - lower_band + 0.0001), 1.0)
            score += bb_score * 0.35
            reasons.append(f"Price at/below lower Bollinger Band ({lower_band:.2f})")
        elif price >= upper_band:
            bb_score = min((price - upper_band) / (upper_band - lower_band + 0.0001), 1.0)
            score -= bb_score * 0.35
            reasons.append(f"Price at/above upper Bollinger Band ({upper_band:.2f})")
        else:
            reasons.append(f"Price within Bollinger Bands ({lower_band:.2f}-{upper_band:.2f})")

        # 3. RSI
        if rsi is not None:
            if rsi < self.rsi_oversold:
                rsi_score = (self.rsi_oversold - rsi) / self.rsi_oversold
                score += rsi_score * 0.30
                reasons.append(f"RSI oversold ({rsi:.1f})")
            elif rsi > self.rsi_overbought:
                rsi_score = (rsi - self.rsi_overbought) / (100 - self.rsi_overbought)
                score -= rsi_score * 0.30
                reasons.append(f"RSI overbought ({rsi:.1f})")
            else:
                reasons.append(f"RSI neutral ({rsi:.1f})")

        # Determine signal based on composite score
        strength = min(abs(score), 1.0)
        trade_grams = portfolio_grams * self.max_trade_pct * strength

        if score > 0.15:
            return TradeSignal(
                signal=Signal.BUY,
                price=price,
                strength=strength,
                reason=" | ".join(reasons),
                suggested_grams=round(trade_grams, 4),
            )
        elif score < -0.15:
            # Don't suggest selling more than we have
            sell_grams = min(trade_grams, portfolio_grams * 0.5)
            return TradeSignal(
                signal=Signal.SELL,
                price=price,
                strength=strength,
                reason=" | ".join(reasons),
                suggested_grams=round(sell_grams, 4),
            )
        else:
            return TradeSignal(
                signal=Signal.HOLD,
                price=price,
                strength=strength,
                reason=" | ".join(reasons),
            )

    def record_entry_price(self, price):
        """Record a buy entry price for stop-loss/take-profit tracking."""
        self._entry_prices.append(price)

    def clear_entry_prices(self):
        """Clear all tracked entry prices (after full exit)."""
        self._entry_prices.clear()

    def _check_risk_management(self, current_price, portfolio_grams):
        """Check stop-loss and take-profit conditions."""
        if not self._entry_prices or portfolio_grams <= 0:
            return None

        avg_entry = statistics.mean(self._entry_prices)
        change_pct = ((current_price - avg_entry) / avg_entry) * 100

        if change_pct <= -self.stop_loss_pct:
            return TradeSignal(
                signal=Signal.STOP_LOSS,
                price=current_price,
                strength=1.0,
                reason=(
                    f"STOP-LOSS triggered: price dropped {change_pct:.2f}% "
                    f"from avg entry {avg_entry:.4f}"
                ),
                suggested_grams=round(portfolio_grams * 0.5, 4),
            )

        if change_pct >= self.take_profit_pct:
            return TradeSignal(
                signal=Signal.TAKE_PROFIT,
                price=current_price,
                strength=1.0,
                reason=(
                    f"TAKE-PROFIT triggered: price rose {change_pct:.2f}% "
                    f"from avg entry {avg_entry:.4f}"
                ),
                suggested_grams=round(portfolio_grams * 0.3, 4),
            )

        return None

    @staticmethod
    def _moving_average(prices, window):
        """Calculate simple moving average over the last `window` prices."""
        if len(prices) < window:
            return statistics.mean(prices)
        return statistics.mean(prices[-window:])

    @staticmethod
    def _bollinger_bands(prices, window, num_std=2.0):
        """Calculate Bollinger Bands (upper, middle, lower)."""
        if len(prices) < window:
            window = len(prices)
        recent = prices[-window:]
        middle = statistics.mean(recent)
        std = statistics.stdev(recent) if len(recent) > 1 else 0
        upper = middle + (num_std * std)
        lower = middle - (num_std * std)
        return upper, middle, lower

    @staticmethod
    def _calculate_rsi(prices, period=14):
        """Calculate Relative Strength Index."""
        if len(prices) < period + 1:
            return None

        deltas = [prices[i] - prices[i - 1] for i in range(-period, 0)]
        gains = [d for d in deltas if d > 0]
        losses = [-d for d in deltas if d < 0]

        avg_gain = statistics.mean(gains) if gains else 0
        avg_loss = statistics.mean(losses) if losses else 0.0001

        rs = avg_gain / avg_loss if avg_loss != 0 else 100
        rsi = 100 - (100 / (1 + rs))
        return rsi
