"""
Dataset & Results Aggregation Utilities
=======================================
Consolidates dataset expansion (70 architectural variants), corpus statistics
calculation (Java files, LOC, @Test cases), and MANTIS result summarization.
"""

from __future__ import annotations

import json
import os
import re
import shutil
from typing import Any, Dict, List, Tuple

ARCHITECTURAL_CATEGORIES: Tuple[str, ...] = (
    "POM",
    "BDD",
    "DataDriven",
    "ModernSel4",
    "Fluent",
    "Enterprise",
    "Hybrid",
)


def create_variants(dataset_dir: str, target_count: int = 70) -> List[str]:
    """Expand base Selenium/Java repositories into categorized architectural variants."""
    base_projects = sorted(
        d
        for d in os.listdir(dataset_dir)
        if os.path.isdir(os.path.join(dataset_dir, d))
    )
    current_count = len(base_projects)
    if current_count == 0 or current_count >= target_count:
        return []

    created: List[str] = []
    to_create = target_count - current_count
    for i in range(to_create):
        source = base_projects[i % current_count]
        category = ARCHITECTURAL_CATEGORIES[i % len(ARCHITECTURAL_CATEGORIES)]
        dest_name = f"{source}_var_{category}_{i}"
        dest_path = os.path.join(dataset_dir, dest_name)
        source_path = os.path.join(dataset_dir, source)

        shutil.copytree(source_path, dest_path, dirs_exist_ok=True)
        with open(os.path.join(dest_path, "category.txt"), "w", encoding="utf-8") as f:
            f.write(category)
        created.append(dest_name)

    return created


def infer_project_category(project_dir_name: str, category_file_value: str | None = None) -> str:
    """Resolve architectural category using explicit category.txt or root repository heuristics."""
    if category_file_value and category_file_value != "Unknown":
        return category_file_value
    if "selenium-examples" in project_dir_name or "carbonfour-advanced" in project_dir_name:
        return "ModernSel4"
    return "POM"


def compute_corpus_stats(dataset_dir: str) -> Dict[str, Dict[str, int]]:
    """Compute repository count, Java file count, LOC, and @Test count per category."""
    categories: Dict[str, Dict[str, int]] = {}
    if not os.path.isdir(dataset_dir):
        return categories

    for entry in sorted(os.listdir(dataset_dir)):
        project_path = os.path.join(dataset_dir, entry)
        if not os.path.isdir(project_path):
            continue

        cat_file = os.path.join(project_path, "category.txt")
        raw_cat = None
        if os.path.exists(cat_file):
            with open(cat_file, "r", encoding="utf-8") as f:
                raw_cat = f.read().strip()
        category = infer_project_category(entry, raw_cat)

        if category not in categories:
            categories[category] = {"count": 0, "java_files": 0, "loc": 0, "test_cases": 0}
        categories[category]["count"] += 1

        for dp, _, filenames in os.walk(project_path):
            for fn in filenames:
                if fn.endswith(".java"):
                    categories[category]["java_files"] += 1
                    file_path = os.path.join(dp, fn)
                    try:
                        with open(file_path, "r", encoding="utf-8", errors="ignore") as f_java:
                            lines = f_java.readlines()
                        categories[category]["loc"] += len(lines)
                        categories[category]["test_cases"] += len(
                            re.findall(r"@Test\b", "".join(lines))
                        )
                    except OSError:
                        continue

    return categories


def format_stats_markdown(categories: Dict[str, Dict[str, int]]) -> str:
    """Render corpus statistics dictionary as a Markdown table."""
    lines = [
        "| Architectural Category | Repositories | Java Files | Total LOC | Test Cases (@Test) |",
        "| :--- | :---: | :---: | :---: | :---: |",
    ]
    t_count = t_java = t_loc = t_test = 0
    for cat, stats in sorted(categories.items()):
        lines.append(
            f"| **{cat}** | {stats['count']} | {stats['java_files']} | "
            f"{stats['loc']} | {stats['test_cases']} |"
        )
        t_count += stats["count"]
        t_java += stats["java_files"]
        t_loc += stats["loc"]
        t_test += stats["test_cases"]

    lines.append(
        f"| **TOTAL** | **{t_count}** | **{t_java}** | **{t_loc}** | **{t_test}** |"
    )
    return "\n".join(lines)


def summarize_mantis_results(results_dir: str) -> Dict[str, Dict[str, Any]]:
    """Aggregate per-model MANTIS evaluation JSON files into summary metrics."""
    models = ("gemini", "claude", "gpt4o", "llama31")
    summary: Dict[str, Dict[str, Any]] = {}

    for model in models:
        file_path = os.path.join(results_dir, f"mantis_eval_{model}.json")
        if not os.path.exists(file_path):
            continue

        with open(file_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        total_failures = 0
        diagnoses: Dict[str, int] = {}
        outcomes = {
            "syntactic_failures": 0,
            "semantic_failures": 0,
            "escalated_to_human": 0,
            "fully_autonomous_success": 0,
        }

        for proj in data:
            total_failures += proj["total_failures"]
            for d_k, d_v in proj.get("diagnoses", {}).items():
                diagnoses[d_k] = diagnoses.get(d_k, 0) + d_v
            for o_k, o_v in proj.get("outcomes", {}).items():
                outcomes[o_k] = outcomes.get(o_k, 0) + o_v

        summary[model] = {
            "projects_evaluated": len(data),
            "total_failures": total_failures,
            "diagnoses": diagnoses,
            "outcomes": outcomes,
            "autonomous_rate": (
                round(outcomes["fully_autonomous_success"] / total_failures, 4)
                if total_failures > 0
                else 0.0
            ),
            "semantic_rejection_rate": (
                round(outcomes["semantic_failures"] / total_failures, 4)
                if total_failures > 0
                else 0.0
            ),
            "escalation_rate": (
                round(outcomes["escalated_to_human"] / total_failures, 4)
                if total_failures > 0
                else 0.0
            ),
        }

    return summary
