"""Options anomaly detection and strong-buy flagging.

This module defines a scoring framework that can be fed with intraday option
market snapshots. It is intentionally data-source agnostic so you can connect
it to any broker or public API.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Tuple


@dataclass(frozen=True)
class OptionSnapshot:
    symbol: str
    spot_price: float
    call_volume: int
    put_volume: int
    call_oi: int
    put_oi: int
    net_delta_notional: float
    iv_rank: float
    iv_change_1d: float
    options_premium_notional: float
    dark_pool_buy_ratio: float
    short_interest_ratio: float
    days_to_expiry_focus: int


@dataclass(frozen=True)
class SignalResult:
    name: str
    raw_value: float
    score_0_to_1: float
    note: str


@dataclass(frozen=True)
class StrongBuyDecision:
    symbol: str
    total_score_0_to_100: float
    signals: List[SignalResult]
    is_strong_buy: bool
    rationale: str


DEFAULT_WEIGHTS: Dict[str, float] = {
    "flow_conviction": 0.26,
    "call_put_imbalance": 0.16,
    "oi_acceleration": 0.12,
    "iv_regime_shift": 0.14,
    "dealer_positioning": 0.16,
    "cross_tape_confirmation": 0.10,
    "squeeze_setup": 0.06,
}


class OptionsAnomalyScorer:
    """Scores a symbol snapshot for directional anomaly quality.

    Model intuition:
    1. Look for aggressive call flow with enough notional size.
    2. Confirm flow is opening (OI grows) and not just closing noise.
    3. Require implied-vol behavior consistent with informed positioning.
    4. Add confirmation from dark pools / short-interest regime.
    5. Convert to a 0-100 score and mark strong-buy above threshold.
    """

    def __init__(self, threshold: float = 72.0, weights: Dict[str, float] | None = None):
        self.threshold = threshold
        self.weights = weights or DEFAULT_WEIGHTS

    @staticmethod
    def _clip_0_1(value: float) -> float:
        return max(0.0, min(1.0, value))

    def _flow_conviction(self, s: OptionSnapshot) -> SignalResult:
        # Scale notional: 5M+ is treated as fully conviction-sized.
        score = self._clip_0_1(s.options_premium_notional / 5_000_000)
        return SignalResult(
            name="flow_conviction",
            raw_value=s.options_premium_notional,
            score_0_to_1=score,
            note="Premium notional concentrated in calls.",
        )

    def _call_put_imbalance(self, s: OptionSnapshot) -> SignalResult:
        denominator = max(1, s.put_volume)
        ratio = s.call_volume / denominator
        score = self._clip_0_1((ratio - 1.0) / 2.5)  # >3.5x calls saturates score
        return SignalResult(
            name="call_put_imbalance",
            raw_value=ratio,
            score_0_to_1=score,
            note="Call/put volume ratio.",
        )

    def _oi_acceleration(self, s: OptionSnapshot) -> SignalResult:
        denominator = max(1, s.put_oi)
        ratio = s.call_oi / denominator
        score = self._clip_0_1((ratio - 1.0) / 2.0)
        return SignalResult(
            name="oi_acceleration",
            raw_value=ratio,
            score_0_to_1=score,
            note="Call open-interest growth relative to puts.",
        )

    def _iv_regime_shift(self, s: OptionSnapshot) -> SignalResult:
        # Healthy directional setup often has moderate-high IV rank and positive IV delta.
        iv_rank_component = self._clip_0_1((s.iv_rank - 25) / 45)
        iv_delta_component = self._clip_0_1((s.iv_change_1d + 4) / 10)
        score = 0.6 * iv_rank_component + 0.4 * iv_delta_component
        return SignalResult(
            name="iv_regime_shift",
            raw_value=s.iv_change_1d,
            score_0_to_1=score,
            note="Implied-vol regime supports informed flow.",
        )

    def _dealer_positioning(self, s: OptionSnapshot) -> SignalResult:
        # Large positive net delta notional can force dealers to chase underlying.
        score = self._clip_0_1(s.net_delta_notional / 150_000_000)
        return SignalResult(
            name="dealer_positioning",
            raw_value=s.net_delta_notional,
            score_0_to_1=score,
            note="Potential for dealer hedging pressure upward.",
        )

    def _cross_tape_confirmation(self, s: OptionSnapshot) -> SignalResult:
        # Dark pool prints confirming buy-side activity.
        score = self._clip_0_1((s.dark_pool_buy_ratio - 0.5) / 0.35)
        return SignalResult(
            name="cross_tape_confirmation",
            raw_value=s.dark_pool_buy_ratio,
            score_0_to_1=score,
            note="Dark-pool buy-side confirmation.",
        )

    def _squeeze_setup(self, s: OptionSnapshot) -> SignalResult:
        # Elevated short interest can amplify a breakout catalyst.
        score = self._clip_0_1((s.short_interest_ratio - 0.08) / 0.14)
        return SignalResult(
            name="squeeze_setup",
            raw_value=s.short_interest_ratio,
            score_0_to_1=score,
            note="Short-interest conditions for squeeze.",
        )

    def evaluate(self, snapshot: OptionSnapshot) -> StrongBuyDecision:
        signal_builders = [
            self._flow_conviction,
            self._call_put_imbalance,
            self._oi_acceleration,
            self._iv_regime_shift,
            self._dealer_positioning,
            self._cross_tape_confirmation,
            self._squeeze_setup,
        ]

        signals = [builder(snapshot) for builder in signal_builders]

        weighted = 0.0
        for sig in signals:
            weighted += self.weights[sig.name] * sig.score_0_to_1

        total_score = round(weighted * 100, 2)
        is_strong_buy = total_score >= self.threshold

        if is_strong_buy:
            rationale = "High-conviction call flow with supportive microstructure confirms strong-buy conditions."
        else:
            rationale = "Anomaly detected, but quality/confidence is below strong-buy threshold."

        return StrongBuyDecision(
            symbol=snapshot.symbol,
            total_score_0_to_100=total_score,
            signals=signals,
            is_strong_buy=is_strong_buy,
            rationale=rationale,
        )


def top_contributors(decision: StrongBuyDecision, n: int = 3) -> List[Tuple[str, float]]:
    sorted_signals = sorted(decision.signals, key=lambda s: s.score_0_to_1, reverse=True)
    return [(s.name, round(s.score_0_to_1, 3)) for s in sorted_signals[:n]]
