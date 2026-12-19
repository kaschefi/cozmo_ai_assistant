"""Shared canonical router naming and display-order constants for benchmark scripts."""

from __future__ import annotations

TOOL_SCALE_PREFIXES = (
    "20-Tools-",
    "30-Tools-",
    "50-Tools-",
    "100-Tools-",
    "20_Tools_",
    "30_Tools_",
    "50_Tools_",
    "100_Tools_",
)

MODEL_ORDER = [
    "Baseline-LLM",
    "2-L-LLM",
    "1-L-Laya",
    "2-L-Laya",
    "1-L-Laya-TopK",
    "2-L-Laya-TopK",
]

MODEL_ORDER_DESC = list(reversed(MODEL_ORDER))

CANONICAL_MODEL_MAP = {
    "2_l_llm": "2-L-LLM",
    "2-l-llm": "2-L-LLM",
    "baseline_llm": "Baseline-LLM",
    "baseline-llm": "Baseline-LLM",
    "1_l_laya": "1-L-Laya",
    "1-l-laya": "1-L-Laya",
    "2_l_laya": "2-L-Laya",
    "2-l-laya": "2-L-Laya",
    "1_l_laya_topk": "1-L-Laya-TopK",
    "1-l-laya-topk": "1-L-Laya-TopK",
    "2_l_laya_topk": "2-L-Laya-TopK",
    "2-l-laya-topk": "2-L-Laya-TopK",
}


def strip_scale_prefix(exp_name: str) -> str:
    """Removes a tool-count prefix like `20-Tools-` or `100_Tools_` from an experiment name."""
    for prefix in TOOL_SCALE_PREFIXES:
        if prefix in exp_name:
            exp_name = exp_name.replace(prefix, "")
    return exp_name


def canonicalize_model_name(exp_name: str) -> str:
    """Normalizes an experiment or filename stem into its canonical router display name."""
    cleaned = strip_scale_prefix(exp_name)
    return CANONICAL_MODEL_MAP.get(cleaned.lower(), cleaned)
