#!/usr/bin/env python3
"""
Gold Hedging Trading Bot for Dar Al-Sabaek
===========================================
Monitors real-time gold prices and generates hedging signals
for your Dar Al-Sabaek wallet.

Usage:
    python bot.py              # Run the bot (continuous monitoring)
    python bot.py --once       # Run a single analysis and exit
    python bot.py --status     # Show portfolio status only
    python bot.py --history    # Show trade history

Dar Al-Sabaek does not expose a public trading API, so the bot
generates BUY/SELL/HOLD signals that you execute manually on
https://daralsabaek.com or their mobile app.
"""

import os
import sys
import time
import signal
import argparse
from datetime import datetime

from dotenv import load_dotenv

from price_fetcher import GoldPriceFetcher, PriceHistory
from hedging_strategy import HedgingStrategy, Signal
from portfolio import Portfolio

# Load environment variables
load_dotenv()

# ── Configuration ─────────────────────────────────────────────────────

API_KEY = os.getenv("GOLD_API_KEY", "")
WALLET_GRAMS = float(os.getenv("WALLET_GOLD_GRAMS", "2.5"))
CURRENCY = os.getenv("WALLET_CURRENCY", "KWD")
CHECK_INTERVAL = int(os.getenv("CHECK_INTERVAL", "60"))
SHORT_MA = int(os.getenv("SHORT_MA_WINDOW", "5"))
LONG_MA = int(os.getenv("LONG_MA_WINDOW", "20"))
BOLLINGER_STD = float(os.getenv("BOLLINGER_STD", "2.0"))
MAX_TRADE_PCT = float(os.getenv("MAX_TRADE_PERCENT", "0.2"))
STOP_LOSS_PCT = float(os.getenv("STOP_LOSS_PERCENT", "2.0"))
TAKE_PROFIT_PCT = float(os.getenv("TAKE_PROFIT_PERCENT", "3.0"))
ENABLE_SOUND = os.getenv("ENABLE_SOUND_ALERT", "true").lower() == "true"

# ── Globals ───────────────────────────────────────────────────────────

running = True


def signal_handler(sig, frame):
    global running
    print("\n[INFO] Shutting down gracefully...")
    running = False


signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)


# ── Display helpers ───────────────────────────────────────────────────

RESET = "\033[0m"
BOLD = "\033[1m"
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
DIM = "\033[2m"


def colored(text, color):
    return f"{color}{text}{RESET}"


def print_banner():
    print(colored("""
╔══════════════════════════════════════════════════════════════╗
║          GOLD HEDGING BOT — Dar Al-Sabaek Wallet           ║
║          https://daralsabaek.com                            ║
╚══════════════════════════════════════════════════════════════╝
""", CYAN))


def print_price_info(price_data):
    if not price_data:
        print(colored("[ERROR] Could not fetch price data", RED))
        return

    change = price_data.get("change_percent", 0)
    change_color = GREEN if change >= 0 else RED
    change_sign = "+" if change >= 0 else ""

    print(
        f"{colored('Gold Price', BOLD)}: "
        f"{price_data['price_per_gram']:.4f} {price_data['currency']}/g  "
        f"({price_data['price_per_ounce']:.2f}/oz)  "
        f"{colored(f'{change_sign}{change:.2f}%', change_color)}  "
        f"{DIM}[{price_data['source']}]{RESET}"
    )


def print_signal(trade_signal):
    color_map = {
        Signal.BUY: GREEN,
        Signal.SELL: RED,
        Signal.HOLD: YELLOW,
        Signal.STOP_LOSS: RED,
        Signal.TAKE_PROFIT: GREEN,
    }
    color = color_map.get(trade_signal.signal, RESET)

    print(colored(f"\n{'='*60}", color))
    print(colored(f"  SIGNAL: {trade_signal.signal.value}", color + BOLD))
    print(colored(f"{'='*60}", color))
    print(f"  Price:     {trade_signal.price:.4f}")
    print(f"  Strength:  {trade_signal.strength:.0%}")
    if trade_signal.suggested_grams > 0:
        print(f"  Amount:    {trade_signal.suggested_grams:.4f} g")
    print(f"  Reason:    {trade_signal.reason}")
    print(colored(f"{'='*60}\n", color))

    if trade_signal.signal in (Signal.BUY, Signal.SELL, Signal.STOP_LOSS, Signal.TAKE_PROFIT):
        action = "BUY" if trade_signal.signal == Signal.BUY else "SELL"
        print(colored(
            f"  >> Execute on Dar Al-Sabaek app: {action} {trade_signal.suggested_grams:.4f}g gold",
            BOLD,
        ))
        print(colored(
            f"  >> Open: https://daralsabaek.com\n",
            DIM,
        ))
        if ENABLE_SOUND:
            print("\a", end="")  # terminal bell


def print_trade_history(portfolio):
    if not portfolio.trades:
        print("[INFO] No trades recorded yet.")
        return

    print(colored(f"\n{'─'*60}", CYAN))
    print(colored("  Trade History", CYAN + BOLD))
    print(colored(f"{'─'*60}", CYAN))
    for i, trade in enumerate(portfolio.trades, 1):
        color = GREEN if trade.action == "BUY" else RED
        print(
            f"  {i}. {colored(trade.action, color):>12}  "
            f"{trade.grams:.4f}g @ {trade.price_per_gram:.4f}  "
            f"= {trade.total_value:.4f} {trade.currency}  "
            f"{DIM}{trade.timestamp}{RESET}"
        )
    print(colored(f"{'─'*60}\n", CYAN))


