# Gold Hedging Bot — Dar Al-Sabaek

Automated gold hedging signal bot for your [Dar Al-Sabaek](https://daralsabaek.com) wallet.

Monitors real-time gold prices and generates **BUY / SELL / HOLD** signals using a multi-indicator hedging strategy. Since Dar Al-Sabaek does not provide a public trading API, signals must be executed manually on their app or website.

## How It Works

The bot uses three technical indicators combined into a composite score:

| Indicator | Weight | Purpose |
|-----------|--------|---------|
| Moving Average Crossover | 35% | Detect trend direction |
| Bollinger Bands | 35% | Identify volatility breakouts & mean reversion |
| RSI (Relative Strength Index) | 30% | Spot overbought / oversold conditions |

Plus **stop-loss** and **take-profit** risk management on every position.

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Configure your wallet
cp .env.example .env
# Edit .env with your settings (API key, wallet size, etc.)

# 3. Run the bot
python bot.py              # Continuous monitoring
python bot.py --once       # Single analysis
python bot.py --status     # Portfolio summary
python bot.py --history    # Trade history
```

## Configuration (.env)

| Variable | Default | Description |
|----------|---------|-------------|
| `GOLD_API_KEY` | — | API key from [goldapi.io](https://www.goldapi.io/) (free tier available) |
| `WALLET_GOLD_GRAMS` | 2.5 | Your current gold holdings in grams |
| `WALLET_CURRENCY` | KWD | Currency (KWD, USD, etc.) |
| `CHECK_INTERVAL` | 60 | Seconds between price checks |
| `SHORT_MA_WINDOW` | 5 | Short moving average period |
| `LONG_MA_WINDOW` | 20 | Long moving average period |
| `BOLLINGER_STD` | 2.0 | Bollinger Band standard deviation |
| `MAX_TRADE_PERCENT` | 0.2 | Max portfolio % per trade (0.0–1.0) |
| `STOP_LOSS_PERCENT` | 2.0 | Stop-loss trigger % |
| `TAKE_PROFIT_PERCENT` | 3.0 | Take-profit trigger % |

## Project Structure

```
Gold/
├── bot.py               # Main entry point — run this
├── price_fetcher.py     # Gold price API client + history
├── hedging_strategy.py  # Hedging algorithm (MA, Bollinger, RSI)
├── portfolio.py         # Portfolio tracker & trade logger
├── requirements.txt     # Python dependencies
├── .env.example         # Configuration template
└── .gitignore
```

## Disclaimer

This bot generates trading **signals only** — it does not execute trades automatically. All trades must be placed manually on [daralsabaek.com](https://daralsabaek.com). This is not financial advice. Gold trading carries risk; only trade what you can afford to lose.
