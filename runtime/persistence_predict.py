"""Persistence forecaster (tier T3): repeat the initial observation.

Dependency-free and exception-proof. It is both the Day-1 baseline submission
and the last-resort tier that every later predict.py falls back to.
"""
import math


def _clean(value):
    try:
        x = float(value)
    except (TypeError, ValueError):
        return 0.0
    return x if math.isfinite(x) else 0.0


def predict(initial, interventions, context):
    row = {name: _clean(value) for name, value in initial.items()}
    return [dict(row) for _ in range(len(interventions))]
