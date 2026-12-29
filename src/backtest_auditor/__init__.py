"""Audit a daily backtest for the errors that make a bad strategy look good."""

from .audit import Declarations, audit
from .engine import backtest, sharpe

__all__ = ["Declarations", "audit", "backtest", "sharpe"]
