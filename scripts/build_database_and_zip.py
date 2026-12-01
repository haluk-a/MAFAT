"""
Reproducibility Database & Archive Builder
==========================================
Builds the consolidated SQLite database (`data/database.sqlite`), exports
CSV analytical summaries (`data/summary_by_model.csv`, `data/summary_by_category.csv`),
and optionally creates a distributable ACM/IEEE ZIP replication archive.

Uses only Python standard library modules so it can run in any minimal environment.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import sqlite3
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional


def parse_repositories_yaml(yaml_path: Path) -> List[Dict[str, Any]]:
    """
    Parse `dataset/repositories_70.yaml` cleanly using standard library tools.
    Falls back gracefully without requiring external PyYAML.
    """
    repos: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None

    with open(yaml_path, "r", encoding="utf-8") as f:
        for raw_line in f:
            line = raw_line.strip()
            if not line or line.startswith("#"):
                continue
            if line.startswith("- repo_id:"):
                if current is not None:
                    repos.append(current)
                current = {"repo_id": line.split(":", 1)[1].strip().strip('"')}
            elif current is not None and ":" in line:
                key, val = line.split(":", 1)
                key = key.strip()
                val = val.strip().strip('"')
                if key == "is_root":
                    current[key] = val.lower() == "true"
                else:
                    current[key] = val

    if current is not None:
        repos.append(current)
    return repos


def _collect_repo_metrics(repo_dir: Path) -> Dict[str, int]:
    """Compute Java file count, total LOC, and @Test count for a repo directory."""
    java_files = 0
    loc = 0
    test_cases = 0
    if not repo_dir.is_dir():
        return {"java_files": 0, "loc": 0, "test_cases": 0}

    for dp, _, filenames in os.walk(repo_dir):
        for fn in filenames:
            if fn.endswith(".java"):
                java_files += 1
                try:
                    with open(os.path.join(dp, fn), "r", encoding="utf-8", errors="ignore") as f:
                        lines = f.readlines()
                    loc += len(lines)
                    test_cases += len(re.findall(r"@Test\b", "".join(lines)))
                except OSError:
                    continue
    return {"java_files": java_files, "loc": loc, "test_cases": test_cases}


def build_sqlite_database(
    package_root: Path,
    db_path: Path,
    dataset_dir: Optional[Path] = None,
    results_dir: Optional[Path] = None,
) -> Dict[str, int]:
    """
    Create or rebuild `database.sqlite` from the 70-repo YAML catalog and empirical results.

    Returns:
        Dictionary of row counts inserted per table.
    """
    yaml_path = package_root / "dataset" / "repositories_70.yaml"
    empirical_path = package_root / "data" / "empirical_results.json"

    repos = parse_repositories_yaml(yaml_path)
    with open(empirical_path, "r", encoding="utf-8") as f:
        empirical = json.load(f)

    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()

    cur.execute(
        """
        CREATE TABLE repositories (
            repo_id TEXT PRIMARY KEY,
            project TEXT UNIQUE NOT NULL,
            root_project TEXT NOT NULL,
            is_root INTEGER NOT NULL,
            category TEXT NOT NULL,
            raw_category_tag TEXT NOT NULL,
            java_files INTEGER NOT NULL,
            loc INTEGER NOT NULL,
            test_cases INTEGER NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE mantis_evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            model TEXT NOT NULL,
            project TEXT NOT NULL,
            category TEXT NOT NULL,
            total_failures INTEGER NOT NULL,
            diagnoses_json TEXT NOT NULL,
            syntactic_failures INTEGER NOT NULL,
            semantic_failures INTEGER NOT NULL,
            escalated_to_human INTEGER NOT NULL,
            fully_autonomous_success INTEGER NOT NULL,
            escalation_reasons_json TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE model_summary (
            model TEXT PRIMARY KEY,
            display_name TEXT NOT NULL,
            total_diagnosed_failures INTEGER NOT NULL,
            syntactic_pass_rate REAL NOT NULL,
            semantic_rejection_rate REAL NOT NULL,
            escalation_rate REAL NOT NULL,
            fully_autonomous_success_rate REAL NOT NULL,
            primary_escalation_trigger TEXT NOT NULL,
            risk_category TEXT NOT NULL
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE security_audit (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_path TEXT NOT NULL,
            finding TEXT NOT NULL
        )
        """
    )

    # 1. Insert 70 repositories
    for repo in repos:
        metrics = (
            _collect_repo_metrics(dataset_dir / repo["project"])
            if dataset_dir and dataset_dir.is_dir()
            else {"java_files": 0, "loc": 0, "test_cases": 0}
        )
        cur.execute(
            """
            INSERT INTO repositories (
                repo_id, project, root_project, is_root, category,
                raw_category_tag, java_files, loc, test_cases
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                repo["repo_id"],
                repo["project"],
                repo["root_project"],
                1 if repo["is_root"] else 0,
                repo["category"],
                repo["raw_category_tag"],
                metrics["java_files"],
                metrics["loc"],
                metrics["test_cases"],
            ),
        )

    # 2. Insert 280 MANTIS evaluation records (70 repos x 4 models)
    models = empirical["study_metadata"]["models"]
    active_by_model = empirical["mantis_active_failures"]
    eval_rows = 0

    for model in models:
        eval_map: Dict[str, Dict[str, Any]] = {}
        raw_file = results_dir / f"mantis_eval_{model}.json" if results_dir else None
        if raw_file and raw_file.is_file():
            with open(raw_file, "r", encoding="utf-8") as f:
                for entry in json.load(f):
                    eval_map[entry["project"]] = entry
        else:
            for entry in active_by_model.get(model, []):
                eval_map[entry["project"]] = entry

        for repo in repos:
            proj = repo["project"]
            rec = eval_map.get(
                proj,
                {
                    "project": proj,
                    "category": repo["raw_category_tag"],
                    "total_failures": 0,
                    "diagnoses": {},
                    "outcomes": {
                        "syntactic_failures": 0,
                        "semantic_failures": 0,
                        "escalated_to_human": 0,
                        "fully_autonomous_success": 0,
                    },
                    "escalation_reasons": [],
                },
            )
            outcomes = rec["outcomes"]
            cur.execute(
                """
                INSERT INTO mantis_evaluations (
                    model, project, category, total_failures, diagnoses_json,
                    syntactic_failures, semantic_failures, escalated_to_human,
                    fully_autonomous_success, escalation_reasons_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    model,
                    proj,
                    repo["category"],
                    rec["total_failures"],
                    json.dumps(rec.get("diagnoses", {})),
                    outcomes["syntactic_failures"],
                    outcomes["semantic_failures"],
                    outcomes["escalated_to_human"],
                    outcomes["fully_autonomous_success"],
                    json.dumps(rec.get("escalation_reasons", [])),
                ),
            )
            eval_rows += 1

    # 3. Insert model summary rows
    for row in empirical["model_summary"]:
        cur.execute(
            """
            INSERT INTO model_summary (
                model, display_name, total_diagnosed_failures,
                syntactic_pass_rate, semantic_rejection_rate,
                escalation_rate, fully_autonomous_success_rate,
                primary_escalation_trigger, risk_category
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                row["model"],
                row["display_name"],
                row["total_diagnosed_failures"],
                row["syntactic_pass_rate"],
                row["semantic_rejection_rate"],
                row["escalation_rate"],
                row["fully_autonomous_success_rate"],
                row["primary_escalation_trigger"],
                row["risk_category"],
            ),
        )

    # 4. Insert RQ3 security audit findings
    sec_rows = 0
    for file_path, findings in empirical["rq3_security_audit"].items():
        for finding in findings:
            cur.execute(
                "INSERT INTO security_audit (file_path, finding) VALUES (?, ?)",
                (file_path, finding),
            )
            sec_rows += 1

    conn.commit()
    conn.close()

    return {
        "repositories": len(repos),
        "mantis_evaluations": eval_rows,
        "model_summary": len(empirical["model_summary"]),
        "security_audit": sec_rows,
    }


def export_csv_summaries(package_root: Path, db_path: Path) -> None:
    """Export analytical CSV summaries from `database.sqlite` into `data/`."""
    data_dir = package_root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()

    # Model summary CSV
    model_csv = data_dir / "summary_by_model.csv"
    rows = cur.execute(
        """
        SELECT model, display_name, total_diagnosed_failures, syntactic_pass_rate,
               semantic_rejection_rate, escalation_rate, fully_autonomous_success_rate,
               primary_escalation_trigger, risk_category
        FROM model_summary
        ORDER BY fully_autonomous_success_rate DESC, model ASC
        """
    ).fetchall()
    with open(model_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "model",
                "display_name",
                "total_diagnosed_failures",
                "syntactic_pass_rate",
                "semantic_rejection_rate",
                "escalation_rate",
                "fully_autonomous_success_rate",
                "primary_escalation_trigger",
                "risk_category",
            ]
        )
        writer.writerows(rows)

    # Architectural category distribution CSV
    cat_csv = data_dir / "summary_by_category.csv"
    cat_rows = cur.execute(
        """
        SELECT category,
               COUNT(*) AS repo_count,
               SUM(is_root) AS root_count,
               COUNT(*) - SUM(is_root) AS variant_count,
               SUM(java_files) AS total_java_files,
               SUM(loc) AS total_loc,
               SUM(test_cases) AS total_test_cases
        FROM repositories
        GROUP BY category
        ORDER BY repo_count DESC, category ASC
        """
    ).fetchall()
    with open(cat_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "category",
                "repo_count",
                "root_count",
                "variant_count",
                "total_java_files",
                "total_loc",
                "total_test_cases",
            ]
        )
        writer.writerows(cat_rows)

    conn.close()


