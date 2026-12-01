"""
Selenium/Java Failure Injector
==============================
Mutates Selenium locators (`By.*` and `@FindBy(...)`) in Java Page Object and
Test classes to simulate realistic UI evolution and locator drift.
"""

from __future__ import annotations

import os
import random
import re
import sys
from typing import List, Optional, Tuple

FAILURE_SUFFIXES: Tuple[str, ...] = ("_broken", "//broken", ".broken", "_modified", "_v2")

LOCATOR_PATTERNS: List[Tuple[str, str]] = [
    (r'By\.id\("([^"]+)"\)', 'By.id("{}_broken")'),
    (r'By\.name\("([^"]+)"\)', 'By.name("{}_broken")'),
    (r'By\.xpath\("([^"]+)"\)', 'By.xpath("{}//broken")'),
    (r'By\.cssSelector\("([^"]+)"\)', 'By.cssSelector("{}.broken")'),
    (r'@FindBy\(id\s*=\s*"([^"]+)"\)', '@FindBy(id = "{}_broken")'),
    (r'@FindBy\(xpath\s*=\s*"([^"]+)"\)', '@FindBy(xpath = "{}//broken")'),
    (r'By\.linkText\("([^"]+)"\)', 'By.linkText("{}_broken")'),
    (r'By\.partialLinkText\("([^"]+)"\)', 'By.partialLinkText("{}_broken")'),
    (r'By\.className\("([^"]+)"\)', 'By.className("{}_broken")'),
    (r'By\.tagName\("([^"]+)"\)', 'By.tagName("{}_broken")'),
]


def inject_locator_failure_in_code(
    content: str,
    rng: Optional[random.Random] = None,
) -> Tuple[str, bool, Optional[str]]:
    """
    Mutate a single Selenium locator in Java source text.

    Returns:
        (mutated_content, was_modified, mutation_description)
    """
    generator = rng or random
    patterns = list(LOCATOR_PATTERNS)
    generator.shuffle(patterns)

    for pattern, _ in patterns:
        matches = list(re.finditer(pattern, content))
        if not matches:
            continue

        match = generator.choice(matches)
        original_value = match.group(1)
        match_text = match.group(0)
        if any(suffix in match_text for suffix in FAILURE_SUFFIXES):
            continue

        fail_suffix = generator.choice(FAILURE_SUFFIXES)
        broken_value = original_value + fail_suffix
        new_text = match_text.replace(f'"{original_value}"', f'"{broken_value}"')
        updated = content[: match.start()] + new_text + content[match.end() :]
        return updated, True, f"{original_value} -> {broken_value}"

    return content, False, None


def inject_locator_failure(
    file_path: str,
    rng: Optional[random.Random] = None,
) -> bool:
    """Mutate a Selenium locator directly in a Java file on disk."""
    with open(file_path, "r", encoding="utf-8") as f:
        content = f.read()

    updated, modified, description = inject_locator_failure_in_code(content, rng=rng)
    if modified:
        with open(file_path, "w", encoding="utf-8") as f:
            f.write(updated)
        print(f"Injected failure in {file_path}: {description}")
    return modified


def scan_and_inject(
    directory: str,
    probability: float = 0.2,
    seed: Optional[int] = None,
) -> int:
    """Walk a repository directory and inject locator failures into Test/Page Java files."""
    generator = random.Random(seed) if seed is not None else random
    injected_count = 0

    for root, _, files in os.walk(directory):
        for filename in sorted(files):
            if filename.endswith(".java") and ("Test" in filename or "Page" in filename):
                file_path = os.path.join(root, filename)
                if generator.random() < probability:
                    if inject_locator_failure(file_path, rng=generator):
                        injected_count += 1
    return injected_count


if __name__ == "__main__":
    target_dir = sys.argv[1] if len(sys.argv) > 1 else "dataset"
    print(f"Starting failure injection in {target_dir}...")
    count = scan_and_inject(target_dir)
    print(f"Failure injection complete. Modified {count} files.")
