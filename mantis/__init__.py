"""
MAFAT: Multi-Agent Framework for Autonomous Test Maintenance and Evolution
==========================================================================
Core package implementing the closed-loop multi-agent test repair and
evolution lifecycle for Selenium/Java test suites.
"""

from mantis.mantis_engine import (
    FAILURE_CATEGORIES,
    FAILURE_MARKERS,
    MantisDiagnosisAgent,
    MantisEngine,
    MantisEscalationAgent,
    MantisSemanticValidationAgent,
)
from mantis.failure_injector import (
    inject_locator_failure,
    inject_locator_failure_in_code,
    scan_and_inject,
)
from mantis.repair_engine import (
    find_broken_files,
    run_repair_cycle,
    simulate_llm_repair,
    verify_with_maven,
)
from mantis.security_audit import (
    audit_directory,
    audit_security,
    audit_security_content,
)
from mantis.dataset_utils import (
    compute_corpus_stats,
    create_variants,
    format_stats_markdown,
    summarize_mantis_results,
)

__all__ = [
    "FAILURE_CATEGORIES",
    "FAILURE_MARKERS",
    "MantisDiagnosisAgent",
    "MantisSemanticValidationAgent",
    "MantisEscalationAgent",
    "MantisEngine",
    "inject_locator_failure_in_code",
    "inject_locator_failure",
    "scan_and_inject",
    "find_broken_files",
    "simulate_llm_repair",
    "verify_with_maven",
    "run_repair_cycle",
    "audit_security_content",
    "audit_security",
    "audit_directory",
    "create_variants",
    "compute_corpus_stats",
    "format_stats_markdown",
    "summarize_mantis_results",
]