# ── Main bot loop ────────────────────────────────────────────────────

def run_bot(single_run=False):
    """Main bot loop: fetch prices, analyze, generate signals."""

    print_banner()

    # Initialize components
    fetcher = GoldPriceFetcher(api_key=API_KEY, currency=CURRENCY)
    history = PriceHistory()
    strategy = HedgingStrategy(
        short_ma_window=SHORT_MA,
        long_ma_window=LONG_MA,
        bollinger_std=BOLLINGER_STD,
        stop_loss_pct=STOP_LOSS_PCT,
        take_profit_pct=TAKE_PROFIT_PCT,
        max_trade_pct=MAX_TRADE_PCT,
    )
    portfolio = Portfolio(initial_grams=WALLET_GRAMS, currency=CURRENCY)

    print(f"[CONFIG] Wallet: {WALLET_GRAMS}g gold on Dar Al-Sabaek")
    print(f"[CONFIG] Currency: {CURRENCY}")
    print(f"[CONFIG] Check interval: {CHECK_INTERVAL}s")
    print(f"[CONFIG] Strategy: MA({SHORT_MA}/{LONG_MA}), Bollinger({BOLLINGER_STD}σ)")
    print(f"[CONFIG] Risk: Stop-loss {STOP_LOSS_PCT}%, Take-profit {TAKE_PROFIT_PCT}%")
    print(f"[CONFIG] Max trade size: {MAX_TRADE_PCT:.0%} of portfolio per signal")
    print(f"[CONFIG] Price data points: {len(history)}")
    print()

    cycle = 0
    while running:
        cycle += 1
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")
        print(f"{DIM}[{now}] Cycle #{cycle}{RESET}")

        # 1. Fetch price
        price_data = fetcher.fetch_price()
        if price_data is None:
            print(colored("[ERROR] Failed to fetch price. Retrying next cycle.", RED))
            if single_run:
                break
            time.sleep(CHECK_INTERVAL)
            continue

        print_price_info(price_data)

        # 2. Record price and set initial value
        history.add_price(price_data)
        portfolio.set_initial_value(price_data["price_per_gram"])

        # 3. Analyze with hedging strategy
        prices = history.get_prices()
        trade_signal = strategy.analyze(
            prices=prices,
            portfolio_grams=portfolio.gold_grams,
            current_price=price_data["price_per_gram"],
        )

        # 4. Display signal
        print_signal(trade_signal)

        # 5. Track the signal in portfolio (for record keeping)
        if trade_signal.signal == Signal.BUY and trade_signal.suggested_grams > 0:
            trade = portfolio.execute_buy(
                grams=trade_signal.suggested_grams,
                price_per_gram=price_data["price_per_gram"],
                reason=trade_signal.reason,
            )
            strategy.record_entry_price(price_data["price_per_gram"])
            print(colored(f"  [RECORDED] Buy {trade.grams:.4f}g logged to portfolio", GREEN))

        elif trade_signal.signal in (Signal.SELL, Signal.STOP_LOSS, Signal.TAKE_PROFIT):
            if trade_signal.suggested_grams > 0:
                trade = portfolio.execute_sell(
                    grams=trade_signal.suggested_grams,
                    price_per_gram=price_data["price_per_gram"],
                    reason=trade_signal.reason,
                )
                print(colored(f"  [RECORDED] Sell {trade.grams:.4f}g logged to portfolio", RED))
                if portfolio.gold_grams <= 0:
                    strategy.clear_entry_prices()

        # 6. Portfolio summary
        print(portfolio.format_summary(price_data["price_per_gram"]))
        print()

        if single_run:
            break

        # Wait for next cycle
        print(f"{DIM}Next check in {CHECK_INTERVAL}s... (Ctrl+C to stop){RESET}\n")
        for _ in range(CHECK_INTERVAL):
            if not running:
                break
            time.sleep(1)

    print("[INFO] Bot stopped.")


def show_status():
    """Show current portfolio status."""
    fetcher = GoldPriceFetcher(api_key=API_KEY, currency=CURRENCY)
    portfolio = Portfolio(initial_grams=WALLET_GRAMS, currency=CURRENCY)

    price_data = fetcher.fetch_price()
    if price_data:
        print_price_info(price_data)
        print(portfolio.format_summary(price_data["price_per_gram"]))
    else:
        print(colored("[ERROR] Could not fetch current price.", RED))
        print(portfolio.format_summary(0))


def show_history():
    """Show trade history."""
    portfolio = Portfolio(initial_grams=WALLET_GRAMS, currency=CURRENCY)
    print_trade_history(portfolio)


# ── CLI ───────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="Gold Hedging Bot for Dar Al-Sabaek wallet"
    )
    parser.add_argument(
        "--once", action="store_true", help="Run single analysis and exit"
    )
    parser.add_argument(
        "--status", action="store_true", help="Show portfolio status"
    )
    parser.add_argument(
        "--history", action="store_true", help="Show trade history"
    )
    args = parser.parse_args()

    if args.status:
        show_status()
    elif args.history:
        show_history()
    else:
        run_bot(single_run=args.once)


if __name__ == "__main__":
    main()
