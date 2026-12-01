"""
Pytest Verification Suite for MANTIS Reproducibility Package
============================================================
Verifies the 70-repository YAML catalog, consolidated empirical JSON records,
MANTIS closed-loop multi-agent logic (Diagnosis, Semantic Validation, Escalation),
failure injection, RQ3 static security auditing, prompt templates, and SQLite builder.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

import pytest

PACKAGE_ROOT = Path(__file__).resolve().parent.parent
if str(PACKAGE_ROOT) not in sys.path:
    sys.path.insert(0, str(PACKAGE_ROOT))

from mantis.failure_injector import (  # noqa: E402
    FAILURE_SUFFIXES,
    inject_locator_failure,
    inject_locator_failure_in_code,
)
from mantis.mantis_engine import (  # noqa: E402
    MantisDiagnosisAgent,
    MantisEngine,
    MantisEscalationAgent,
    MantisSemanticValidationAgent,
)
from mantis.repair_engine import run_repair_cycle, simulate_llm_repair  # noqa: E402
from mantis.security_audit import audit_security_content  # noqa: E402
from scripts.build_database_and_zip import (  # noqa: E402
    build_sqlite_database,
    parse_repositories_yaml,
)


# ----------------------------------------------------------------------
# 1. CORPUS CATALOG & EMPIRICAL DATA INTEGRITY
# ----------------------------------------------------------------------
def test_repositories_yaml_catalog_integrity():
    """Verify dataset/repositories_70.yaml contains 70 repos (15 roots + 55 variants)."""
    yaml_path = PACKAGE_ROOT / "dataset" / "repositories_70.yaml"
    assert yaml_path.is_file(), f"Missing repository catalog: {yaml_path}"

    repos = parse_repositories_yaml(yaml_path)
    assert len(repos) == 70, f"Expected 70 repositories, got {len(repos)}"

    roots = [r for r in repos if r["is_root"]]
    variants = [r for r in repos if not r["is_root"]]
    assert len(roots) == 15
    assert len(variants) == 55

    cat_counts = Counter(r["category"] for r in repos)
    assert cat_counts == {
        "POM": 21,
        "ModernSel4": 10,
        "BDD": 8,
        "DataDriven": 8,
        "Fluent": 8,
        "Enterprise": 8,
        "Hybrid": 7,
    }


def test_empirical_results_json_integrity():
    """Verify consolidated empirical_results.json matches study metadata and RQ3 findings."""
    emp_path = PACKAGE_ROOT / "data" / "empirical_results.json"
    assert emp_path.is_file(), f"Missing empirical results JSON: {emp_path}"

    with open(emp_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    meta = data["study_metadata"]
    assert meta["corpus_repositories"] == 70
    assert meta["root_repositories"] == 15
    assert meta["architectural_variants"] == 55
    assert set(meta["models"]) == {"gemini", "claude", "gpt4o", "llama31"}
    assert len(data["model_summary"]) == 4

    rq3 = data["rq3_security_audit"]
    assert len(rq3) == 7
    assert sum(len(v) for v in rq3.values()) == 9


def test_mantis_empirical_metrics_reproducibility():
    """Verify exact per-model outcomes across the 7 active diagnosed failure cases."""
    emp_path = PACKAGE_ROOT / "data" / "empirical_results.json"
    with open(emp_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    active = data["mantis_active_failures"]
    expected = {
        "gemini": (7, 0, 0),
        "claude": (7, 0, 0),
        "gpt4o": (5, 1, 1),
        "llama31": (6, 0, 1),
    }

    for model, (exp_auto, exp_sem, exp_esc) in expected.items():
        records = active[model]
        assert len(records) == 7
        tot_auto = sum(r["outcomes"]["fully_autonomous_success"] for r in records)
        tot_sem = sum(r["outcomes"]["semantic_failures"] for r in records)
        tot_esc = sum(r["outcomes"]["escalated_to_human"] for r in records)
        assert (tot_auto, tot_sem, tot_esc) == (exp_auto, exp_sem, exp_esc)


# ----------------------------------------------------------------------
# 2. MANTIS MULTI-AGENT LOGIC TESTS
# ----------------------------------------------------------------------
def test_diagnosis_agent_failure_categories():
    """Verify MantisDiagnosisAgent classifies all 6 ATME failure categories."""
    import random

    agent = MantisDiagnosisAgent(rng=random.Random(42))

    assert agent.diagnose("LoginPage.java", "POM", "Thread.sleep(500);") == "Timing Instability"
    assert agent.diagnose("Steps.java", "BDD", 'By.id("go")') == "Workflow Evolution"
    assert (
        agent.diagnose("DockerChromeCdpTest.java", "Environment", "new RemoteWebDriver()")
        == "Environment-Specific Failure"
    )
    assert agent.diagnose("LoginPage.java", "POM", 'By.id("submit_broken")') == "Locator Drift"

    enterprise_diag = agent.diagnose("BaseTest.java", "Enterprise", "By.name('q')")
    assert enterprise_diag in ("Assertion Drift", "Dependency Evolution")


def test_semantic_validator_rejects_unresolved_markers():
    """Verify unresolved failure markers fail syntactic validation."""
    validator = MantisSemanticValidationAgent()
    valid, reason = validator.validate(
        model="gemini",
        category="POM",
        repaired_code='driver.findElement(By.id("login_broken"));',
        original_broken='driver.findElement(By.id("login_broken"));',
        simulation_mode=False,
    )
    assert valid is False
    assert "Syntactic Failure" in reason


def test_semantic_validator_rejects_assertion_weakening():
    """Verify Semantic Validation blocks dropped assertions and tautological checks."""
    validator = MantisSemanticValidationAgent()

    original = (
        'driver.findElement(By.id("submit_broken")).click();\n'
        'assertEquals("Dashboard", driver.getTitle());'
    )
    weakened_dropped = 'driver.findElement(By.id("submit")).click();'
    weakened_tautology = (
        'driver.findElement(By.id("submit")).click();\n'
        'assertTrue(true);'
    )

    ok1, reason1 = validator.validate(
        "gpt4o", "Hybrid", weakened_dropped, original, simulation_mode=False
    )
    ok2, reason2 = validator.validate(
        "gpt4o", "Hybrid", weakened_tautology, original, simulation_mode=False
    )

    assert ok1 is False and "Assertion Weakening" in reason1
    assert ok2 is False and "Assertion Weakening" in reason2


def test_escalation_agent_flags_xss_and_thread_sleep():
    """Verify Escalation Agent flags newly introduced executeScript, Thread.sleep, and secrets."""
    escalator = MantisEscalationAgent()
    orig = 'driver.findElement(By.id("user_broken")).sendKeys("alice");'

    xss_patch = '((JavascriptExecutor) driver).executeScript("arguments[0].click();", btn);'
    sleep_patch = 'Thread.sleep(500); driver.findElement(By.id("user")).sendKeys("alice");'
    cred_patch = 'String password = "secret123";'
    safe_patch = 'new WebDriverWait(driver, Duration.ofSeconds(10)).until(d -> d.findElement(By.id("user")));'

    esc_xss, msg_xss = escalator.evaluate_risk("llama31", xss_patch, orig, simulation_mode=False)
    esc_sleep, msg_sleep = escalator.evaluate_risk("gpt4o", sleep_patch, orig, simulation_mode=False)
    esc_cred, msg_cred = escalator.evaluate_risk("claude", cred_patch, orig, simulation_mode=False)
    esc_safe, msg_safe = escalator.evaluate_risk("gemini", safe_patch, orig, simulation_mode=False)

    assert esc_xss is True and "XSS" in msg_xss
    assert esc_sleep is True and "Thread.sleep" in msg_sleep
    assert esc_cred is True and "credential" in msg_cred.lower()
    assert esc_safe is False and msg_safe == "None"


# ----------------------------------------------------------------------
# 3. INJECTION, END-TO-END CYCLE, CLASSICAL BASELINE & SAST AUDIT
# ----------------------------------------------------------------------
def test_failure_injector_mutates_selenium_locators():
    """Verify failure injector mutates Selenium locators cleanly in memory."""
    import random

    sample_java = (
        'public class LoginPage {\n'
        '    @FindBy(id = "login-btn")\n'
        '    WebElement btn;\n'
        '    public void clickBtn() { driver.findElement(By.xpath("//button")).click(); }\n'
        '}\n'
    )
    mutated, modified, desc = inject_locator_failure_in_code(
        sample_java, rng=random.Random(7)
    )
    assert modified is True
    assert desc is not None
    assert any(suffix in mutated for suffix in FAILURE_SUFFIXES)


def test_end_to_end_mantis_cycle_on_temp_java_repo(tmp_path):
    """Verify full inject -> diagnose -> repair -> validate -> accept loop."""
    repo_dir = tmp_path / "sample_pom"
    src_dir = repo_dir / "src" / "test" / "java"
    src_dir.mkdir(parents=True)
    (repo_dir / "category.txt").write_text("POM", encoding="utf-8")

    java_file = src_dir / "LoginTest.java"
    java_file.write_text(
        'public class LoginTest {\n'
        '    public void testLogin() {\n'
        '        driver.findElement(By.id("submitBtn")).click();\n'
        '        assertEquals("Home", driver.getTitle());\n'
        '    }\n'
        '}\n',
        encoding="utf-8",
    )

    import random

    assert inject_locator_failure(str(java_file), rng=random.Random(42)) is True

    engine = MantisEngine(model="gemini", seed=42, simulation_mode=False)
    res = engine.run_cycle(str(repo_dir))

    assert res["project"] == "sample_pom"
    assert res["category"] == "POM"
    assert res["total_failures"] == 1
    assert res["diagnoses"] == {"Locator Drift": 1}
    assert res["outcomes"]["fully_autonomous_success"] == 1
    assert res["outcomes"]["semantic_failures"] == 0
    assert res["outcomes"]["escalated_to_human"] == 0


def test_classical_repair_engine_baseline(tmp_path):
    """Verify classical repair_engine behavior and model-specific smell generation."""
    import random

    broken_login = 'driver.findElement(By.id("user_broken")).sendKeys("admin");'
    gpt_repaired = simulate_llm_repair(
        "gpt4o", broken_login, file_path="LoginPage.java", category="POM", rng=random.Random(42)
    )
    assert "Thread.sleep(300)" in gpt_repaired

    llama_repaired = simulate_llm_repair(
        "llama31", broken_login, file_path="InputPage.java", category="POM", rng=random.Random(42)
    )
    assert ".executeScript(" in llama_repaired

    repo_dir = tmp_path / "classic_repo"
    repo_dir.mkdir()
    (repo_dir / "category.txt").write_text("POM", encoding="utf-8")
    (repo_dir / "SampleTest.java").write_text(broken_login, encoding="utf-8")

    res = run_repair_cycle(str(repo_dir), model="gemini", seed=42)
    assert res["total"] == 1
    assert res["verified"] + res["failed_verification"] == 1


def test_security_audit_detects_all_rq3_smells():
    """Verify SAST auditor catches passwords, Thread.sleep, executeScript, and brittle XPaths."""
    risky_java = (
        'private static final String PASSWORD = "password123";\n'
        'Thread.sleep(2000);\n'
        'js.executeScript("arguments[0].click();", el);\n'
        'By.xpath("//div[1]/div[3]/span");\n'
    )
    findings = audit_security_content(risky_java)
    assert len(findings) == 4

    emp_path = PACKAGE_ROOT / "data" / "empirical_results.json"
    with open(emp_path, "r", encoding="utf-8") as f:
        snippets = json.load(f)["sample_selenium_snippets"]

    assert "Use of executeScript (potential XSS/Injection risk)" in audit_security_content(
        snippets["pom_login_page"]
    )
    assert "Potential hardcoded password" in audit_security_content(
        snippets["web_service_test"]
    )
    assert "Use of Thread.sleep (anti-pattern)" in audit_security_content(
        snippets["docker_chrome_cdp_test"]
    )


# ----------------------------------------------------------------------
# 4. PROMPT TEMPLATE & SQLITE DATABASE BUILDER TESTS
# ----------------------------------------------------------------------
def test_prompt_template_and_sqlite_builder_integrity(tmp_path):
    """Verify LLM prompt schema and SQLite replication database construction."""
    prompt_path = PACKAGE_ROOT / "templates" / "llm_repair_prompt.json"
    assert prompt_path.is_file()
    with open(prompt_path, "r", encoding="utf-8") as f:
        prompt_cfg = json.load(f)

    assert prompt_cfg["framework"] == "MANTIS"
    assert len(prompt_cfg["examples"]) == 3
    required = set(prompt_cfg["output_schema"]["required"])
    assert {"repaired_code", "diagnosis_category", "confidence", "risk_flags"}.issubset(
        required
    )

    db_path = tmp_path / "database.sqlite"
    counts = build_sqlite_database(PACKAGE_ROOT, db_path)
    assert counts == {
        "repositories": 70,
        "mantis_evaluations": 280,
        "model_summary": 4,
        "security_audit": 9,
    }

    conn = sqlite3.connect(str(db_path))
    cur = conn.cursor()
    assert cur.execute("SELECT COUNT(*) FROM repositories").fetchone()[0] == 70
    assert cur.execute("SELECT COUNT(*) FROM mantis_evaluations").fetchone()[0] == 280
    assert cur.execute("SELECT COUNT(*) FROM model_summary").fetchone()[0] == 4
    assert cur.execute("SELECT COUNT(*) FROM security_audit").fetchone()[0] == 9
    conn.close()
