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
    Assign ticket priority from evidence extracted by Gemini.

    Gemini extracts the five impact signals. This deterministic Python
    function assigns the priority. Sentiment is deliberately excluded.
    Workaround availability is contextual evidence and is not a gate
    for assigning High priority.
    """

    if not isinstance(signals, dict):
        raise ValueError("Signals must be a dictionary.")

    if set(signals) != set(ALLOWED_VALUES):
        raise ValueError("Missing or unexpected signal fields.")

    for field, allowed_values in ALLOWED_VALUES.items():
        value = signals[field]
        if not isinstance(value, str) or value not in allowed_values:
            raise ValueError(f"Invalid value for '{field}'.")

    security = signals["security"]
    scope = signals["scope"]
    severity = signals["severity"]
    impact = signals["business_impact"]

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

    # 1. Security concerns are escalated for urgent investigation.
    # "Suspected" remains unconfirmed; it is not converted to "Yes".
    if security == "Yes":
        return assigned(
            "Critical",
            "A security incident is explicitly reported and requires "
            "urgent response.",
            "confirmed_security_incident",
        )

    if security == "Suspected":
        return assigned(
            "Critical",
            "A potential security incident is reported. Critical priority "
            "is assigned for urgent investigation; the incident is not "
            "yet confirmed.",
            "suspected_security_escalation",
        )

    # 2. Critical business operations require Critical priority when
    # the ticket also provides evidence of a significant disruption.
    if impact == "Critical":
        if severity in {"Total outage", "Degraded"}:
            return assigned(
                "Critical",
                "Critical business operations are severely affected by "
                "a significant functional disruption.",
                "critical_business_impact",
            )
        return review(
            "Critical business impact is stated, but the reported "
            "severity does not establish a significant disruption.",
            "critical_impact_without_significant_severity",
        )

    # 3. A complete outage across the entire organization is a major
    # service disruption and is Critical.
    if scope == "Organization-wide" and severity == "Total outage":
        return assigned(
            "Critical",
            "The affected service is completely unavailable across "
            "the organization.",
            "organization_wide_total_outage",
        )

    # 4. Important business operations affected by a significant
    # malfunction are High, regardless of whether one or many users
    # are affected. A known workaround does not cancel the impact.
    if impact == "Important" and severity in {"Total outage", "Degraded"}:
        return assigned(
            "High",
            "Important business operations are significantly disrupted. "
            "The issue warrants High priority regardless of workaround "
            "availability.",
            "important_business_operation_disrupted",
        )

    # Important impact paired only with minor or unknown severity is
    # conflicting or incomplete evidence and needs human review.
    if impact == "Important":
        return review(
            "Important business impact is reported, but the available "
            "severity evidence is insufficient to assign a safe priority.",
            "important_impact_without_significant_severity",
        )

    # 5. Other clearly reported functional failures are Medium.
    if severity in {"Total outage", "Degraded"}:
        scope_text = {
            "Individual": "one user",
            "Multiple users": "multiple users",
            "Organization-wide": "the organization",
            "Unknown": "an unconfirmed number of users",
        }[scope]
        return assigned(
            "Medium",
            f"A functional failure affects {scope_text}, but the "
            "evidence does not establish Critical or High business impact.",
            "functional_failure_without_critical_or_important_impact",
        )

    # 6. Minor inconvenience without important or critical impact is Low.
    if severity == "Minor" and impact in {"None", "Non-critical", "Unknown"}:
        return assigned(
            "Low",
            "The reported issue is a minor inconvenience without "
            "established important or critical business disruption.",
            "minor_issue_low_impact",
        )

    # 7. Inquiries and feature requests with no reported malfunction
    # are Low. A real malfunction is handled by the rules above.
    if (
        category in LOW_PRIORITY_CATEGORIES
        and severity == "Unknown"
        and impact in {"Unknown", "None"}
    ):
        return assigned(
            "Low",
            "The ticket is a general inquiry or feature request and "
            "does not report an existing functional malfunction.",
            "general_inquiry_or_feature_request",
        )

    return review(
        "The available evidence does not safely establish a priority. "
        "Additional ticket information or human assessment is required."
    )
