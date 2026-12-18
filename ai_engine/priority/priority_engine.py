
ALLOWED_VALUES = {
    "security": {"Yes", "Suspected", "No", "Unknown"},
    "scope": {
        "Organization-wide",
        "Multiple users",
        "Individual",
        "Unknown",
    },
    "severity": {
        "Total outage",
        "Degraded",
        "Minor",
        "Unknown",
    },
    "business_impact": {
        "Critical",
        "Important",
        "Non-critical",
        "None",
        "Unknown",
    },
    "workaround": {
        "Available",
        "Unavailable",
        "Unknown",
    },
}

LOW_PRIORITY_CATEGORIES = {
    "General Inquiry",
    "Feature Request",
}


def determine_priority(signals: dict, category: str | None = None) -> dict:
    """
    Determine ticket priority using deterministic business-impact rules.

    Gemini extracts impact signals.
    This function assigns priority.
    Sentiment is intentionally excluded.
    """

    if not isinstance(signals, dict):
        raise ValueError("Signals must be a dictionary.")

    if set(signals) != set(ALLOWED_VALUES):
        raise ValueError("Missing or unexpected signal fields.")

    for field, allowed_values in ALLOWED_VALUES.items():
        if signals[field] not in allowed_values:
            raise ValueError(f"Invalid value for '{field}'.")

    security = signals["security"]
    scope = signals["scope"]
    severity = signals["severity"]
    impact = signals["business_impact"]
    workaround = signals["workaround"]

    def assigned(priority, reason, rule):
        return {
            "priority": priority,
            "status": "Assigned",
            "reason": reason,
            "rule_fired": rule,
        }

    def review(reason, rule="insufficient_or_conflicting_evidence"):
        return {
            "priority": None,
            "status": "Review",
            "reason": reason,
            "rule_fired": rule,
        }

    # Rule 1: Confirmed security concern.
    if security == "Yes":
        return assigned(
            "Critical",
            "An explicit security concern was reported.",
            "confirmed_security_concern",
        )

    # A suspected security incident requires human verification.
    if security == "Suspected":
        return review(
            "A potential security incident requires verification.",
            "suspected_security_incident",
        )

    # Rule 2: Critical business impact.
    if impact == "Critical":
        if severity in {"Total outage", "Degraded"}:
            return assigned(
                "Critical",
                "Critical business operations are severely affected "
                "by a significant functional disruption.",
                "critical_business_impact",
            )

        return review(
            "Critical business impact lacks sufficient supporting "
            "severity evidence.",
            "critical_impact_without_severity",
        )

    # Rule 3: Organization-wide total outage.
    if scope == "Organization-wide" and severity == "Total outage":
        return assigned(
            "Critical",
            "The service is completely unavailable organization-wide.",
            "organization_wide_total_outage",
        )

    # Rule 4: Important operations disrupted across multiple users.
    if (
        impact == "Important"
        and scope in {"Multiple users", "Organization-wide"}
        and severity in {"Total outage", "Degraded"}
    ):
        if workaround == "Unknown":
            return review(
                "Important operations are disrupted, but "
                "workaround availability is unknown.",
                "important_disruption_workaround_unknown",
            )

        reason = (
            "Important business operations are significantly "
            "disrupted across multiple users. An available "
            "workaround does not eliminate the operational impact."
            if workaround == "Available"
            else "Important business operations are significantly "
            "disrupted across multiple users without a workaround."
        )

        return assigned(
            "High",
            reason,
            "important_multi_user_disruption",
        )

    # Rule 5: General inquiries and feature requests without malfunction.
    if (
        category in LOW_PRIORITY_CATEGORIES
        and severity == "Unknown"
        and impact == "Unknown"
    ):
        return assigned(
            "Low",
            "The ticket is an inquiry or feature request with "
            "no reported functional malfunction.",
            "general_inquiry_or_feature_request",
        )

    # Rule 6: Actual individual functional failure.
    # A workaround does not automatically reduce its priority.
    if (
    scope == "Individual"
    and severity in {"Total outage", "Degraded"}
):
        return assigned(
            "Medium",
            "An actual functional failure affects one user. "
            "The available workaround does not eliminate the issue."
            if workaround == "Available"
            else "An actual functional failure affects one user.",
            "individual_functional_failure",
        )

    # Rule 7: Non-critical functionality is affected.
    if (
        impact == "Non-critical"
        and severity in {"Degraded", "Minor"}
    ):
        return assigned(
            "Medium",
            "A non-critical function is affected. "
            "The issue warrants attention even if a workaround exists."
            if workaround == "Available"
            else "A non-critical function is affected.",
            "non_critical_function_affected",
        )

    # Rule 8: Minor individual inconvenience with no established
    # meaningful business impact.
    if (
        scope == "Individual"
        and severity == "Minor"
        and impact in {"None", "Unknown"}
    ):
        return assigned(
            "Low",
            "A minor inconvenience affects one user without "
            "established meaningful business disruption.",
            "minor_individual_issue",
        )

    return review(
        "The available evidence does not safely establish "
        "a priority level."
    )
