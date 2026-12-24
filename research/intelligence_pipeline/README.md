# Intelligence chain evidence

| File | What it is |
|---|---|
| [BACKTEST.md](BACKTEST.md) | Which parts improve the forecast, returns at closing prices, whether the gates help |
| `validation.json` | The same numbers for the code. The chain reads it to decide what may change a number |
| [WEEK16_SLATE.md](WEEK16_SLATE.md) | All sixteen Week 16 games: stages, simulations, blocked reasons |
| [EXAMPLES.md](EXAMPLES.md) | A blocked pick, a refused replacement and a shared failure |

Source: pinned play-by-play through 2026 week 15 and saved closing prices. Rebuild with `python -m engines.intelligence.backtest run`. How the chain works: [engines/intelligence/README.md](../../engines/intelligence/README.md).
