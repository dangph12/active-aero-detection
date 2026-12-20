"""Residual analysis, sensitivity evaluation, and confounder diagnostics."""

from server.detector.analysis.confounders import analyze_confounders
from server.detector.analysis.metrics import roc_auc, summarize, tpr_at_fpr
from server.detector.analysis.sensitivity import kz_sensitivity_sweep

__all__ = [
    "analyze_confounders",
    "kz_sensitivity_sweep",
    "roc_auc",
    "summarize",
    "tpr_at_fpr",
]
