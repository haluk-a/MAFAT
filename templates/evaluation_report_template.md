# MAFAT Experimental Evaluation Report Template

## 1. Study Metadata
- **Framework**: MAFAT (Multi-Agent Framework for Autonomous Test Maintenance and Evolution)
- **Evaluated LLMs**: Gemini 1.5 Pro, Claude 3.5 Sonnet, GPT-4o, Llama 3.1
- **Corpus Scale**: 70 Selenium/Java Repositories (15 Root Projects + 55 Architectural Variants)
- **Architectural Taxonomy**: Core POM, Modern Selenium 4, BDD, Data-Driven, Enterprise, Fluent/Builder, Hybrid/Legacy

---

## 2. Corpus Architectural Distribution
| Architectural Category | Repositories | Java Files | Total LOC | Test Cases (`@Test`) |
| :--- | :---: | :---: | :---: | :---: |
| POM | - | - | - | - |
| ModernSel4 | - | - | - | - |
| BDD | - | - | - | - |
| DataDriven | - | - | - | - |
| Fluent | - | - | - | - |
| Enterprise | - | - | - | - |
| Hybrid | - | - | - | - |
| **TOTAL** | **70** | - | - | - |

---

## 3. RQ1 & RQ2: Repair Effectiveness vs. MAFAT Semantic Validation
| Model | Diagnosed Failures | Syntactic Pass Rate | Semantic Rejection Rate | Fully Autonomous Success | Primary Failure / Rejection Cause |
| :--- | :---: | :---: | :---: | :---: | :--- |
| Gemini 1.5 Pro | - | - | - | - | - |
| Claude 3.5 Sonnet | - | - | - | - | - |
| GPT-4o | - | - | - | - | - |
| Llama 3.1 | - | - | - | - | - |

---

## 4. RQ3: Risk-Aware Escalation & Security/Stability Smells
| Model | Escalated to Human (%) | Primary Escalation Trigger | Risk Category |
| :--- | :---: | :--- | :--- |
| Gemini 1.5 Pro | - | - | - |
| Claude 3.5 Sonnet | - | - | - |
| GPT-4o | - | - | - |
| Llama 3.1 | - | - | - |

### SAST Baseline Findings (`security_audit.py`)
- Hardcoded Credentials: `-` files
- Flakiness Smell (`Thread.sleep`): `-` files
- XSS / Injection Risk (`executeScript`): `-` files
- Brittle Indexed XPath: `-` files

---

## 5. Threat-to-Validity & Reproducibility Checklist
- [ ] Random seed recorded (`--seed 42`)
- [ ] Raw JSON evaluation logs archived in `data/`
- [ ] SQLite database rebuilt and verified (`python scripts/build_database_and_zip.py`)
- [ ] Automated Pytest suite passing (`pytest -v tests/test_mantis.py`)
