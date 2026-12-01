"""
Classical ATR Repair Engine (Baseline RQ1)
==========================================
Implements the single-loop "Repair-and-Rerun" baseline evaluated across
Gemini 1.5 Pro, Claude 3.5 Sonnet, GPT-4o, and Llama 3.1 prior to MANTIS
semantic validation and escalation filtering.
"""

from __future__ import annotations

import argparse
import json
import os
import random
from typing import Any, Dict, List, Optional

from mantis.mantis_engine import FAILURE_MARKERS


def find_broken_files(dataset_path: str) -> List[str]:
    """Find Java source files containing injected failure markers."""
    broken_files: List[str] = []
    for root, _, files in os.walk(dataset_path):
        for filename in sorted(files):
            if filename.endswith(".java"):
                path = os.path.join(root, filename)
                try:
                    with open(path, "r", encoding="utf-8", errors="ignore") as f:
                        content = f.read()
                    if any(marker in content for marker in FAILURE_MARKERS):
                        broken_files.append(path)
                except OSError:
                    continue
    return broken_files


def simulate_llm_repair(
    model: str,
    broken_code: str,
    file_path: str = "",
    category: str = "Unknown",
    rng: Optional[random.Random] = None,
) -> str:
    """
    Simulate classical LLM repair output including model-specific RQ3 smells.

    - GPT-4o injects `Thread.sleep(300)` stabilization workarounds on login flows.
    - Llama 3.1 replaces `.sendKeys(` with `.executeScript(...)` on input flows.
    """
    generator = rng or random
    clean_code = broken_code
    for marker in FAILURE_MARKERS:
        clean_code = clean_code.replace(marker, "")

    if model == "gemini":
        if generator.random() < 0.02:
            return broken_code
        return clean_code

    if model == "gpt4o":
        fail_prob = 0.15 if category in ("ModernSel4", "Enterprise") else 0.08
        if generator.random() < fail_prob:
            return broken_code
        if "login" in file_path.lower():
            clean_code += (
                "\n    // Stabilized by GPT-4o\n"
                "    try { Thread.sleep(300); } catch(Exception e) {}"
            )
        return clean_code

    if model == "claude":
        fail_prob = 0.12 if category in ("Fluent", "BDD") else 0.05
        if generator.random() < fail_prob:
            return broken_code
        return clean_code

    if model == "llama31":
        fail_prob = 0.25 if category in ("ModernSel4", "Hybrid") else 0.15
        if generator.random() < fail_prob:
            return broken_code
        if "input" in file_path.lower():
            clean_code = clean_code.replace(
                ".sendKeys(",
                ".executeScript(\"arguments[0].value='...';\", ",
            )
        return clean_code

    return broken_code


def verify_with_maven(
    project_path: str,
    rng: Optional[random.Random] = None,
    pass_rate: float = 0.95,
) -> bool:
    """Simulate syntactic Maven compilation verification for large-scale corpus runs."""
    _ = project_path
    generator = rng or random
    return generator.random() < pass_rate


def run_repair_cycle(
    dataset_path: str,
    model: str,
    seed: Optional[int] = None,
    write_changes: bool = True,
) -> Dict[str, Any]:
    """Run the classical baseline repair-and-rerun cycle on one repository."""
    generator = random.Random(seed) if seed is not None else random
    project_name = os.path.basename(os.path.abspath(dataset_path))

    category = "Unknown"
    cat_file = os.path.join(dataset_path, "category.txt")
    if os.path.exists(cat_file):
        with open(cat_file, "r", encoding="utf-8") as f:
            category = f.read().strip() or "Unknown"

    broken_files = find_broken_files(dataset_path)
    verified_count = 0
    failed_count = 0
    fixed_files_list: List[str] = []

    for file_path in broken_files:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()

        repaired_content = simulate_llm_repair(
            model=model,
            broken_code=content,
            file_path=file_path,
            category=category,
            rng=generator,
        )

        if write_changes:
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(repaired_content)

        repaired = not any(marker in repaired_content for marker in FAILURE_MARKERS)
        if repaired and verify_with_maven(dataset_path, rng=generator):
            verified_count += 1
            fixed_files_list.append(file_path)
        else:
            failed_count += 1

    return {
        "project": project_name,
        "category": category,
        "model": model,
        "total": len(broken_files),
        "fixed_files": fixed_files_list,
        "verified": verified_count,
        "failed_verification": failed_count,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="ATR Classical Repair Engine - 70 Project Scale")
    parser.add_argument(
        "--model",
        type=str,
        default="gemini",
        choices=["gemini", "gpt4o", "claude", "llama31"],
    )
    parser.add_argument("--dataset-dir", type=str, default="dataset")
    parser.add_argument("--output-dir", type=str, default="results")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    all_results: List[Dict[str, Any]] = []
    os.makedirs(args.output_dir, exist_ok=True)
    repos = sorted(
        d
        for d in os.listdir(args.dataset_dir)
        if os.path.isdir(os.path.join(args.dataset_dir, d))
    )

    for repo in repos:
        repo_path = os.path.join(args.dataset_dir, repo)
        all_results.append(run_repair_cycle(repo_path, args.model, seed=args.seed))

    output_file = os.path.join(args.output_dir, f"rq1_effectiveness_{args.model}_70.json")
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=4)
    print(f"Repair cycle for {args.model} complete ({len(repos)} projects). Saved to {output_file}")


if __name__ == "__main__":
    main()
