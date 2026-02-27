# Options Market Anomaly System (Strong-Buy Focus)

This repository provides a practical system for detecting **high-confidence bullish anomalies** in options markets. It includes:

1. A scoring methodology (signal + weighting + thresholding).
2. A Python reference implementation.
3. Suggested free/low-cost data APIs.
4. Alternative model architectures you can swap in later.

## What counts as a "high-confidence" strong-buy anomaly?

A signal should be considered high confidence only when **multiple independent dimensions align**:

- **Aggressive directional flow** (large call premium notional).
- **Asymmetric participation** (call/put volume imbalance).
- **Position opening behavior** (open interest expansion, not just churn).
- **Volatility regime confirmation** (IV rank/IV delta behavior consistent with informed positioning).
- **Microstructure confirmation** (dark pool / off-exchange buy confirmation).
- **Positioning asymmetry** (short-interest for potential squeeze).

The model intentionally avoids single-indicator triggers.

---

## Core methodology

### 1) Ingest data every 1-5 minutes

For each symbol-universe member:

- Options trades + quotes.
- Current open interest (or latest available periodic OI).
- Underlying price and volume.
- Implied volatility metrics.
- Dark-pool or off-exchange trade ratio.
- Short interest (daily/biweekly, rolling snapshot).

### 2) Build the primary signals

The reference engine uses seven normalized signals (0..1):

- `flow_conviction`
- `call_put_imbalance`
- `oi_acceleration`
- `iv_regime_shift`
- `dealer_positioning`
- `cross_tape_confirmation`
- `squeeze_setup`

### 3) Weighted score + threshold

`total_score = Σ(weight_i * signal_i) * 100`

Default threshold is **72/100** to flag `strong_buy=True`.

### 4) Alert policy

Recommended production policy:

- Trigger only if score is above threshold for **2 consecutive bars**.
- Suppress repeated alerts for 30-60 min cooldown.
- Add max-drawdown or volatility circuit-breakers.

---

## Reference implementation

Use `src/options_anomaly_system.py`.

```python
from src.options_anomaly_system import OptionSnapshot, OptionsAnomalyScorer

scorer = OptionsAnomalyScorer(threshold=72)
snapshot = OptionSnapshot(
    symbol="XYZ",
    spot_price=105.2,
    call_volume=42000,
    put_volume=9000,
    call_oi=190000,
    put_oi=74000,
    net_delta_notional=132_000_000,
    iv_rank=58,
    iv_change_1d=6.2,
    options_premium_notional=4_600_000,
    dark_pool_buy_ratio=0.71,
    short_interest_ratio=0.19,
    days_to_expiry_focus=21,
)

result = scorer.evaluate(snapshot)
print(result.total_score_0_to_100, result.is_strong_buy, result.rationale)
```

---

## Suggested free APIs / data sources

You can combine multiple sources to minimize blind spots:

- **Yahoo Finance (unofficial wrappers)**: good starter for chains + IV proxies.
- **Alpha Vantage**: equities time series and fundamentals (free tier limits).
- **Finnhub**: some options/equity endpoints in free tier.
- **Tradier developer API**: options chain + quotes (paper/live account-based access).
- **Polygon / Intrinio / IEX Cloud**: paid tiers usually required for robust options microstructure.
- **SEC filings + FINRA short interest**: supporting context for squeeze setup.

> Note: High-quality, low-latency options trade condition data is often paid. For a free build, start end-of-minute and accept lower confidence / slower signal speed.

---

## Alternative methodologies

### A) Rule-based ensemble (current baseline)

- Pros: transparent, interpretable, fast to iterate.
- Cons: manual thresholds can drift by regime.

### B) Unsupervised anomaly model (Isolation Forest / Autoencoder)

- Train on "normal" feature vectors.
- Trigger when anomaly score exceeds quantile cutoff.
- Add rule-based post-filters to maintain interpretability.

### C) Event likelihood model (supervised)

- Label historical windows where +X% move occurred within Y days.
- Train XGBoost / LightGBM on options + microstructure features.
- Calibrate to probability-of-event; alert on calibrated high posterior.

### D) Regime-switching hybrid

- Use market regime detector first (risk-on, risk-off, vol expansion).
- Swap model thresholds/weights by regime.
- Helps reduce false positives in macro shock periods.

---

## Recommended deployment blueprint

1. **Collector**: pull APIs every minute into a time-series store.
2. **Feature pipeline**: compute rolling features and z-scores.
3. **Scoring service**: run anomaly model and persist decisions.
4. **Execution gate**: optional risk engine before any trade action.
5. **Alert bus**: Slack/Discord/email + dashboard.
6. **Monitoring**: precision/recall by regime, symbol cohort, and horizon.

---

## Risk controls (non-optional)

- No alerts around earnings if your strategy is not earnings-specific.
- Ignore contracts with extreme bid/ask spreads and low OI liquidity.
- Cap per-symbol and per-sector exposure.
- Use stop or options-defined risk (debit spreads) when executing.
- Track model decay monthly; re-tune weights by realized outcomes.

---

## Disclaimer

This is an analytics framework, **not investment advice**. Options are high risk; validate with robust out-of-sample testing and appropriate risk controls.
