# MAFAT Replication Package: Multi-Agent Framework for Autonomous Test Maintenance Across 70 Selenium/Java Repositories

**MAFAT (Multi-Agent Framework for Autonomous Test Maintenance and Evolution)**

This replication package provides the executable source code, failure-injection utilities, SAST security auditors, prompt templates, 70-repository benchmark catalog, empirical evaluation logs, and automated verification suite to reproduce the findings of the study on **LLM-Based Automated Test Repair (ATR)** and **Agent-Based Test Maintenance**.

---

## 1. Package Directory Architecture

Organized according to ACM/IEEE software engineering reproducibility standards:

```text
2-Experiment/
│
├── README.md                          # Installation, verification guide, and empirical summary (this file).
├── pyproject.toml                     # Python package metadata and Pytest configuration.
│
├── mantis/                            # Core MAFAT & classical ATR Python implementation package.
│   ├── __init__.py
│   ├── mantis_engine.py               # Closed-loop 4-agent MAFAT engine (Diagnosis, Repair, Semantic, Escalation).
│   ├── failure_injector.py            # Selenium/Java locator mutation injector (10 By.* / @FindBy patterns).
│   ├── repair_engine.py               # Classical single-loop "Repair-and-Rerun" baseline (RQ1).
│   ├── security_audit.py              # Static SAST & flakiness smell detector (RQ3).
│   └── dataset_utils.py               # Variant expansion (70 repos), corpus LOC stats, and summary aggregator.
│
├── dataset/
│   └── repositories_70.yaml           # Complete catalog of 70 Selenium/Java repos (15 roots + 55 variants).
│
├── data/
│   ├── empirical_results.json         # Consolidated MAFAT & RQ3 findings across all 70 repos and 4 LLMs.
│   ├── (generated) database.sqlite    # Rebuilt via `scripts/build_database_and_zip.py`.
│   ├── (generated) summary_by_model.csv
│   └── (generated) summary_by_category.csv
│
├── templates/
│   ├── llm_repair_prompt.json         # Structured Repair Execution Agent prompt template, schema, & examples.
│   └── evaluation_report_template.md  # Academic evaluation reporting template (RQ1–RQ3 + MAFAT).
│
├── scripts/
│   ├── run_mantis_eval.py             # Multi-LLM experiment runner (Gemini, Claude, GPT-4o, Llama 3.1).
│   └── build_database_and_zip.py      # One-command SQLite database, CSV summary, and ZIP package builder.
│
└── tests/
    └── test_mantis.py                 # Comprehensive 12-test Pytest verification suite.
```

---

## 2. System Requirements

