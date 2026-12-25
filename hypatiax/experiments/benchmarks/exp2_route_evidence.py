"""Shared, fail-closed route evidence extraction for Exp2.

This module is imported both by the benchmark parent and by its isolated
symbolic-discovery subprocess. Keep it dependency-light so route attribution
does not depend on parent-process globals.
"""


def selected_candidate_route_evidence(discovery_report: dict):
    """Return selected candidate source and whether PySR search was used.

    The selected candidate ID is authoritative. Formula text, scores, or the
    mere presence of candidates are never used to infer the selected source.
    Ambiguous reports and unknown source labels remain unavailable.
    """
    report = discovery_report if isinstance(discovery_report, dict) else {}
    if report.get("status") not in {"accepted", "accepted_with_warnings"}:
        return None, None
    selected_id = report.get("selected_candidate_id")
    candidates = report.get("candidates")
    if not isinstance(selected_id, str) or not selected_id or not isinstance(candidates, list):
        return None, None
    matches = [
        item for item in candidates
        if isinstance(item, dict) and item.get("candidate_id") == selected_id
    ]
    if len(matches) != 1:
        return None, None
    if matches[0].get("eligible") is not True:
        return None, None
    selected_source = matches[0].get("source")
    if selected_source not in {"pysr_search", "llm_proposal"}:
        return None, None

    sources = [
        item.get("source") for item in candidates
        if isinstance(item, dict)
    ]
    known_sources = {"pysr_search", "llm_proposal"}
    if "pysr_search" in sources:
        pysr_search_used = True
    elif sources and all(source in known_sources for source in sources):
        pysr_search_used = False
    else:
        pysr_search_used = None
    return selected_source, pysr_search_used
