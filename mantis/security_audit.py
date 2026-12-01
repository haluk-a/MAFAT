"""
RQ3 Static Security & Flakiness Auditor
=======================================
Detects security smells and technical-debt anti-patterns in Selenium/Java code:
1. Hardcoded passwords/credentials
2. Hardcoded Thread.sleep delays (flakiness smell)
3. JavascriptExecutor .executeScript(...) calls (potential XSS/injection)
4. Brittle absolute/indexed XPaths (//div[n]/div[m])
"""

from __future__ import annotations

import argparse
import json
import os
import re
from typing import Dict, List, Optional


def audit_security_content(content: str) -> List[str]:
    """Scan Java source code text and return a list of detected security/flakiness smells."""
    findings: List[str] = []

    if re.search(r'password\s*=\s*"[^"]+"', content, re.IGNORECASE):
        findings.append("Potential hardcoded password")

    if "Thread.sleep" in content:
        findings.append("Use of Thread.sleep (anti-pattern)")

    if ".executeScript(" in content:
        findings.append("Use of executeScript (potential XSS/Injection risk)")

    if re.search(r"xpath.*//div\[\d+\]/div\[\d+\]", content, re.IGNORECASE):
        findings.append("Brittle absolute/indexed XPath detected")

    return findings


def audit_security(file_path: str) -> List[str]:
    """Read a Java file from disk and return its security/flakiness audit findings."""
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()
    return audit_security_content(content)


def audit_directory(
    dataset_dir: str,
    output_file: Optional[str] = None,
) -> Dict[str, List[str]]:
    """Scan all Java files in a dataset directory and optionally write JSON findings."""
    all_findings: Dict[str, List[str]] = {}

    for root, _, files in os.walk(dataset_dir):
        for filename in sorted(files):
            if filename.endswith(".java"):
                full_path = os.path.join(root, filename)
                findings = audit_security(full_path)
                if findings:
                    rel_path = os.path.relpath(full_path, start=os.path.dirname(os.path.abspath(dataset_dir)))
                    all_findings[rel_path] = findings

    if output_file:
        os.makedirs(os.path.dirname(os.path.abspath(output_file)), exist_ok=True)
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(all_findings, f, indent=4)

    return all_findings


def main() -> None:
    parser = argparse.ArgumentParser(description="Run RQ3 static security audit on Selenium/Java corpus.")
    parser.add_argument("--dataset-dir", type=str, default="dataset")
    parser.add_argument("--output-file", type=str, default="results/rq3_security_audit.json")
    args = parser.parse_args()

    findings = audit_directory(args.dataset_dir, output_file=args.output_file)
    print(f"Audit complete. Findings saved for {len(findings)} files to {args.output_file}.")


if __name__ == "__main__":
    main()
