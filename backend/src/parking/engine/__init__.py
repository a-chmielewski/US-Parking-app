"""Deterministic, traceable rule evaluation. No model calls, no I/O."""

from parking.engine.evaluate import Evaluation, evaluate
from parking.engine.schedule import HolidayCalendars

ENGINE_VERSION = "engine-v1"

__all__ = ["ENGINE_VERSION", "Evaluation", "HolidayCalendars", "evaluate"]
