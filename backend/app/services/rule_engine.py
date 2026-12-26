"""Backward-compatible import for monitoring rule evaluation."""

from app.services.monitoring.rule_engine import evaluate_enabled_rules

__all__ = ["evaluate_enabled_rules"]