def create_zip_archive(
    package_root: Path,
    zip_path: Path,
    include_dataset_dir: Optional[Path] = None,
) -> Path:
    """Bundle the complete experiment package (and optionally raw 70 repos) into a ZIP file."""
    excluded_dirs = {"__pycache__", ".pytest_cache", "venv", ".venv", ".git", "target"}

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for root, dirs, files in os.walk(package_root):
            dirs[:] = [d for d in dirs if d not in excluded_dirs and not d.endswith(".egg-info")]
            for fn in sorted(files):
                if fn.endswith(".pyc") or fn.endswith(".zip"):
                    continue
                full_path = Path(root) / fn
                arcname = Path(package_root.name) / full_path.relative_to(package_root)
                zf.write(full_path, arcname.as_posix())

        if include_dataset_dir and include_dataset_dir.is_dir():
            for root, dirs, files in os.walk(include_dataset_dir):
                dirs[:] = [d for d in dirs if d not in excluded_dirs]
                for fn in sorted(files):
                    full_path = Path(root) / fn
                    arcname = (
                        Path(package_root.name)
                        / "dataset"
                        / "full_70_repos"
                        / full_path.relative_to(include_dataset_dir)
                    )
                    zf.write(full_path, arcname.as_posix())

    return zip_path


def main() -> None:
    package_root = Path(__file__).resolve().parent.parent
    parser = argparse.ArgumentParser(
        description="Build MANTIS SQLite database, CSV summaries, and ZIP replication archive."
    )
    parser.add_argument(
        "--dataset-dir",
        type=str,
        default=None,
        help="Optional path to the 70 Selenium/Java repositories to compute LOC/test counts.",
    )
    parser.add_argument(
        "--results-dir",
        type=str,
        default=None,
        help="Optional path to raw mantis_eval_*.json files.",
    )
    parser.add_argument(
        "--zip",
        action="store_true",
        help="Export a single distributable ZIP archive next to the package folder.",
    )
    parser.add_argument(
        "--include-dataset-dir",
        type=str,
        default=None,
        help="Optional path to bundle full 70-repo Java sources inside the ZIP archive.",
    )
    args = parser.parse_args()

    db_path = package_root / "data" / "database.sqlite"
    dataset_path = Path(args.dataset_dir) if args.dataset_dir else None
    results_path = Path(args.results_dir) if args.results_dir else None

    counts = build_sqlite_database(
        package_root=package_root,
        db_path=db_path,
        dataset_dir=dataset_path,
        results_dir=results_path,
    )
    export_csv_summaries(package_root=package_root, db_path=db_path)
    print(f"Built SQLite database at: {db_path}")
    print(f"Table row counts: {counts}")

    if args.zip:
        zip_out = package_root.parent / "mantis-experiment-package.zip"
        inc_ds = Path(args.include_dataset_dir) if args.include_dataset_dir else None
        create_zip_archive(package_root=package_root, zip_path=zip_out, include_dataset_dir=inc_ds)
        print(f"Created ZIP archive at: {zip_out}")


if __name__ == "__main__":
    main()
