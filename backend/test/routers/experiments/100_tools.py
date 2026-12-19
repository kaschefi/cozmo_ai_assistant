# backend/test/routers/experiments/100_tools.py
"""100 Tools Router Benchmark Experiment (thin wrapper over `runner.py`)."""

from typing import Any, Dict, List

from .runner import run_cli, run_scaled_experiment

NUM_TOOLS = 100


def run_100_tools_experiment(
    selected_model: str = "all",
    project_name: str = "MoKa-Router-Benchmark",
    force_refresh: bool = False,
    phase: str = "phase3",
) -> List[Dict[str, Any]]:
    return run_scaled_experiment(
        num_tools=NUM_TOOLS,
        selected_model=selected_model,
        project_name=project_name,
        force_refresh=force_refresh,
        phase=phase,
    )


if __name__ == "__main__":
    run_cli(NUM_TOOLS)