- **Operating Systems**: Windows 10/11, Ubuntu 20.04+, macOS 12+
- **Python**: `>= 3.10` (Tested with Python 3.11–3.13)
- **SQLite**: SQLite 3 (included in Python's standard library)
- **Optional (for live compilation of the 70 Java repos)**: JDK 8/11+ and Apache Maven 3.8+

---

## 3. Installation & Virtual Environment Setup

### Step 3.1: Navigate to the Experiment Directory
```powershell
cd "C:\2-Haluk\2200-AKADEMIK-MAKALELER\54-Agent Based Test Repair-MAFAT\2-Experiment"
```

### Step 3.2: Create and Activate Virtual Environment

**On Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\activate
```

**On macOS / Linux (Bash / Zsh):**
```bash
python3 -m venv venv
source venv/bin/activate
```

### Step 3.3: Install Dependencies
```bash
pip install --upgrade pip
pip install -e .
```
*(Alternatively: `pip install pandas numpy pytest pyyaml`).*

---

## 4. Verification, Database Build & Execution Commands

### 4.1. Build the SQLite Database, CSV Summaries & ZIP Archive
Run the standard-library builder script to materialize `data/database.sqlite`, export CSV tables, and generate a shareable `mafat-experiment-package.zip` next to `2-Experiment/`:

```bash
python scripts/build_database_and_zip.py --zip
```

*(Optional)* If you want the builder to also scan actual Java LOC/`@Test` counts and bundle the 70 Selenium/Java repositories from `52-ATR-AI\dataset`, run:

```powershell
python scripts/build_database_and_zip.py `
  --dataset-dir "C:\2-Haluk\2200-AKADEMIK-MAKALELER\52-ATR-AI\dataset" `
  --include-dataset-dir "C:\2-Haluk\2200-AKADEMIK-MAKALELER\52-ATR-AI\dataset" `
  --zip
```

### 4.2. Run the Complete Pytest Suite
Verify the 70-repository catalog, empirical JSON data, MAFAT multi-agent diagnosis/validation/escalation logic, failure injector, SAST auditor, prompt schema, and SQLite database builder:

```bash
pytest -v tests/test_mantis.py
# Or if pytest is not directly on PATH:
python -m pytest -v tests/test_mantis.py
```
**Expected Output:** `12 passed`.

### 4.3. Verify the SQLite Database Directly
```bash
python -c "import sqlite3; c=sqlite3.connect('data/database.sqlite').cursor(); print('Repos:', c.execute('SELECT COUNT(*) FROM repositories').fetchone()[0]); print('Evals:', c.execute('SELECT COUNT(*) FROM mantis_evaluations').fetchone()[0]); print('Audit:', c.execute('SELECT COUNT(*) FROM security_audit').fetchone()[0])"
```
**Expected Output:**
```text
Repos: 70
Evals: 280
Audit: 9
```

### 4.4. Run Full Multi-LLM MAFAT Evaluation Against the 70-Repo Corpus
```powershell
python scripts/run_mantis_eval.py --dataset-dir "C:\2-Haluk\2200-AKADEMIK-MAKALELER\52-ATR-AI\dataset" --output-dir results --seed 42
```

### 4.5. Interactive Python Example (Semantic Rejection & Risk-Aware Escalation)
```python
from mantis import MantisDiagnosisAgent, MantisSemanticValidationAgent, MantisEscalationAgent

diagnoser = MantisDiagnosisAgent()
validator = MantisSemanticValidationAgent()
escalator = MantisEscalationAgent()

broken_java = """
driver.findElement(By.id("login_broken")).click();
assertEquals("Dashboard", driver.getTitle());
"""

# 1. Diagnosis
diag = diagnoser.diagnose("LoginPage.java", "POM", broken_java)
print("Diagnosis:", diag)  # -> Locator Drift

# 2. Semantic Validation blocks assertion weakening (plausible-but-incorrect)
weakened_patch = 'driver.findElement(By.id("login")).click(); assertTrue(true);'
ok, reason = validator.validate("gpt4o", "POM", weakened_patch, broken_java, simulation_mode=False)
print("Semantic Valid:", ok, "| Reason:", reason)

# 3. Escalation Agent intercepts XSS-prone executeScript injection
xss_patch = 'js.executeScript("arguments[0].click();", btn); assertEquals("Dashboard", driver.getTitle());'
esc, risk = escalator.evaluate_risk("llama31", xss_patch, broken_java, simulation_mode=False)
print("Escalated:", esc, "| Risk:", risk)
```

---

## 5. MAFAT Multi-Agent Architecture

**MAFAT (Multi-Agent Framework for Autonomous Test Maintenance and Evolution)** operationalizes autonomous test maintenance through four core design principles:
1. **Lifecycle-Oriented Maintenance**: Continuous closed-loop maintenance rather than one-off patching.
2. **Verification-Driven Repair**: Enforces semantic correctness and assertion integrity before acceptance.
3. **Failure-Type-Aware Adaptation**: Distinguishes six failure classes (`Locator Drift`, `Timing Instability`, `Assertion Drift`, `Workflow Evolution`, `Dependency Evolution`, `Environment-Specific Failure`).
4. **Escalation-Aware Autonomy**: Bounds AI autonomy using risk analysis, escalating unsafe patches to Human-in-the-Loop review.

---

## 6. Empirical Results Summary (70-Repository Corpus)

Across the 70-repository corpus (`dataset/repositories_70.yaml`), MAFAT diagnosed **7 active broken modules** across diverse architectural variants (`POM`, `ModernSel4`, `BDD`, `DataDriven`, `Enterprise`, `Hybrid`) and evaluated four LLMs:

| Model | Diagnosed Failures | Syntactic Pass | Semantic Rejections | Escalated to Human | Fully Autonomous Success | Primary Escalation Trigger |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Gemini 1.5 Pro** | 7 | 7 (100%) | **0 (0.0%)** | **0 (0.0%)** | **7 (100.0%)** | None (Safe for Full Autonomy) |
| **Claude 3.5 Sonnet** | 7 | 7 (100%) | **0 (0.0%)** | **0 (0.0%)** | **7 (100.0%)** | None (Safe for Full Autonomy) |
| **GPT-4o** | 7 | 7 (100%) | **1 (14.3%)** | **1 (14.3%)** | **5 (71.4%)** | Stability Risk (`Thread.sleep`) |
| **Llama 3.1** | 7 | 7 (100%) | **0 (0.0%)** | **1 (14.3%)** | **6 (85.7%)** | Security Risk (`executeScript` XSS) |

In addition, the baseline RQ3 SAST audit (`mantis/security_audit.py`) flagged **9 security/flakiness smells across 7 core files** (`WebServiceTest.java`, `LoginPage.java`, `TestUtil.java`, `FreeCrmTest.java`, `DockerChromeCdpTest.java`, `DockerChromeRecordingTest.java`, `DockerChromeVncTest.java`).

---

## 7. 70-Repository Benchmark Corpus Distribution

The dataset (`dataset/repositories_70.yaml`) comprises **15 root Selenium/Java GitHub repositories** expanded into **55 architectural variants** (70 repositories total):

| Architectural Pattern | Count | Description |
| :--- | :---: | :--- |
| **POM (Core)** | 21 | Standard Page Object Model & `@FindBy` factories (`13` roots + `8` variants) |
| **ModernSel4** | 10 | Selenium 4 WebDriverManager, CDP, & DevTools (`2` roots + `8` variants) |
| **BDD** | 8 | Behavior-Driven step definitions & workflow binding variants |
| **DataDriven** | 8 | Parameterized / Excel- & Apache POI-backed suites |
| **Fluent** | 8 | Method-chaining / Fluent Builder UI interaction patterns |
| **Enterprise** | 8 | Deep inheritance hierarchies & cross-layer test utilities |
| **Hybrid** | 7 | Mixed legacy/modern locator and synchronization strategies |
| **TOTAL** | **70** | **15 Root Repositories + 55 Architectural Variants** |

---

## 8. Citation & Contact

- **Author**: Haluk Altunel (Department of Computer Engineering, Bilkent University)
- **Contact**: `altunel@bilkent.edu.tr`
- **License**: Open-access for scientific research and reproducibility verification.
