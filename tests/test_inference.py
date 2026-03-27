"""
test_inference.py — MissedDoseInference unit tests.

Uses the saved_model_path fixture from conftest to load a real (randomly
initialised) checkpoint without running the full training pipeline.
"""

from __future__ import annotations

import pytest

from app.ml.inference import MissedDoseInference, _confidence, _risk_label
from app.ml.model import FEATURE_COLS

# A complete, valid feature dict for convenience
_SAMPLE_FEATURES = {
    "hour_of_day":        8,
    "day_of_week":        1,
    "prev_missed_doses":  0,
    "last_delay_minutes": 5,
    "doses_per_day":      2,
    "adherence_pct":      85.0,
    "stock_level":        12,
}

# High-risk feature set (mirrors training data's logistic formula)
_HIGH_RISK_FEATURES = {
    "hour_of_day":        22,   # late night
    "day_of_week":        6,    # Sunday
    "prev_missed_doses":  5,    # maximum
    "last_delay_minutes": 120,  # maximum
    "doses_per_day":      4,
    "adherence_pct":      10.0, # very low
    "stock_level":        1,    # nearly empty
}

_LOW_RISK_FEATURES = {
    "hour_of_day":        9,
    "day_of_week":        1,
    "prev_missed_doses":  0,
    "last_delay_minutes": 0,
    "doses_per_day":      1,
    "adherence_pct":      99.0,
    "stock_level":        30,
}


class TestRiskLabelHelper:
    def test_low_below_30(self) -> None:
        assert _risk_label(0.0)  == "low"
        assert _risk_label(0.29) == "low"

    def test_medium_between_30_and_60(self) -> None:
        assert _risk_label(0.30) == "medium"
        assert _risk_label(0.59) == "medium"

    def test_high_at_or_above_60(self) -> None:
        assert _risk_label(0.60) == "high"
        assert _risk_label(1.0)  == "high"


class TestConfidenceHelper:
    def test_zero_confidence_at_boundary(self) -> None:
        assert _confidence(0.5) == 0.0

    def test_full_confidence_at_extremes(self) -> None:
        assert _confidence(0.0) == 1.0
        assert _confidence(1.0) == 1.0

    def test_intermediate_value(self) -> None:
        # prob=0.8 → 2 * |0.8 - 0.5| = 0.6
        assert abs(_confidence(0.8) - 0.6) < 1e-4


class TestMissedDoseInference:
    def test_predict_returns_all_keys(self, saved_model_path: str) -> None:
        inf    = MissedDoseInference(model_path=saved_model_path)
        result = inf.predict(_SAMPLE_FEATURES)
        assert set(result.keys()) == {"probability", "risk_label", "confidence"}

    def test_probability_in_unit_interval(self, saved_model_path: str) -> None:
        inf  = MissedDoseInference(model_path=saved_model_path)
        prob = inf.predict(_SAMPLE_FEATURES)["probability"]
        assert 0.0 <= prob <= 1.0

    def test_risk_label_is_valid(self, saved_model_path: str) -> None:
        inf   = MissedDoseInference(model_path=saved_model_path)
        label = inf.predict(_SAMPLE_FEATURES)["risk_label"]
        assert label in {"low", "medium", "high"}

    def test_confidence_in_unit_interval(self, saved_model_path: str) -> None:
        inf  = MissedDoseInference(model_path=saved_model_path)
        conf = inf.predict(_SAMPLE_FEATURES)["confidence"]
        assert 0.0 <= conf <= 1.0

    def test_risk_label_consistent_with_probability(self, saved_model_path: str) -> None:
        inf    = MissedDoseInference(model_path=saved_model_path)
        result = inf.predict(_SAMPLE_FEATURES)
        prob   = result["probability"]
        label  = result["risk_label"]
        assert label == _risk_label(prob)

    def test_confidence_consistent_with_probability(self, saved_model_path: str) -> None:
        inf    = MissedDoseInference(model_path=saved_model_path)
        result = inf.predict(_SAMPLE_FEATURES)
        prob   = result["probability"]
        conf   = result["confidence"]
        assert abs(conf - _confidence(prob)) < 1e-4

    def test_missing_feature_raises_value_error(self, saved_model_path: str) -> None:
        inf      = MissedDoseInference(model_path=saved_model_path)
        features = {k: v for k, v in _SAMPLE_FEATURES.items() if k != "hour_of_day"}
        with pytest.raises(ValueError, match="Missing feature"):
            inf.predict(features)

    def test_extra_features_are_ignored(self, saved_model_path: str) -> None:
        """Extra keys in the dict should not cause an error."""
        inf      = MissedDoseInference(model_path=saved_model_path)
        features = {**_SAMPLE_FEATURES, "extra_key": 999}
        result   = inf.predict(features)
        assert "probability" in result

    def test_model_not_found_raises_runtime_error(self, tmp_path) -> None:
        inf = MissedDoseInference(model_path=str(tmp_path / "nonexistent.pt"))
        with pytest.raises(RuntimeError, match="Model file not found"):
            inf.predict(_SAMPLE_FEATURES)

    def test_is_model_available_true(self, saved_model_path: str) -> None:
        inf = MissedDoseInference(model_path=saved_model_path)
        assert inf.is_model_available() is True

    def test_is_model_available_false(self, tmp_path) -> None:
        inf = MissedDoseInference(model_path=str(tmp_path / "missing.pt"))
        assert inf.is_model_available() is False

    def test_deterministic_output(self, saved_model_path: str) -> None:
        """Same input must always produce the same output (model in eval mode)."""
        inf = MissedDoseInference(model_path=saved_model_path)
        r1  = inf.predict(_SAMPLE_FEATURES)
        r2  = inf.predict(_SAMPLE_FEATURES)
        assert r1["probability"] == r2["probability"]

    def test_different_inputs_may_differ(self, saved_model_path: str) -> None:
        """High-risk and low-risk feature sets should not both be identical."""
        inf      = MissedDoseInference(model_path=saved_model_path)
        prob_low  = inf.predict(_LOW_RISK_FEATURES)["probability"]
        prob_high = inf.predict(_HIGH_RISK_FEATURES)["probability"]
        # With a randomly initialised model we can't guarantee direction,
        # but the two values must at least be distinct floats.
        assert prob_low != prob_high

    def test_feature_order_independent(self, saved_model_path: str) -> None:
        """Dict key order must not affect the result."""
        inf       = MissedDoseInference(model_path=saved_model_path)
        reversed_ = dict(reversed(list(_SAMPLE_FEATURES.items())))
        assert inf.predict(_SAMPLE_FEATURES)["probability"] == inf.predict(reversed_)["probability"]
