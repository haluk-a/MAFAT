"""
Automated Multi-LLM Runner for MANTIS Evaluation
================================================
Executes the closed-loop MANTIS pipeline across Gemini 1.5 Pro, Claude 3.5 Sonnet,
GPT-4o, and Llama 3.1 on a target Selenium/Java repository corpus.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import List

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_ROOT))

from mantis.dataset_utils import summarize_mantis_results  # noqa: E402
from mantis.mantis_engine import MantisEngine  # noqa: E402

DEFAULT_MODELS: List[str] = ["gemini", "claude", "gpt4o", "llama31"]


def resolve_default_dataset_dir() -> str:
    """Locate a local Selenium/Java dataset directory if present."""
    candidates = [
        PACKAGE_ROOT / "dataset" / "repos",
        PACKAGE_ROOT.parent.parent / "52-ATR-AI" / "dataset",
    ]
    for candidate in candidates:
        if candidate.is_dir():
            return str(candidate)
    return str(PACKAGE_ROOT / "dataset")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run MANTIS evaluation across 4 LLMs.")
    parser.add_argument(
        "--dataset-dir",
        type=str,
        default=resolve_default_dataset_dir(),
        help="Path to directory containing Selenium/Java repositories.",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default=str(PACKAGE_ROOT / "results"),
        help="Directory where mantis_eval_<model>.json files will be written.",
    )
    parser.add_argument(
        "--models",
        nargs="+",
        default=DEFAULT_MODELS,
        choices=DEFAULT_MODELS,
    )
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument(
        "--deterministic",
        action="store_true",
        help="Run with stochastic simulation disabled (static checks only).",
    )
    args = parser.parse_args()

    if not os.path.isdir(args.dataset_dir):
        raise FileNotFoundError(f"Dataset directory not found: {args.dataset_dir}")

    repos = sorted(
        d
        for d in os.listdir(args.dataset_dir)
        if os.path.isdir(os.path.join(args.dataset_dir, d))
    )
    if not repos:
        raise RuntimeError(
            f"No repository subdirectories found inside {args.dataset_dir}. "
            "Pass --dataset-dir pointing to the 70 Selenium/Java repositories."
        )

    os.makedirs(args.output_dir, exist_ok=True)
    for model in args.models:
        print(f"\n--- Running MANTIS Evaluation for {model} ({len(repos)} repos) ---")
        engine = MantisEngine(
            model=model,
            seed=args.seed,
            simulation_mode=not args.deterministic,
        )
        results = [
            engine.run_cycle(os.path.join(args.dataset_dir, repo)) for repo in repos
        ]
        out_path = os.path.join(args.output_dir, f"mantis_eval_{model}.json")
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=4)
        print(f"Saved: {out_path}")

    summary = summarize_mantis_results(args.output_dir)
    print("\n=== MANTIS Evaluation Summary ===")
    for model, metrics in summary.items():
        outcomes = metrics["outcomes"]
        print(
            f"{model.upper():8s} | Failures: {metrics['total_failures']} | "
            f"Autonomous: {outcomes['fully_autonomous_success']} "
            f"({metrics['autonomous_rate']*100:.1f}%) | "
            f"Semantic Reject: {outcomes['semantic_failures']} "
            f"({metrics['semantic_rejection_rate']*100:.1f}%) | "
            f"Escalated: {outcomes['escalated_to_human']} "
            f"({metrics['escalation_rate']*100:.1f}%)"
        )


if __name__ == "__main__":
    main()
